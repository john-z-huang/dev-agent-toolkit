"""Shared limits for tool operations exposed through MCP and the local CLI."""

from typing import Final

MAX_UPLOAD_BYTES: Final = 1024 * 1024
MAX_FILES_PER_CALL: Final = 500
