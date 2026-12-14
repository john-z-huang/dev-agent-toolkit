from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from dev_agent_toolkit_server import create_server
from dev_agent_toolkit_server import skill_files
from dev_agent_toolkit_server.skills import SkillsExtension
from mcp import Client, types
from mcp.shared.exceptions import MCPError


class SkillErrorTests(IsolatedAsyncioTestCase):
    def test_duplicate_roots_are_rejected(self):
        with (
            patch.object(skill_files, "SKILL_NAMES", ("local-mcp-tools",) * 2),
            self.assertRaisesRegex(ValueError, "duplicate"),
        ):
            SkillsExtension()

    def test_resource_uri_collisions_are_rejected(self):
        with (
            patch("dev_agent_toolkit_server.skills.quote", return_value="same"),
            self.assertRaisesRegex(ValueError, "Duplicate resource URI"),
        ):
            SkillsExtension()

    def test_wrong_directory_name_is_rejected(self):
        with patch("dev_agent_toolkit_server.skills._snapshot") as snapshot:
            source = Path(__file__).resolve().parents[3] / "skills"
            snapshot.return_value = {
                "local-mcp-tools": {
                    "SKILL.md": source / "git-repository-workflows/SKILL.md"
                }
            }
            with self.assertRaisesRegex(ValueError, "Invalid Skill metadata"):
                SkillsExtension()

    async def test_internal_error_is_not_an_invalid_uri(self):
        with patch.object(SkillsExtension, "_get", side_effect=RuntimeError("private")):
            async with Client(create_server()) as client:
                with (
                    self.assertLogs("mcp", level="ERROR"),
                    self.assertRaises(MCPError) as error,
                ):
                    await client.session.send_request(
                        types.Request[dict[str, str], str](
                            method="skills/get",
                            params={"uri": "skill://local-mcp-tools/SKILL.md"},
                        ),
                        types.Result,
                    )
                self.assertEqual(error.exception.code, -32603)
                self.assertNotIn("private", error.exception.message)
