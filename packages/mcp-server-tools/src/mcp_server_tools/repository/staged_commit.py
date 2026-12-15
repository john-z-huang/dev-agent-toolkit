"""Read a bounded, immutable view of the staged changes for commit drafting."""

from __future__ import annotations

import asyncio
import hashlib
import os
import re
from contextlib import suppress
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from .process import run_fixed

_MAX_DIFF_BYTES = 256 * 1024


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


async def _read_patch(root: str) -> bytes:
    try:
        async with asyncio.timeout(15):
            process = await asyncio.create_subprocess_exec(
                "git",
                "--no-pager",
                "--no-optional-locks",
                "--no-lazy-fetch",
                "diff",
                "--cached",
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
                "--",
                cwd=root,
                env={**os.environ, "LC_ALL": "C"},
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                assert process.stdout is not None
                try:
                    await process.stdout.readexactly(_MAX_DIFF_BYTES + 1)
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
    if len(sections) > 99:
        raise StagedDiffError("staged_diff_too_large")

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


async def read_staged_diff(root: str) -> StagedDiff:
    return _parse_patch(await _read_patch(root))
