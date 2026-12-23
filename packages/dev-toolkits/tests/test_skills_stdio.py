"""Exercise the Skills wire contract against both source and installed servers."""

import asyncio
import hashlib
import sys
import unittest
from pathlib import Path
from typing import Any
from urllib.parse import quote

import yaml
from mcp import Client, StdioServerParameters, types
from mcp.shared.exceptions import MCPError
from pydantic import TypeAdapter

SOURCE = Path(__file__).resolve().parents[3] / "skills"
ROOT = "skill://local-mcp-tools"
ENTRY = f"{ROOT}/SKILL.md"
SOURCE_SERVER = StdioServerParameters(
    command=sys.executable, args=["-m", "dev_toolkits_mcp_server_cli"]
)


async def request(client, method, **params):
    return await client.session.send_request(
        types.Request[dict[str, Any], str](method=method, params=params),
        TypeAdapter(dict[str, Any]),
    )


async def check_snapshot(test, server, source=SOURCE, files=None):
    if files is None:
        files = {
            p
            for entry in source.glob("*/SKILL.md")
            for p in entry.parent.rglob("*")
            if p.is_file() and p.suffix in {".md", ".py", ".sh"}
        }
    async with asyncio.timeout(30), Client(server, cache=None) as client:
        test.assertEqual(client.protocol_version, "2026-07-28")
        test.assertEqual(client.server_info.name, "dev-toolkits-mcp-server-cli")
        capabilities = client.server_capabilities
        test.assertIsNotNone(capabilities.resources)
        test.assertIs(
            capabilities.extensions["io.modelcontextprotocol/skills"]["directoryRead"],
            True,
        )
        test.assertEqual(len((await client.list_tools()).tools), 45)

        async def complete(method, **params):
            result = await request(client, method, **params)
            test.assertEqual(result["resultType"], "complete")
            test.assertEqual(result["ttlMs"], 300000)
            test.assertEqual(result["cacheScope"], "public")
            test.assertNotIn("nextCursor", result)
            return result

        test.assertLess(len(client.instructions.encode()), 8664)
        skills = (await complete("skills/list"))["skills"]
        entries = {str(e.uri): e for e in (await client.list_resources()).resources}
        expected = {
            f"skill://{entry.parent.name}/SKILL.md"
            for entry in source.glob("*/SKILL.md")
        }
        test.assertIn("skill://project-versioning/SKILL.md", expected)
        test.assertIn("skill://code-lint-format/SKILL.md", expected)
        test.assertIn("skill://local-cli-tools/SKILL.md", expected)
        test.assertIn("skill://session-history/SKILL.md", expected)
        test.assertCountEqual([s["uri"] for s in skills], expected)
        test.assertEqual(set(entries), expected)
        for skill in skills:
            uri = skill["uri"]
            test.assertEqual((await complete("skills/get", uri=uri))["skill"], skill)
            root = uri.removesuffix("/SKILL.md")
            directory_root = source / root.removeprefix("skill://")
            test.assertEqual(skill["frontmatter"]["name"], directory_root.name)
            yaml_text = (
                (directory_root / "SKILL.md")
                .read_text(encoding="utf-8")
                .split("---", 2)[1]
            )
            test.assertEqual(skill["frontmatter"], yaml.safe_load(yaml_text))
            entry = entries[uri]
            test.assertEqual(entry.uri, uri)
            test.assertEqual(entry.name, skill["frontmatter"]["name"])
            test.assertEqual(entry.description, skill["frontmatter"]["description"])
            test.assertEqual(entry.mime_type, "text/markdown")

            manifest = []
            for path in sorted(files):
                if not path.is_relative_to(directory_root):
                    continue
                uri = f"{root}/{quote(path.relative_to(directory_root).as_posix())}"
                data = path.read_bytes()
                manifest.append(
                    {
                        "uri": uri,
                        "size": len(data),
                        "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
                    }
                )
                (file,) = (await client.read_resource(uri)).contents
                test.assertEqual(file.uri, uri)
                test.assertEqual(file.text.encode("utf-8"), data, uri)
            test.assertEqual(
                skill["resources"], sorted(manifest, key=lambda item: item["uri"])
            )

            pending = [(root, directory_root)]
            while pending:
                uri, directory = pending.pop()
                children = (await complete("resources/directory/read", uri=uri))[
                    "resources"
                ]
                test.assertCountEqual(
                    [item["name"] for item in children],
                    [
                        p.name
                        for p in directory.iterdir()
                        if p in files or any(p in file.parents for file in files)
                    ],
                )
                for item in children:
                    path = directory / item["name"]
                    test.assertEqual(item["uri"], f"{uri}/{quote(path.name)}")
                    test.assertEqual(
                        item["mimeType"] == "inode/directory", path.is_dir()
                    )
                    if path.is_dir():
                        pending.append((item["uri"], path))


class SkillsStdioTests(unittest.IsolatedAsyncioTestCase):
    async def test_complete_snapshot(self):
        await check_snapshot(self, SOURCE_SERVER)

    async def test_invalid_params_do_not_escape_the_index(self):
        async with Client(SOURCE_SERVER) as client:
            for method, params in (
                ("skills/get", {"uri": "skill://other/SKILL.md"}),
                ("skills/get", {}),
                ("skills/get", {"uri": "skill://dev-agent-toolkit/SKILL.md"}),
                ("skills/list", {"cursor": ""}),
                ("resources/read", {"uri": ROOT + "/hooks/git-commit.md"}),
                (
                    "resources/directory/read",
                    {"uri": ROOT + "/../git-repository-workflows/hooks"},
                ),
                ("skills/get", {"uri": ENTRY, "cursor": ""}),
                ("skills/list", {"cursor": "unknown"}),
                ("resources/read", {"uri": ROOT + "/unknown.md"}),
                ("resources/read", {"uri": ROOT + "/hooks/../SKILL.md"}),
                ("resources/read", {"uri": ROOT + "/%2e%2e/SKILL.md"}),
                ("resources/read", {"uri": (SOURCE / "SKILL.md").as_uri()}),
                ("resources/directory/read", {"uri": ENTRY}),
                ("resources/directory/read", {"uri": ROOT + "/"}),
                ("resources/directory/read", {"uri": 1}),
            ):
                with self.subTest(method=method, params=params):
                    with self.assertRaises(MCPError) as error:
                        await request(client, method, **params)
                    self.assertEqual(error.exception.code, -32602)

    async def test_legacy_tools_only(self):
        async with Client(SOURCE_SERVER, mode="legacy") as client:
            self.assertEqual(client.server_info.name, "dev-toolkits-mcp-server-cli")
            self.assertEqual(len((await client.list_tools()).tools), 45)
            self.assertFalse(
                (await client.call_tool("get_mcp_server_build_info")).is_error
            )
            with self.assertRaises(MCPError) as error:
                await request(client, "skills/list")
            self.assertEqual(error.exception.code, -32601)
