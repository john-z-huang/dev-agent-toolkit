"""Worktree, publication and recovery snapshots returned by Git operations."""

from typing import Annotated, Literal, NotRequired

from pydantic import Field

from ..repository.results import Failure
from ..results import Record


class Worktree(Record):
    path: str
    head: NotRequired[str]
    branch: NotRequired[str]
    detached: NotRequired[bool]
    locked: NotRequired[bool]


class WorktreeList(Record):
    ok: Literal[True]
    repo_path: str
    worktrees: list[Worktree]
    error: None


class WorktreeListFailure(Failure):
    repo_path: NotRequired[str]
    worktrees: list[Worktree]


ListWorktreesResult = WorktreeList | WorktreeListFailure


class WorktreeChange(Record):
    ok: bool
    repo_path: str
    target_worktree_path: str
    branch_name: str
    error: str | None


class NewWorktree(WorktreeChange):
    base_branch: str


CreateWorktreeResult = NewWorktree | Failure
RemoveWorktreeResult = WorktreeChange | Failure


class FileEntry(Record):
    path: str
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    size: Annotated[int, Field(ge=0)]


class FileManifest(Record):
    ok: bool
    repo_path: str
    entries: list[FileEntry]
    unsupported_paths: list[str]
    note: str


class ManifestFailed(Failure):
    entries: list[FileEntry]


ManifestResult = FileManifest | ManifestFailed


class FilesCopied(Record):
    ok: Literal[True]
    copied: list[str]
    target_worktree_path: str
    staged: Literal[False]


class CopyFailed(Failure):
    copied: list[str]


CopyResult = FilesCopied | CopyFailed


class CreateBranchResult(Record):
    ok: bool
    created: bool | None
    repo_path: str | None
    branch_name: str
    start_head_oid: str | None
    error_code: str | None
    error: str | None
    needs_review: bool


class OperationError(Record):
    ok: bool
    repo_path: str | None
    error_code: str | None
    error: str | None


class RecoveryContext(Record):
    status: Literal[
        "none", "unknown", "unmanaged", "managed_in_progress", "needs_review"
    ]
    operation_id: str | None
    kind: NotRequired[str | None]
    error_code: NotRequired[str | None]
    error: NotRequired[str | None]
    branch_name: NotRequired[str]
    original_head_oid: NotRequired[str]
    base_oid: NotRequired[str]
    current_head_oid: NotRequired[str]
    old_base_oid: NotRequired[str | None]
    allowed_paths: NotRequired[list[str]]
    conflict_paths: NotRequired[list[str]]
    untracked_paths: NotRequired[list[str]]
    ignored_paths: NotRequired[list[str]]
    detached_head: NotRequired[bool]


SyncStatus = Literal["up_to_date", "fast_forwardable", "diverged", "blocked", "unknown"]
OperationKind = Literal["merge", "rebase"]
MergeType = Literal["up_to_date", "fast_forward", "merge_commit"]


class RecoveryFields(Record):
    recovery_context: RecoveryContext
    current_state_fingerprint: str | None


class OperationFlags(Record, total=False):
    """If the worktree cannot be inspected, no marker observations are available."""

    merge: bool
    rebase_merge: bool
    rebase_apply: bool
    cherry_pick: bool
    revert: bool
    sequencer: bool
    bisect: bool


class AuditDetails(RecoveryFields):
    base_ref: str
    head_oid: str | None
    branch_name: str | None
    base_oid: str | None
    merge_base_oid: str | None
    ahead_by: int | None
    behind_by: int | None
    dirty: bool | None
    dirty_paths_count: int
    detached: bool | None
    locked: bool | None
    worktree_locked: bool | None
    metadata_locked: bool | None
    unmerged_index: bool | None
    operation_in_progress: bool | None
    operation_flags: OperationFlags
    publication_status: Literal["published", "unpublished", "unknown"]
    publication_remote_oid: str | None
    publication_remote: str | None
    network_accessed: bool


class AuditSyncResult(OperationError, AuditDetails):
    status: SyncStatus
    observed_at: str


class FetchResult(OperationError):
    remote: str
    branch_name: str
    fetch_ref: str | None
    previous_oid: str | None
    fetched_oid: str | None
    fetched_at: str | None
    fetch_head_written: bool | None
    objects_may_be_downloaded: bool
    tracking_ref_updated: bool | None
    network_accessed: bool
    needs_review: bool


class SyncResult(OperationError):
    branch_name: str
    base_ref: str
    action_started: bool
    needs_review: bool
    conflict_paths: list[str]
    ignored_path_collisions: list[str]
    head_oid_before: str | None
    head_oid_after: str | None
    base_oid: str | None
    network_accessed: bool
    remote: NotRequired[str]
    publication_remote_oid: NotRequired[str | None]
    operation_id: NotRequired[str]
    still_in_progress: NotRequired[bool]
    recovery_context: NotRequired[RecoveryContext]
    current_state_fingerprint: NotRequired[str | None]


class MergeResult(SyncResult):
    merged: bool | None
    merge_type: MergeType | None


class RebaseResult(SyncResult):
    rebased: bool | None
    old_base_oid: str | None


class RecoveryResult(OperationError):
    kind: Literal["merge", "rebase"]
    action: Literal["continue", "abort"]
    operation_id: str
    action_started: bool
    network_accessed: bool
    still_in_progress: bool
    completed: bool
    aborted: bool
    needs_review: bool
    recovery_context: RecoveryContext | None
    current_state_fingerprint: str | None
    head_oid_before: NotRequired[str | None]
    head_oid_after: NotRequired[str | None]
