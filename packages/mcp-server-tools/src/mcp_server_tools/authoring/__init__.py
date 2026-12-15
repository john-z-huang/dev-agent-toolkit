"""Evidence-based decisions, content generation, drafts and web search."""

from . import ai_workflow
from .ai_workflow import ContentGenerationRequest
from .results import GenerationResult


async def generate_skill_content(request: ContentGenerationRequest) -> GenerationResult:
    """Expose single-turn generation without accepting internal draft history."""
    return await ai_workflow.generate_skill_content(request)
