from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from mcp import Client, types
from mcp.shared.exceptions import MCPError
from mcp_server_protocol_impl import create_mcp_server
from mcp_server_protocol_impl.extensions import SkillsExtension
from mcp_server_protocol_impl.extensions.models import (
    GetSkillResult,
    ListSkillsParams,
    ListSkillsResult,
    ReadDirectoryResult,
    SkillUriParams,
)

ENTRY = b"---\nname: example\ndescription: A sample Skill\n---\n"


class SkillExtensionTests(IsolatedAsyncioTestCase):
    async def test_extension_returns_typed_complete_manifests_and_direct_children(self):
        extension = SkillsExtension(
            {"example": {"SKILL.md": ENTRY, "docs/ref.md": b"guide"}}
        )
        async with Client(create_mcp_server("test", extensions=[extension])) as client:

            async def request(method, params, model):
                response = await client.session.send_request(
                    types.Request[type(params), str](method=method, params=params),
                    model,
                )
                wire = response.model_dump(
                    mode="json", by_alias=True, exclude_none=True, exclude_unset=True
                )
                self.assertEqual(wire["resultType"], "complete")
                self.assertEqual(wire["ttlMs"], 300000)
                self.assertEqual(wire["cacheScope"], "public")
                return response

            listing = await request("skills/list", ListSkillsParams(), ListSkillsResult)
            item = await request(
                "skills/get",
                SkillUriParams(uri="skill://example/SKILL.md"),
                GetSkillResult,
            )
            self.assertEqual(listing.skills, [item.skill])
            self.assertEqual(item.skill.frontmatter.name, "example")
            self.assertEqual(
                [file.size for file in item.skill.resources], [len(ENTRY), 5]
            )
            children = await request(
                "resources/directory/read",
                SkillUriParams(uri="skill://example"),
                ReadDirectoryResult,
            )
            self.assertEqual(
                {r.name: r.mime_type for r in children.resources},
                {"SKILL.md": "text/markdown", "docs": "inode/directory"},
            )

    def test_invalid_resource_paths_are_rejected(self):
        for path in ("../other.md", "/root.md", "docs//example.md"):
            with (
                self.subTest(path=path),
                self.assertRaisesRegex(ValueError, "Invalid Skill resource path"),
            ):
                SkillsExtension({"example": {"SKILL.md": ENTRY, path: b""}})

    def test_directory_and_resource_conflict(self):
        for files in ({"docs": b"", "docs/a.md": b""}, {"docs/a.md": b"", "docs": b""}):
            with (
                self.subTest(files=files),
                self.assertRaisesRegex(
                    ValueError, "Directory conflicts|Duplicate resource URI"
                ),
            ):
                SkillsExtension({"example": {"SKILL.md": ENTRY, **files}})

    def test_wrong_directory_name_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Invalid Skill metadata"):
            SkillsExtension({"other": {"SKILL.md": ENTRY}})

    async def test_internal_error_is_not_an_invalid_uri(self):
        with patch.object(SkillsExtension, "_get", side_effect=RuntimeError("private")):
            extension = SkillsExtension({"example": {"SKILL.md": ENTRY}})
            async with Client(
                create_mcp_server("sample", extensions=[extension])
            ) as client:
                with (
                    self.assertLogs("mcp", level="ERROR"),
                    self.assertRaises(MCPError) as error,
                ):
                    await client.session.send_request(
                        types.Request[SkillUriParams, str](
                            method="skills/get",
                            params=SkillUriParams(uri="skill://example/SKILL.md"),
                        ),
                        GetSkillResult,
                    )
                self.assertEqual(error.exception.code, -32603)
                self.assertNotIn("private", error.exception.message)
