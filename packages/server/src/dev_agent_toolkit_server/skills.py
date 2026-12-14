"""Serve the bundled Skill from a single, process-local snapshot (SEP-2640)."""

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

from .skill_files import skill_files

_ROOT = "skill://dev-agent-toolkit"
ENTRY_URI = f"{_ROOT}/SKILL.md"
_VERSIONS = frozenset({"2026-07-28"})
_COMPLETE = {"resultType": "complete", "ttlMs": 300000, "cacheScope": "public"}


class _ListParams(BaseModel, extra="forbid"):
    # This snapshot never issues a cursor. Any supplied cursor is invalid.
    meta: dict[str, Any] | None = Field(alias="_meta", default=None)


class _UriParams(_ListParams):
    uri: str


def _snapshot() -> dict[str, bytes]:
    package = Path(__file__).resolve().parent
    root = package / "_skill"
    if package.parent.parts[-3:] == ("packages", "server", "src"):
        # Editable workspace only. Neither cwd nor the user's Skill installation
        # participates in locating or resolving a resource.
        root = package.parents[3] / "skills/dev-agent-toolkit"
    return {name: path.read_bytes() for name, path in skill_files(root).items()}


class SkillsExtension(Extension):
    identifier = "io.modelcontextprotocol/skills"

    def __init__(self) -> None:
        files = _snapshot()
        entry = files["SKILL.md"].decode("utf-8").splitlines()
        if entry[0] != "---":
            raise ValueError("Missing Skill frontmatter")
        frontmatter = yaml.safe_load("\n".join(entry[1 : entry.index("---", 1)]))
        manifest = []
        bindings = []
        children: dict[str, list[dict[str, str]]] = {_ROOT: []}
        for path, data in files.items():
            uri = f"{_ROOT}/{quote(path)}"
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
                        if uri == ENTRY_URI
                        else Path(path).name,
                        description=frontmatter["description"]
                        if uri == ENTRY_URI
                        else None,
                    )
                )
            )

            parent = _ROOT
            for part in Path(path).parts[:-1]:
                directory = f"{parent}/{quote(part)}"
                if directory not in children:
                    children[directory] = []
                    children[parent].append(
                        {"uri": directory, "name": part, "mimeType": "inode/directory"}
                    )
                parent = directory
            children[parent].append(
                {"uri": uri, "name": Path(path).name, "mimeType": mime}
            )

        self._bindings = tuple(bindings)
        self._directories = MappingProxyType(
            {key: tuple(items) for key, items in children.items()}
        )
        self._skill = {
            "uri": ENTRY_URI,
            "frontmatter": frontmatter,
            "resources": sorted(manifest, key=lambda item: item["uri"]),
        }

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
        return {**_COMPLETE, "skills": [self._skill]}

    async def _get(
        self, ctx: ServerRequestContext, params: _UriParams
    ) -> dict[str, Any]:
        if params.uri != ENTRY_URI:
            raise MCPError(INVALID_PARAMS, "Unknown Skill")
        return {**_COMPLETE, "skill": self._skill}

    async def _directory(
        self, ctx: ServerRequestContext, params: _UriParams
    ) -> dict[str, Any]:
        children = self._directories.get(params.uri)
        if children is None:
            raise MCPError(INVALID_PARAMS, "Unknown Skill directory")
        return {**_COMPLETE, "resources": children}
