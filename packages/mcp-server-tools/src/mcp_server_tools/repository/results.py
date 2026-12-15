"""Repository actions and the subset of GitHub CLI data exposed to clients."""

from typing import Literal, NotRequired

from typing_extensions import TypedDict

from ..results import Record


class Failure(Record):
    ok: Literal[False]
    error: str


class BranchChange(Record):
    ok: bool
    repo_path: str
    branch_name: str
    error: str | None


BranchResult = BranchChange | Failure


class UpstreamFetch(BranchChange):
    remote: Literal["upstream"]


UpstreamResult = UpstreamFetch | Failure


class IssuePush(BranchChange):
    repo: str
    issue_number: int


PushIssueResult = IssuePush | Failure


class ForkPush(Record):
    ok: bool
    repo_path: str
    repo: str
    branch: Literal["main"]
    error: str | None


PushForkResult = ForkPush | Failure


class Staged(Record):
    ok: Literal[True]
    repo_path: str
    staged_paths: list[str]


class StageFailed(Failure):
    staged_paths: list[str]


StageResult = Staged | StageFailed


class StagedCheck(Record):
    passed: bool
    diagnostics: list[str]
    error: NotRequired[str]
    exit_code: NotRequired[int]


class MessageCheck(Record):
    passed: bool
    subject: str
    errors: list[str]


class Committed(Record):
    ok: Literal[True]
    committed: Literal[True]
    commit_oid: str
    message: str
    paths: list[str]
    status: list[str]


class CommitFailed(Failure):
    committed: NotRequired[Literal[True]]
    staged_paths: NotRequired[list[str]]
    diagnostics: NotRequired[list[str]]
    message_check: NotRequired[MessageCheck]


class SnapshotRejected(Record):
    ok: Literal[False]
    error_code: Literal["commit_snapshot_changed", "commit_snapshot_unavailable"]


CommitResult = Committed | CommitFailed | SnapshotRejected


class Cleanup(Record):
    actions: list[str]


class CleanupCompleted(Cleanup):
    repo: str | None
    pr_number: int
    completed: Literal[True]


class CleanupFailed(Cleanup):
    completed: Literal[False]
    error: str


CleanupResult = CleanupCompleted | CleanupFailed


# core.hooksPath is a Git configuration key, including the literal dot.
HooksConfigured = TypedDict(
    "HooksConfigured",
    {
        "ok": bool,
        "repo_path": str,
        "core.hooksPath": Literal[".githooks"],
        "error": str | None,
    },
)
HooksResult = HooksConfigured | Failure


class GitHubOwner(Record):
    login: str
    id: NotRequired[str]
    name: NotRequired[str | None]
    databaseId: NotRequired[int]


class ParentRepository(Record):
    name: str
    owner: GitHubOwner
    id: NotRequired[str]


class DefaultBranch(Record):
    name: str


class GitHubRepository(Record):
    nameWithOwner: str
    defaultBranchRef: DefaultBranch | None
    parent: ParentRepository | None


class RepositoryState(Record):
    ok: bool
    repo_path: str
    current_branch: str | None
    status_lines: list[str]
    remotes: list[str]
    github: GitHubRepository | None
    github_error: str | None
    errors: list[str]


AuditRepositoryResult = RepositoryState | Failure


class Label(Record):
    name: str
    description: NotRequired[str | None]
    color: NotRequired[str]
    id: NotRequired[str]


class LabelList(Record):
    ok: Literal[True]
    repo: str
    labels: list[Label]
    limit: int


class LabelsFailed(Failure):
    labels: list[Label]
    repo: NotRequired[str]


LabelsResult = LabelList | LabelsFailed


class Issue(Record):
    number: int
    title: str
    state: str
    labels: list[Label]
    assignees: list[GitHubOwner]


class PullRequest(Record):
    number: int
    title: str
    state: str
    baseRefName: str
    headRefName: str
    body: str
    assignees: list[GitHubOwner]


class CreationFailure(Failure):
    created: Literal[False]


class IssueReadbackFailed(Failure):
    created: Literal[True]
    issue_number: NotRequired[int]


class PullReadbackFailed(Failure):
    created: Literal[True]
    pr_number: NotRequired[int]


class Created(Record):
    ok: bool
    created: Literal[True]
    repo: str
    error: str | None


class CreatedIssue(Created):
    issue: Issue


class CreatedPullRequest(Created):
    pull_request: PullRequest


CreateIssueResult = CreatedIssue | CreationFailure | IssueReadbackFailed
CreatePullResult = CreatedPullRequest | CreationFailure | PullReadbackFailed


class RequiredCheck(Record):
    name: str
    bucket: str


class MergeFailed(Failure):
    checks: NotRequired[list[RequiredCheck]]


class MergeCommit(Record):
    oid: str


class MergeDetails(Record):
    number: int
    state: str
    baseRefName: str
    headRefName: str
    mergedAt: str | None
    mergeCommit: MergeCommit | None


class MergeReadback(Record):
    ok: bool
    merged: bool
    repo: str
    pull_request: MergeDetails | None
    pre_merge_head_oid: str | None
    error: str | None


MergePullResult = MergeReadback | MergeFailed
