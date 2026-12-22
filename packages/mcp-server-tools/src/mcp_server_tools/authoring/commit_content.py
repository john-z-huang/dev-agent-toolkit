"""Draft a commit message from the Git index without modifying it."""

from __future__ import annotations

import asyncio

from pydantic import Field, StrictBool

from mcp_server_tools.repository.paths import validated_repo_path
from mcp_server_tools.repository.staged_commit import (
    StagedDiff,
    StagedDiffError,
    commit_snapshot,
    read_staged_diff,
)

from . import ai_workflow
from .ai_workflow import ContentGenerationRequest, EvidenceItem
from .commit_evidence import staged_evidence
from .results import CommitDraft, CommitMessageResult, GenerationFailure, Snapshot

_REQUEST = (
    "为当前整个暂存区起草一个简洁的提交标题，必要时附正文。证据覆盖各暂存文件和 hunk。改动行按 hunk 或按文件摘录。"
    "摘要只需说明证据支持的主要行为和范围。细节不够时概括到可证实的层级，省略次要实现、"
    "未验证的动机和测试运行结果。无需逐行审查、枚举每个文件或补齐可选正文。"
    "只有确实无法从证据判断主要变更时才记录必需的缺失事实。"
)


class _StagedCommitRequest(ContentGenerationRequest):
    """每个暂存文件对应一条自动提取的证据，仅受字节预算约束。"""

    evidence: list[EvidenceItem] = Field(min_length=1)


def _staged_request(staged: StagedDiff) -> ContentGenerationRequest:
    for compact, samples_by_budget in ((False, (5, 3, 2, 1, 0)), (True, (2, 1, 0))):
        for samples in samples_by_budget:
            evidence = staged_evidence(staged, samples, compact=compact)
            if evidence is not None:
                request = _StagedCommitRequest(
                    kind="commit_message", user_request=_REQUEST, evidence=evidence
                )
                if ai_workflow.commit_request_fits(request):
                    return request
    raise StagedDiffError("staged_diff_too_large")


def _staged_error(code: str) -> GenerationFailure:
    return {"ok": False, "adoptable": False, "error_code": code}


async def generate_git_commit_message(
    repo_path: str, compact: StrictBool = False
) -> CommitMessageResult:
    try:
        root, _ = await asyncio.to_thread(validated_repo_path, repo_path)
    except (OSError, UnicodeError):
        return _staged_error("staged_diff_unavailable")
    if root is None:
        return _staged_error("invalid_repo_path")
    try:
        staged = await read_staged_diff(root)
        snapshot = await asyncio.to_thread(commit_snapshot, root, staged.sha256)
        request = _staged_request(staged)
    except StagedDiffError as error:
        return _staged_error(str(error))

    result = await ai_workflow.generate_skill_content(request)
    if not result["ok"]:
        return {**result, "adoptable": False}
    try:
        current = await read_staged_diff(root)
        current_snapshot = await asyncio.to_thread(
            commit_snapshot, root, current.sha256
        )
    except StagedDiffError as error:
        code = str(error)
        return _staged_error(
            "staged_diff_changed" if code == "no_staged_changes" else code
        )
    if current_snapshot != snapshot:
        return _staged_error("staged_diff_changed")

    candidate = result["candidate"]
    message = candidate["title"]
    if candidate["content"].strip():
        message += "\n\n" + candidate["content"]
    draft: CommitDraft = {
        "ok": True,
        "adoptable": not candidate["missing_facts"],
        "message": message,
        "snapshot": Snapshot(
            branch=snapshot.branch,
            head_oid=snapshot.head_oid,
            staged_sha256=snapshot.staged_sha256,
        ),
        "missing_facts": candidate["missing_facts"],
        "review_notes": candidate["review_notes"],
        "requires_agent_review": True,
    }
    if compact:
        return {**draft, "staged_path_count": len(staged.files)}
    return {**draft, "staged_paths": staged.paths, "staged_sha256": staged.sha256}
