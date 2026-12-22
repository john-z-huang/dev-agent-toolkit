"""Read a bounded, immutable view of the staged changes for commit drafting."""

from __future__ import annotations

import asyncio
import hashlib
import os
import re
from contextlib import suppress
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from mcp_server_tools.limits import MAX_UPLOAD_BYTES

from .process import run_fixed


class StagedDiffError(Exception):
    """An error code safe to return without exposing a diff or Git diagnostics."""


class CommitSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    branch: str = Field(description="起草时的分支名，分离 HEAD 时为空字符串。")
    head_oid: str | None = Field(
        pattern=r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$",
        description="起草时的完整 HEAD OID，尚无提交时为 null。",
    )
    staged_sha256: str = Field(
        pattern=r"^[0-9a-f]{64}$",
        description="由 generate_git_commit_message 返回的暂存差异指纹。",
    )


def commit_snapshot(root: str, staged_sha256: str) -> CommitSnapshot:
    branch = run_fixed(["git", "branch", "--show-current"], cwd=root)
    head = run_fixed(["git", "rev-parse", "--verify", "HEAD"], cwd=root)
    if branch.returncode != 0 or (head.returncode != 0 and not branch.stdout.strip()):
        raise StagedDiffError("commit_snapshot_unavailable")
    return CommitSnapshot(
        branch=branch.stdout.strip(),
        head_oid=head.stdout.strip() if head.returncode == 0 else None,
        staged_sha256=staged_sha256,
    )


@dataclass(frozen=True)
class StagedFile:
    path: str
    status: str
    patch: str


@dataclass(frozen=True)
class StagedDiff:
    files: list[StagedFile]
    sha256: str

    @property
    def paths(self) -> list[str]:
        return sorted(file.path for file in self.files)


async def _read_git(root: str, *args: str) -> bytes:
    try:
        async with asyncio.timeout(15):
            process = await asyncio.create_subprocess_exec(
                "git",
                "--no-pager",
                "--no-optional-locks",
                "--no-lazy-fetch",
                *args,
                cwd=root,
                env={**os.environ, "LC_ALL": "C"},
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                assert process.stdout is not None
                try:
                    await process.stdout.readexactly(MAX_UPLOAD_BYTES + 1)
                except asyncio.IncompleteReadError as end:
                    if await process.wait() != 0:
                        raise StagedDiffError("staged_diff_unavailable") from None
                    return end.partial
                raise StagedDiffError("staged_diff_too_large")
            finally:
                if process.returncode is None:
                    with suppress(ProcessLookupError):
                        process.kill()
                    await process.communicate()
    except (OSError, TimeoutError) as error:
        raise StagedDiffError("staged_diff_unavailable") from error


def _parse_patch(patch: bytes) -> StagedDiff:
    if not patch:
        raise StagedDiffError("no_staged_changes")
    raw, separator, unified = patch.partition(b"\0\0")
    records = raw.split(b"\0")
    sections = re.split(rb"(?m)^diff --git ", unified)[1:]
    if not separator or len(records) % 2 or len(records) // 2 != len(sections):
        raise StagedDiffError("staged_diff_unavailable")

    files = []
    for metadata, filename, section in zip(
        records[::2], records[1::2], sections, strict=True
    ):
        try:
            path = filename.decode("utf-8")
            status = metadata.decode("ascii").split()[-1]
        except (UnicodeError, IndexError):
            raise StagedDiffError("staged_diff_unavailable") from None
        files.append(
            StagedFile(path, status, section.decode("utf-8", errors="replace"))
        )
    return StagedDiff(files, hashlib.sha256(patch).hexdigest())


async def _diff(root: str, *revisions: str) -> bytes:
    return await _read_git(
        root,
        "--no-replace-objects",
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        "--no-color",
        "--no-renames",
        "--submodule=short",
        "--ignore-submodules=dirty",
        "--src-prefix=a/",
        "--dst-prefix=b/",
        "--no-abbrev",
        "--full-index",
        "--patch-with-raw",
        "--unified=0",
        "-z",
        *revisions,
        "--",
    )


async def read_staged_diff(root: str) -> StagedDiff:
    return _parse_patch(await _diff(root, "--cached"))


@dataclass(frozen=True)
class CommitRange:
    merge_base: str
    commits: list[tuple[str, str]]


async def read_range_files(root: str, before: str, after: str) -> list[StagedFile]:
    patch = await _diff(root, before, after)
    return _parse_patch(patch).files if patch else []


async def _query(root: str, *args: str) -> list[str]:
    return (
        (await _read_git(root, "--no-replace-objects", *args))
        .decode("ascii")
        .splitlines()
    )


async def range_merge_base(root: str, base: str, head: str) -> str:
    """只接受本地完整历史里的两个提交，拒绝不唯一的比较基点。"""
    if await _query(root, "rev-parse", "--is-shallow-repository") != ["false"]:
        raise StagedDiffError("git_history_incomplete")
    if len(base) != len(head) or await _query(
        root, "rev-parse", "--show-object-format"
    ) != ["sha1" if len(base) == 40 else "sha256"]:
        raise StagedDiffError("git_range_unavailable")
    for oid in (base, head):
        if await _query(root, "cat-file", "-t", oid) != ["commit"]:
            raise StagedDiffError("git_range_unavailable")
    bases = await _query(root, "merge-base", "--all", base, head)
    if len(bases) != 1:
        raise StagedDiffError("git_range_ambiguous")
    return bases[0]


async def read_commit_range(root: str, base: str, head: str) -> CommitRange:
    """返回比较基点和每笔提交与其第一父提交的 OID。"""
    merge_base = await range_merge_base(root, base, head)
    commits = await _query(
        root, "rev-list", "--parents", "--reverse", f"{base}..{head}"
    )
    if not commits:
        raise StagedDiffError("git_range_empty")
    result: list[tuple[str, str]] = []
    for record in commits:
        oid, *parents = record.split()
        if not parents:
            raise StagedDiffError("git_history_incomplete")
        result.append((oid, parents[0]))
    return CommitRange(merge_base, result)
