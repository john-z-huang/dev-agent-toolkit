"""Serve the bundled Skills from a single, process-local snapshot (SEP-2640)."""

from hashlib import sha256
from pathlib import Path
from types import MappingProxyType
from typing import Any
from urllib.parse import quote

import yaml
from mcp.server import ServerRequestContext
from mcp.server.extension import Extension, MethodBinding, ResourceBinding
from mcp.server.mcpserver.resources import TextResource
from mcp.shared.exceptions import MCPError
from mcp.types import INVALID_PARAMS
from pydantic import BaseModel, Field

from .skill_files import SKILL_NAMES, skill_files

ENTRY_URIS = frozenset(f"skill://{name}/SKILL.md" for name in SKILL_NAMES)
_VERSIONS = frozenset({"2026-07-28"})
_COMPLETE = {"resultType": "complete", "ttlMs": 300000, "cacheScope": "public"}


class _ListParams(BaseModel, extra="forbid"):
    # This snapshot never issues a cursor. Any supplied cursor is invalid.
    meta: dict[str, Any] | None = Field(alias="_meta", default=None)


class _UriParams(_ListParams):
    uri: str


def _snapshot() -> dict[str, dict[str, Path]]:
    package = Path(__file__).resolve().parent
    root = package / "_skills"
    if package.parent.parts[-3:] == ("packages", "server", "src"):
        # Editable workspace only. Neither cwd nor the user's Skill installation
        # participates in locating or resolving a resource.
        root = package.parents[3] / "skills"
    return skill_files(root)


def _frontmatter(name: str, data: bytes) -> dict[str, Any]:
    entry = data.decode("utf-8").splitlines()
    if not entry or entry[0] != "---":
        raise ValueError(f"Missing Skill frontmatter: {name}")
    frontmatter = yaml.safe_load("\n".join(entry[1 : entry.index("---", 1)]))
    if (
        not isinstance(frontmatter, dict)
        or frontmatter.get("name") != name
        or not isinstance(frontmatter.get("description"), str)
        or not frontmatter["description"].strip()
    ):
        raise ValueError(f"Invalid Skill metadata: {name}")
    return frontmatter


def _add_to_directory(
    children: dict[str, list[dict[str, str]]],
    registered: set[str],
    root: str,
    path: str,
    uri: str,
    mime: str,
) -> None:
    parent = root
    for part in Path(path).parts[:-1]:
        directory = f"{parent}/{quote(part)}"
        if directory in registered:
            raise ValueError(f"Directory conflicts with resource: {directory}")
        if directory not in children:
            children[directory] = []
            children[parent].append(
                {
                    "uri": directory,
                    "name": part,
                    "mimeType": "inode/directory",
                }
            )
        parent = directory
    children[parent].append({"uri": uri, "name": Path(path).name, "mimeType": mime})


class SkillsExtension(Extension):
    identifier = "io.modelcontextprotocol/skills"

    def __init__(self) -> None:
        skills = {}
        bindings = []
        registered: set[str] = set()
        children: dict[str, list[dict[str, str]]] = {}
        for name, paths in _snapshot().items():
            root = f"skill://{name}"
            entry_uri = f"{root}/SKILL.md"
            if entry_uri in skills:
                raise ValueError(f"Duplicate Skill entry: {entry_uri}")
            files = {path: file.read_bytes() for path, file in paths.items()}
            frontmatter = _frontmatter(name, files["SKILL.md"])
            manifest = []
            children[root] = []
            for path, data in files.items():
                uri = f"{root}/{quote(path)}"
                if uri in registered or uri in children:
                    raise ValueError(f"Duplicate resource URI: {uri}")
                registered.add(uri)
                mime = "text/markdown" if path.endswith(".md") else "text/x-python"
                manifest.append(
                    {
                        "uri": uri,
                        "size": len(data),
                        "digest": f"sha256:{sha256(data).hexdigest()}",
                    }
                )
                bindings.append(
                    ResourceBinding(
                        TextResource(
                            uri=uri,
                            mime_type=mime,
                            text=data.decode("utf-8"),
                            name=frontmatter["name"]
                            if uri == entry_uri
                            else Path(path).name,
                            description=frontmatter["description"]
                            if uri == entry_uri
                            else None,
                        )
                    )
                )

                _add_to_directory(children, registered, root, path, uri, mime)
            skills[entry_uri] = {
                "uri": entry_uri,
                "frontmatter": frontmatter,
                "resources": sorted(manifest, key=lambda item: item["uri"]),
            }

        self._bindings = tuple(bindings)
        self._directories = MappingProxyType(
            {key: tuple(items) for key, items in children.items()}
        )
        self._skills = MappingProxyType(skills)

    def settings(self) -> dict[str, Any]:
        return {"directoryRead": True}

    def resources(self) -> tuple[ResourceBinding, ...]:
        return self._bindings

    def methods(self) -> tuple[MethodBinding, ...]:
        return (
            MethodBinding("skills/list", _ListParams, self._list, _VERSIONS),
            MethodBinding("skills/get", _UriParams, self._get, _VERSIONS),
            MethodBinding(
                "resources/directory/read", _UriParams, self._directory, _VERSIONS
            ),
        )

    async def _list(
        self, ctx: ServerRequestContext, params: _ListParams
    ) -> dict[str, Any]:
        return {**_COMPLETE, "skills": list(self._skills.values())}

    async def _get(
        self, ctx: ServerRequestContext, params: _UriParams
    ) -> dict[str, Any]:
        skill = self._skills.get(params.uri)
        if skill is None:
            raise MCPError(INVALID_PARAMS, "Unknown Skill")
        return {**_COMPLETE, "skill": skill}

    async def _directory(
        self, ctx: ServerRequestContext, params: _UriParams
    ) -> dict[str, Any]:
        children = self._directories.get(params.uri)
        if children is None:
            raise MCPError(INVALID_PARAMS, "Unknown Skill directory")
        return {**_COMPLETE, "resources": children}
