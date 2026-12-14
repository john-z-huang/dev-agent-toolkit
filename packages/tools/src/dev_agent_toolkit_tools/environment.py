"""Environment discovery without reading API credentials."""

from .openai.openai_client import OPENAI_ENVIRONMENT_NAMES


def get_mcp_environment() -> dict[str, list[str]]:
    return {"names": list(OPENAI_ENVIRONMENT_NAMES)}
