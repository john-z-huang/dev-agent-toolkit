"""Typed requests and results for the MCP Skills extension (SEP-2640)."""

from typing import Literal

from mcp.types import CacheableResult, Resource
from pydantic import BaseModel, ConfigDict, Field, JsonValue


class ListSkillsParams(BaseModel, extra="forbid"):
    """The in-memory snapshot is unpaginated and issues no cursors."""

    meta: dict[str, JsonValue] | None = Field(alias="_meta", default=None)


class SkillUriParams(ListSkillsParams):
    uri: str = Field(min_length=1)


class SkillsSettings(BaseModel):
    directory_read: bool = Field(alias="directoryRead")


class SkillFrontmatter(BaseModel):
    # SKILL.md permits additional author-supplied metadata.
    model_config = ConfigDict(extra="allow", strict=True)
    name: str = Field(min_length=1)
    description: str = Field(pattern=r"\S")


class SkillResourceManifestEntry(BaseModel, frozen=True):
    uri: str
    size: int = Field(ge=0)
    digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")


class Skill(BaseModel, frozen=True):
    uri: str
    frontmatter: SkillFrontmatter
    resources: tuple[SkillResourceManifestEntry, ...] = Field(min_length=1)


class _SnapshotResult(CacheableResult):
    result_type: Literal["complete"] = "complete"
    ttl_ms: int = Field(default=300000, ge=0)
    cache_scope: Literal["public", "private"] = "public"


class ListSkillsResult(_SnapshotResult):
    skills: list[Skill]


class GetSkillResult(_SnapshotResult):
    skill: Skill


class ReadDirectoryResult(_SnapshotResult):
    resources: tuple[Resource, ...]
