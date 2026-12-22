"""Offline commit subjects and net changes, without reading patch bodies."""

from __future__ import annotations

import asyncio
from typing import Annotated, Literal, NotRequired

from pydantic import Field

from ..results import Record
from .paths import validated_repo_path
from .staged_commit import StagedDiffError, _read_git, range_merge_base

Revision = Annotated[str, Field(pattern=r"^[0-9a-fA-F]{7,64}$")]


class CommitSubject(Record):
    short_oid: str
    subject: str


class FileChange(Record):
    path: str
    previous_path: NotRequired[str]
    additions: int | None
    deletions: int | None


class NetChange(Record):
    files_changed: int
    additions: int
    deletions: int
    binary_files: int


class RangeSummary(Record):
    ok: Literal[True]
    commits: list[CommitSubject]
    net: NetChange
    key_files: list[FileChange]


class RangeFailure(Record):
    ok: Literal[False]
    error_code: Literal[
        "invalid_repo_path",
        "git_range_empty",
        "git_range_ambiguous",
        "git_history_incomplete",
        "git_range_too_large",
        "git_range_unavailable",
    ]


async def _resolve(root: str, revision: str) -> str:
    matches = (
        (
            await _read_git(
                root,
                "--no-replace-objects",
                "rev-parse",
                f"--disambiguate={revision.lower()}",
            )
        )
        .decode("ascii")
        .splitlines()
    )
    if len(matches) != 1:
        raise StagedDiffError(
            "git_range_ambiguous" if matches else "git_range_unavailable"
        )
    return matches[0]


def _net_files(raw: bytes) -> list[FileChange]:
    fields = (
        iter(raw.decode("utf-8").removesuffix("\0").split("\0")) if raw else iter(())
    )
    files: list[FileChange] = []
    for entry in fields:
        added, deleted, path = entry.split("\t", 2)
        change = FileChange(
            path=path,
            additions=None if added == "-" else int(added),
            deletions=None if deleted == "-" else int(deleted),
        )
        # --numstat -z 对重命名使用空路径和两个独立的 NUL 分隔字段。
        if not path:
            change["previous_path"] = next(fields)
            change["path"] = next(fields)
        files.append(change)
    return files


async def summarize_git_commit_range(
    repo_path: str,
    base: Revision,
    head: Revision,
    key_file_count: Annotated[int, Field(strict=True, ge=1)] | None = 10,
) -> RangeSummary | RangeFailure:
    """只读本地 Git 范围。文件展示数量不影响完整净差异统计。"""
    try:
        root, _ = await asyncio.to_thread(validated_repo_path, repo_path)
        if root is None:
            return {"ok": False, "error_code": "invalid_repo_path"}
        start = await _resolve(root, base)
        end = await _resolve(root, head)
        common = await range_merge_base(root, start, end)
        log = await _read_git(
            root,
            "--no-replace-objects",
            "log",
            "--no-show-signature",
            "--no-notes",
            "--reverse",
            "--topo-order",
            "--abbrev=7",
            "--format=%h%x00%s",
            "-z",
            f"{start}..{end}",
            "--",
        )
        if not log:
            return {"ok": False, "error_code": "git_range_empty"}
        fields = log.decode("utf-8").removesuffix("\0").split("\0")
        commits = [
            CommitSubject(short_oid=oid, subject=subject)
            for oid, subject in zip(fields[::2], fields[1::2], strict=True)
        ]
        files = _net_files(
            await _read_git(
                root,
                "--no-replace-objects",
                "diff",
                "--numstat",
                "-z",
                "--no-ext-diff",
                "--no-textconv",
                "--find-renames",
                "--ignore-submodules=dirty",
                common,
                end,
                "--",
            )
        )
    except StagedDiffError as exc:
        if str(exc) == "staged_diff_too_large":
            return {"ok": False, "error_code": "git_range_too_large"}
        if str(exc) == "git_history_incomplete":
            return {"ok": False, "error_code": "git_history_incomplete"}
        if str(exc) == "git_range_ambiguous":
            return {"ok": False, "error_code": "git_range_ambiguous"}
        return {"ok": False, "error_code": "git_range_unavailable"}
    except (OSError, ValueError, StopIteration):
        return {"ok": False, "error_code": "git_range_unavailable"}
    files.sort(
        key=lambda f: (-((f["additions"] or 0) + (f["deletions"] or 0)), f["path"])
    )
    return {
        "ok": True,
        "commits": commits,
        "net": NetChange(
            files_changed=len(files),
            additions=sum(f["additions"] or 0 for f in files),
            deletions=sum(f["deletions"] or 0 for f in files),
            binary_files=sum(f["additions"] is None for f in files),
        ),
        "key_files": files[:key_file_count],
    }
