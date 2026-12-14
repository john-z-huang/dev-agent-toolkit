from __future__ import annotations

from pathlib import Path

from dev_agent_toolkit_tools.memory.codex_session_facts import (
    CodexSessionSource,
)

ROOT = Path(__file__).parents[3]

DOC = ROOT / "skills" / "session-history-and-memory" / "references" / "session-facts.md"


def source(
    thread_id: str,
    *,
    created_at: str | None = "2026-01-01T00:00:00Z",
    ended_at: str | None = None,
    title: str | None = "示例 会话",
) -> CodexSessionSource:
    return CodexSessionSource(
        source_link=f"codex://threads/{thread_id}",
        created_at=created_at,
        ended_at=ended_at,
        title=title,
    )
