"""Render staged changes as budgeted evidence for content generation."""

from __future__ import annotations

import re

from mcp_server_tools.limits import MAX_UPLOAD_BYTES
from mcp_server_tools.repository.staged_commit import (
    CommitRange,
    StagedDiff,
    StagedDiffError,
    StagedFile,
    read_range_files,
)

from .ai_workflow import EvidenceItem

_HUNK = re.compile(r"(?m)^(@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@)([^\n]*)\n?")
_DECLARATION = re.compile(
    r"^[+-](?:(?:async\s+)?def|class|fn|func|function|struct|interface|enum)\s+([\w$]+)"
)


def _representative_lines(lines: list[str], limit: int) -> list[str]:
    if limit == 0:
        return []
    candidates = [line for line in lines if any(c.isalnum() for c in line[1:])]
    if len(candidates) <= limit:
        return candidates
    if limit == 1:
        return [candidates[0]]
    return [candidates[i * (len(candidates) - 1) // (limit - 1)] for i in range(limit)]


def _non_hunk_metadata(section: str) -> str:
    return "\n".join(
        line
        for line in section.split("\n")
        if line.startswith(("old mode ", "new mode ", "Binary files ", "Submodule "))
    )


def _changed_lines(body: str) -> list[str]:
    return [
        line[0] + line[1:].strip()
        for line in body.split("\n")
        if line.startswith(("+", "-"))
    ]


def _changed_symbols(lines: list[str]) -> list[str]:
    return list(
        dict.fromkeys(
            f"{line[0]}{match[1]}"
            for line in lines
            if (match := _DECLARATION.match(line))
        )
    )


def _excerpt(section: str, samples: int) -> str:
    sections = _HUNK.split(section)
    if len(sections) == 1:
        return _non_hunk_metadata(section)
    excerpts = []
    for span, context, body in zip(
        sections[1::3], sections[2::3], sections[3::3], strict=True
    ):
        lines = _changed_lines(body)
        added = [line for line in lines if line.startswith("+")]
        removed = [line for line in lines if line.startswith("-")]
        symbols = _changed_symbols(lines)
        heading = f"{span} +{len(added)}/-{len(removed)} {context.strip()[:100]}"
        if symbols:
            heading += f" [{', '.join(symbols[:6])}]"
        excerpts.append(heading)
        # Keep evidence of both sides, even when one side has far more lines.
        for side in (removed, added):
            excerpts.extend(line[:200] for line in _representative_lines(side, samples))
    return "\n".join(excerpts)


def _compact_excerpt(section: str, samples: int) -> str:
    """Summarize changed lines per file while preserving every hunk range."""
    sections = _HUNK.split(section)
    if len(sections) == 1:
        return _non_hunk_metadata(section)

    spans = sections[1::3]
    lines = [line for body in sections[3::3] for line in _changed_lines(body)]
    added = [line for line in lines if line.startswith("+")]
    removed = [line for line in lines if line.startswith("-")]
    ranges = " ".join(span[3:-3].replace(" ", "/") for span in spans)
    excerpts = [f"{len(spans)} 个 hunk，+{len(added)}/-{len(removed)}", ranges]
    for side in (removed, added):
        symbols = _changed_symbols(side)
        if symbols:
            excerpts.append(" ".join(name[:64] for name in symbols[:4]))
        excerpts.extend(line[:120] for line in _representative_lines(side, samples))
    return "\n".join(excerpts)


def staged_evidence(
    staged: StagedDiff, samples: int, *, compact: bool = False
) -> list[EvidenceItem] | None:
    render = _compact_excerpt if compact else _excerpt
    evidence = []
    for index, file in enumerate(staged.files, 1):
        content = f"{file.status} {file.path}\n{render(file.patch, samples)}"
        if len(content.encode("utf-8")) > MAX_UPLOAD_BYTES:
            return None
        evidence.append(
            EvidenceItem(
                reference_id=f"S{index}",
                origin="current_observation",
                content=content,
            )
        )
    return evidence


async def range_evidence(
    root: str, base: str, head: str, changes: CommitRange
) -> EvidenceItem:
    """Keep every commit and path. Sample lines only from the final change."""

    def describe(files: list[StagedFile], samples: int) -> str:
        return (
            "\n".join(
                f"{file.status} {file.path!r} {_compact_excerpt(file.patch, samples)}"
                for file in files
            )
            or "无差异"
        )

    header = f"base={base} head={head} merge-base={changes.merge_base}。以下为所有待交付提交的 patch 摘录（相对第一父提交），以最终净 diff 为准。"
    history = []
    if changes.commits == [(head, changes.merge_base)]:
        history.append("仅 head 一个提交，其 patch 等于最终净 diff。")
    else:
        # 逐笔摘录，避免长历史中的所有原始补丁同时驻留内存。
        size = len(header.encode("utf-8"))
        for oid, parent in changes.commits:
            files = await read_range_files(root, parent, oid)
            entry = f"{oid}\n{describe(files, 0)}"
            size += 1 + len(entry.encode("utf-8"))
            if size > MAX_UPLOAD_BYTES:
                raise StagedDiffError("git_range_too_large")
            history.append(entry)
    net = await read_range_files(root, changes.merge_base, head)
    for samples in (2, 1, 0):
        content = "\n".join(
            [header, *history, "最终净 diff 摘录", describe(net, samples)]
        )
        if len(content.encode("utf-8")) <= MAX_UPLOAD_BYTES:
            return EvidenceItem(
                reference_id="G1", origin="current_observation", content=content
            )
    raise StagedDiffError("git_range_too_large")
