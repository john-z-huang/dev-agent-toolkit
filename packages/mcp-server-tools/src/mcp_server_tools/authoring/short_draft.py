"""Expand small GitHub drafting requests before the existing reviewed workflow."""

from __future__ import annotations

import asyncio
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from mcp_server_tools.repository.paths import validated_repo_path
from mcp_server_tools.repository.staged_commit import StagedDiffError, read_commit_range

from . import ai_workflow
from .ai_workflow import ContentGenerationRequest, EvidenceItem, StrictInput
from .results import GenerationResult, PriorUsage, reviewed
from .commit_evidence import range_evidence

Oid = Annotated[str, Field(pattern=r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")]


class GitChanges(StrictInput):
    repo_path: str = Field(
        description="可信本地 Git 仓库绝对根路径，仅本地使用。", min_length=1
    )
    base: Oid = Field(description="已核实目标分支的完整提交 OID。")
    head: Oid = Field(description="已核实待交付提交的完整 OID；授权读取范围后才传。")


class ShortDraft(StrictInput):
    kind: Literal["issue", "pr"] = Field(description="中文 Issue 或 PR。")
    facts: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ] = Field(description="F1：已核实的背景、验证或关联事实。无需预写正文。")
    changes: GitChanges | None = Field(
        default=None,
        description="交付已有提交时显式指定。生成 G1 范围摘录并按外发规则审核。省略或 null 不读 Git。",
    )
    repair_once: bool = Field(
        default=False,
        description="首稿审查未通过且不缺事实时允许一次改写和复审，默认不追加请求。",
    )

    async def expand(self) -> ContentGenerationRequest:
        evidence = [
            EvidenceItem(
                reference_id="F1", origin="current_observation", content=self.facts
            )
        ]
        if self.changes is not None:
            c = self.changes
            try:
                async with asyncio.timeout(15):
                    root, _ = await asyncio.to_thread(validated_repo_path, c.repo_path)
                    if root is None:
                        raise StagedDiffError("invalid_repo_path")
                    changes = await read_commit_range(root, c.base, c.head)
                    evidence.append(await range_evidence(root, c.base, c.head, changes))
            except StagedDiffError as exc:
                if str(exc).startswith("staged_diff_"):
                    raise StagedDiffError(
                        str(exc).replace("staged_diff_", "git_range_")
                    ) from None
                raise
            except (OSError, TimeoutError, ValueError):
                raise StagedDiffError("git_range_unavailable") from None
        return ContentGenerationRequest(
            kind=self.kind,
            user_request="按所给事实起草，直接给出简洁中文标题和正文。",
            evidence=evidence,
        )


async def generate_short(
    request: ContentGenerationRequest, repair_once: bool
) -> GenerationResult:
    first = await ai_workflow.generate_skill_content(request, stop_on_missing=True)
    if not repair_once or not reviewed(first) or first["adoptable"]:
        return first
    # Only a completed negative review can trigger one rewrite. No recursive retry.
    revised = await ai_workflow.generate_skill_content(
        request,
        stop_on_missing=True,
        revision_context={
            "previous_candidate": first["candidate"],
            "previous_review": first["quality_review"],
            "feedback": [],
        },
    )
    revised["prior_usage"] = PriorUsage(
        generation=first["usage"], review=first["quality_review_usage"]
    )
    return revised
