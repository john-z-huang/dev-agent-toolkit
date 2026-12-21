"""Validate the source supplied for single-session content generation."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


_TIMESTAMP_PATTERN = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$"
)


def _parse_timestamp(value: str) -> datetime:
    if not _TIMESTAMP_PATTERN.fullmatch(value):
        raise ValueError("时间戳必须是带时区的 ISO 8601 日期时间")
    parsed = datetime.fromisoformat(
        value[:-1] + "+00:00" if value.endswith("Z") else value
    )
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("时间戳必须包含时区")
    return parsed.astimezone(UTC)


def _normalize_timestamp(value: str) -> str:
    parsed = _parse_timestamp(value)
    precision = "microseconds" if parsed.microsecond else "seconds"
    return parsed.isoformat(timespec=precision).replace("+00:00", "Z")


def _canonical_uuid(value: str) -> str:
    try:
        return str(UUID(value))
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValueError("thread_id 必须是标准 UUID") from exc


class CodexSessionSource(BaseModel):
    """调用者提供的会话元数据；本模型只校验格式，不核验宿主事实。"""

    model_config = ConfigDict(extra="forbid")

    source_link: str = Field(
        description="原会话链接，格式为 codex://threads/<小写标准UUID>。不接受本地路径或单独的会话 ID。必须提供真实来源，不得伪造链接。此处只校验格式。"
    )
    thread_id: str | None = Field(
        default=None,
        description="可选标准 UUID；省略时由 source_link 推导，提供时须与其中的 thread ID 一致。",
    )
    created_at: str | None = Field(
        default=None,
        description="可选带时区的原会话创建时间；session_summary 生成时必需。",
    )
    ended_at: str | None = Field(
        default=None,
        description="可选带时区的宿主会话结束时间；省略/null表示未知，不接受字符串unknown，也不推算。",
    )
    title: str | None = Field(
        default=None,
        description="可选的原会话标题；session_summary 生成时必需。",
    )

    @field_validator("source_link")
    @classmethod
    def validate_source_link(cls, value: str) -> str:
        pattern = r"codex://threads/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            raise ValueError("source_link 必须严格符合 codex://threads/<小写标准UUID>")
        thread_id = _canonical_uuid(value.removeprefix("codex://threads/"))
        return f"codex://threads/{thread_id}"

    @field_validator("thread_id")
    @classmethod
    def validate_thread_id(cls, value: str | None) -> str | None:
        return _canonical_uuid(value) if value is not None else None

    @field_validator("created_at", "ended_at")
    @classmethod
    def validate_timestamps(cls, value: str | None) -> str | None:
        return _normalize_timestamp(value) if value is not None else None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        title = value.strip()
        if not title:
            raise ValueError("title 不能是空字符串")
        return title

    @model_validator(mode="after")
    def validate_metadata_consistency(self) -> CodexSessionSource:
        link_thread_id = self.source_link.rsplit("/", 1)[1]
        if self.thread_id is not None and self.thread_id != link_thread_id:
            raise ValueError("thread_id 与 source_link 中的 UUID 不一致")
        self.thread_id = link_thread_id
        if (
            self.created_at
            and self.ended_at
            and _parse_timestamp(self.ended_at) < _parse_timestamp(self.created_at)
        ):
            raise ValueError("ended_at 不能早于 created_at")
        return self
