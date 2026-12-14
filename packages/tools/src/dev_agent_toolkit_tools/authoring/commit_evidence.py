"""Render staged changes as budgeted evidence for content generation."""

from __future__ import annotations

import re

from dev_agent_toolkit_tools.repository.staged_commit import StagedDiff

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
        if len(content) > 16000:
            return None
        evidence.append(
            EvidenceItem(
                reference_id=f"S{index}",
                origin="current_observation",
                content=content,
            )
        )
    return evidence
