"""Serve an application-provided in-memory Skill snapshot (SEP-2640)."""

from collections.abc import Mapping
from hashlib import sha256
from pathlib import PurePosixPath
from types import MappingProxyType
from urllib.parse import quote

import yaml
from mcp.server import ServerRequestContext
from mcp.server.extension import Extension, MethodBinding, ResourceBinding
from mcp.server.mcpserver.resources import TextResource
from mcp.shared.exceptions import MCPError
from mcp.types import INVALID_PARAMS, Resource
from pydantic import JsonValue, TypeAdapter, ValidationError

from .models import (
    GetSkillResult,
    ListSkillsParams,
    ListSkillsResult,
    ReadDirectoryResult,
    Skill,
    SkillFrontmatter,
    SkillResourceManifestEntry,
    SkillsSettings,
    SkillUriParams,
)

_METADATA = TypeAdapter(dict[str, JsonValue])
_VERSIONS = frozenset({"2026-07-28"})


def _frontmatter(name: str, data: bytes) -> SkillFrontmatter:
    entry = data.decode("utf-8").splitlines()
    if not entry or entry[0] != "---":
        raise ValueError(f"Missing Skill frontmatter: {name}")
    try:
        frontmatter = SkillFrontmatter.model_validate(
            _METADATA.validate_python(
                yaml.safe_load("\n".join(entry[1 : entry.index("---", 1)])), strict=True
            )
        )
    except ValidationError as exc:
        raise ValueError(f"Invalid Skill metadata: {name}") from exc
    if frontmatter.name != name:
        raise ValueError(f"Invalid Skill metadata: {name}")
    return frontmatter


def _add_to_directory(
    children: dict[str, list[Resource]],
    registered: set[str],
    root: str,
    path: str,
    uri: str,
    mime: str,
) -> None:
    parent = root
    for part in PurePosixPath(path).parts[:-1]:
        directory = f"{parent}/{quote(part)}"
        if directory in registered:
            raise ValueError(f"Directory conflicts with resource: {directory}")
        if directory not in children:
            children[directory] = []
            children[parent].append(
                Resource(uri=directory, name=part, mime_type="inode/directory")
            )
        parent = directory
    children[parent].append(
        Resource(uri=uri, name=PurePosixPath(path).name, mime_type=mime)
    )


class SkillsExtension(Extension):
    """Publish UTF-8 files keyed by Skill name and relative POSIX path."""

    identifier = "io.modelcontextprotocol/skills"

    def __init__(self, snapshot: Mapping[str, Mapping[str, bytes]]) -> None:
        skills: dict[str, Skill] = {}
        bindings = []
        registered: set[str] = set()
        children: dict[str, list[Resource]] = {}
        for name, files in snapshot.items():
            if not name or name in {".", ".."} or quote(name, safe="") != name:
                raise ValueError(f"Invalid Skill name: {name}")
            if "SKILL.md" not in files:
                raise ValueError(f"Missing Skill entry: {name}")
            root = f"skill://{name}"
            entry_uri = f"{root}/SKILL.md"
            frontmatter = _frontmatter(name, files["SKILL.md"])
            manifest: list[SkillResourceManifestEntry] = []
            children[root] = []
            for path, data in files.items():
                if "\\" in path or any(
                    part in {"", ".", ".."} for part in path.split("/")
                ):
                    raise ValueError(f"Invalid Skill resource path: {path}")
                uri = f"{root}/{quote(path)}"
                if uri in registered or uri in children:
                    raise ValueError(f"Duplicate resource URI: {uri}")
                registered.add(uri)
                mime = {".md": "text/markdown", ".py": "text/x-python"}.get(
                    PurePosixPath(path).suffix, "text/plain"
                )
                manifest.append(
                    SkillResourceManifestEntry(
                        uri=uri,
                        size=len(data),
                        digest=f"sha256:{sha256(data).hexdigest()}",
                    )
                )
                bindings.append(
                    ResourceBinding(
                        TextResource(
                            uri=uri,
                            mime_type=mime,
                            text=data.decode("utf-8"),
                            name=frontmatter.name
                            if uri == entry_uri
                            else PurePosixPath(path).name,
                            description=frontmatter.description
                            if uri == entry_uri
                            else None,
                        )
                    )
                )

                _add_to_directory(children, registered, root, path, uri, mime)
            manifest.sort(key=lambda item: item.uri)
            skills[entry_uri] = Skill(
                uri=entry_uri,
                frontmatter=frontmatter,
                resources=tuple(manifest),
            )

        self._bindings = tuple(bindings)
        self._directories = MappingProxyType(
            {key: tuple(items) for key, items in children.items()}
        )
        self._skills = MappingProxyType(skills)

    @property
    def entry_uris(self) -> frozenset[str]:
        return frozenset(self._skills)

    def settings(self) -> dict[str, JsonValue]:
        return SkillsSettings(directoryRead=True).model_dump(mode="json", by_alias=True)

    def resources(self) -> tuple[ResourceBinding, ...]:
        return self._bindings

    def methods(self) -> tuple[MethodBinding, ...]:
        return (
            MethodBinding("skills/list", ListSkillsParams, self._list, _VERSIONS),
            MethodBinding("skills/get", SkillUriParams, self._get, _VERSIONS),
            MethodBinding(
                "resources/directory/read", SkillUriParams, self._directory, _VERSIONS
            ),
        )

    async def _list(
        self, ctx: ServerRequestContext, params: ListSkillsParams
    ) -> ListSkillsResult:
        return ListSkillsResult(skills=list(self._skills.values()))

    async def _get(
        self, ctx: ServerRequestContext, params: SkillUriParams
    ) -> GetSkillResult:
        skill = self._skills.get(params.uri)
        if skill is None:
            raise MCPError(INVALID_PARAMS, "Unknown Skill")
        return GetSkillResult(skill=skill)

    async def _directory(
        self, ctx: ServerRequestContext, params: SkillUriParams
    ) -> ReadDirectoryResult:
        children = self._directories.get(params.uri)
        if children is None:
            raise MCPError(INVALID_PARAMS, "Unknown Skill directory")
        return ReadDirectoryResult(resources=children)
