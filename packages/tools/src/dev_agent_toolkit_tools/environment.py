"""Environment discovery without reading API credentials."""

from .openai.openai_client import OPENAI_ENVIRONMENT_NAMES
from .results import EnvironmentResult


def get_mcp_environment() -> EnvironmentResult:
    return {"names": list(OPENAI_ENVIRONMENT_NAMES)}
