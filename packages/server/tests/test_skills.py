from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from dev_agent_toolkit_server import create_server
from dev_agent_toolkit_server.skills import SkillsExtension
from mcp import Client, types
from mcp.shared.exceptions import MCPError


class SkillErrorTests(IsolatedAsyncioTestCase):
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
                            params={"uri": "skill://dev-agent-toolkit/SKILL.md"},
                        ),
                        types.Result,
                    )
                self.assertEqual(error.exception.code, -32603)
                self.assertNotIn("private", error.exception.message)
