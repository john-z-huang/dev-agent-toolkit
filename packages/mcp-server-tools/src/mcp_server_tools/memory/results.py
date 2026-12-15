"""Session provenance, memory preparation and read-only verification results."""

from typing import Literal

from ..results import Record


class SummaryGuidance(Record):
    ok: Literal[True]
    customized: bool
    questions: list[str]
    template: str
    constraints: list[str]
    next_steps: list[str]
    reads_history: Literal[False]
    writes_memory: Literal[False]


class Source(Record):
    source_link: str
    thread_id: str
    created_at: str | None
    ended_at: str | None
    title: str | None


class PriorityGroup(Record):
    priority_group: int
    created_at: str
    sources: list[Source]
    same_creation_time: bool
    within_group_order: Literal["single source"] | None


class Ambiguity(Record):
    reason: str
    thread_ids: list[str]
    created_at: str | None


class SessionOrder(Record):
    ok: Literal[True]
    ready: bool
    deduplicated_count: int
    priority_groups: list[PriorityGroup]
    missing_created_at: list[Source]
    ambiguities: list[Ambiguity]
    metadata_verified: Literal[False]
    ordering_basis: str


class MemoryMetadata(Record):
    created_at: str
    ended_at: str
    title: str
    thread_id: str
    source_link: str
    memory_project_root: str
    evidence_refs: list[str]
    metadata_verified: Literal[False]


class MemoryPayload(Record):
    memory_name: str
    content: str


class MemoryPrepared(Record):
    ok: Literal[True]
    status: Literal["prepared"]
    repo_path: str
    memory_name: str
    metadata: MemoryMetadata
    payload: MemoryPayload
    next_steps: list[str]
    requires_source_review: Literal[True]
    persistence_authorization_verified: Literal[False]
    evidence_semantics_verified: Literal[False]
    summary_preserved_verbatim: Literal[True]


class MemorySkipped(Record):
    ok: Literal[True]
    status: Literal["skipped"]
    payload: None
    reason: str
    persistence_authorization_verified: Literal[False]


class MemoryInvalid(Record):
    ok: Literal[False]
    error: str
    payload: None


PrepareMemoryResult = MemoryPrepared | MemorySkipped | MemoryInvalid


class TailAvailable(Record):
    status: Literal["available"]
    memory_name: str
    requested_tail_lines: int
    total_lines: int
    returned_lines: int


class TailContent(TailAvailable):
    reason: Literal["memory_tail_read"]
    reason_code: Literal["memory_tail_read"]
    resolved_path: str
    start_line: int | None
    end_line: int | None
    ends_with_newline: bool
    content: str
    line_semantics: str


class TailUnavailable(Record):
    status: Literal["unavailable"]
    reason: str
    reason_code: str


class ReadFailed(TailUnavailable):
    content: Literal[""]


class WriteCheckFailed(TailUnavailable):
    success: Literal[False]


class WriteCheck(TailAvailable):
    reason: str
    reason_code: str
    success: bool
    match_start: int | None
    match_end: int | None
    match_scope: Literal["current_tail_content_only"]


TailReadResult = TailContent | ReadFailed
WriteCheckResult = WriteCheck | WriteCheckFailed
