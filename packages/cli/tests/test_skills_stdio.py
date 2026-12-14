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

SOURCE = Path(__file__).resolve().parents[3] / "skills/dev-agent-toolkit"
ROOT = "skill://dev-agent-toolkit"
ENTRY = f"{ROOT}/SKILL.md"
SOURCE_SERVER = StdioServerParameters(
    command=sys.executable, args=["-m", "dev_agent_toolkit_cli"]
)


async def request(client, method, **params):
    return await client.session.send_request(
        types.Request[dict[str, Any], str](method=method, params=params),
        TypeAdapter(dict[str, Any]),
    )


async def check_snapshot(test, server, source=SOURCE, files=None):
    if files is None:
        files = {p for p in source.rglob("*") if p.is_file()}
    async with asyncio.timeout(30), Client(server, cache=None) as client:
        test.assertEqual(client.protocol_version, "2026-07-28")
        capabilities = client.server_capabilities
        test.assertIsNotNone(capabilities.resources)
        test.assertIs(
            capabilities.extensions["io.modelcontextprotocol/skills"]["directoryRead"],
            True,
        )
        test.assertEqual(len((await client.list_tools()).tools), 50)

        async def complete(method, **params):
            result = await request(client, method, **params)
            test.assertEqual(result["resultType"], "complete")
            test.assertEqual(result["ttlMs"], 300000)
            test.assertEqual(result["cacheScope"], "public")
            test.assertNotIn("nextCursor", result)
            return result

        skill = (await complete("skills/get", uri=ENTRY))["skill"]
        test.assertEqual((await complete("skills/list"))["skills"], [skill])
        test.assertEqual(skill["uri"], ENTRY)
        yaml_text = (source / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1]
        test.assertEqual(skill["frontmatter"], yaml.safe_load(yaml_text))
        (entry,) = (await client.list_resources()).resources
        test.assertEqual(entry.uri, ENTRY)
        test.assertEqual(entry.name, skill["frontmatter"]["name"])
        test.assertEqual(entry.description, skill["frontmatter"]["description"])
        test.assertEqual(entry.mime_type, "text/markdown")

        manifest = []
        for path in sorted(files):
            uri = f"{ROOT}/{quote(path.relative_to(source).as_posix())}"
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

        pending = [(ROOT, source)]
        while pending:
            uri, directory = pending.pop()
            children = (await complete("resources/directory/read", uri=uri))[
                "resources"
            ]
            test.assertCountEqual(
                [item["name"] for item in children],
                [p.name for p in directory.iterdir() if p.is_dir() or p in files],
            )
            for item in children:
                path = directory / item["name"]
                test.assertEqual(item["uri"], f"{uri}/{quote(path.name)}")
                test.assertEqual(item["mimeType"] == "inode/directory", path.is_dir())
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
            self.assertEqual(len((await client.list_tools()).tools), 50)
            self.assertFalse(
                (await client.call_tool("get_mcp_server_build_info")).is_error
            )
            with self.assertRaises(MCPError) as error:
                await request(client, "skills/list")
            self.assertEqual(error.exception.code, -32601)
