"""Evidence-based decisions, content generation, drafts and web search."""

from . import ai_workflow
from .ai_workflow import ContentGenerationRequest
from .results import GenerationResult
from .short_draft import ShortDraft, generate_short
from ..repository.staged_commit import StagedDiffError


async def generate_skill_content(
    request: ContentGenerationRequest | ShortDraft,
) -> GenerationResult:
    """Expose single-turn generation without accepting internal draft history."""
    if isinstance(request, ShortDraft):
        try:
            expanded = await request.expand()
        except StagedDiffError as error:
            return {"ok": False, "adoptable": False, "error_code": str(error)}
        return await generate_short(expanded, request.repair_once)
    return await ai_workflow.generate_skill_content(request)
