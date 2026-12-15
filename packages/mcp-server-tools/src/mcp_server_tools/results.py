"""Wire records validated by the MCP SDK. Missing keys and explicit nulls differ."""

from pydantic import ConfigDict, with_config
from typing_extensions import TypedDict


@with_config(ConfigDict(extra="forbid", strict=True, allow_inf_nan=False))
class Record(TypedDict):
    """An object with only the fields declared by the tool."""


class EnvironmentResult(Record):
    names: list[str]


class BuildInfoResult(Record):
    server_version: str | None
    git_commit: str | None
