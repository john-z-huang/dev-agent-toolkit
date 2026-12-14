"""Evidence-based decisions, content generation, drafts and web search."""

from typing import Any

from . import ai_workflow
from .ai_workflow import ContentGenerationRequest


async def generate_skill_content(request: ContentGenerationRequest) -> dict[str, Any]:
    """Expose single-turn generation without accepting internal draft history."""
    return await ai_workflow.generate_skill_content(request)
