from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from mcp.types import TextContent
from mcp_server_protocol_impl import (
    CallToolResult,
    InputRequiredResult,
    MCPServer,
    create_mcp_server,
)


class ResultTests(IsolatedAsyncioTestCase):
    async def test_preserves_errors_and_nonredundant_content(self) -> None:
        server = create_mcp_server("sample")
        payload = {"ok": True}
        duplicate = TextContent(text='{"ok": true}')
        summary = TextContent(text="操作完成")
        for reply in (
            InputRequiredResult(request_state="next"),
            CallToolResult(
                content=[duplicate], structured_content=payload, is_error=True
            ),
            CallToolResult(content=[summary], structured_content=payload),
            CallToolResult(
                content=[TextContent(text='{"ok": false}')], structured_content=payload
            ),
            CallToolResult(
                content=[TextContent(text='{"ok": 1}')], structured_content=payload
            ),
            CallToolResult(content=[duplicate, summary], structured_content=payload),
            CallToolResult(
                content=[TextContent(text=duplicate.text, meta={"source": "test"})],
                structured_content=payload,
            ),
        ):
            with (
                self.subTest(reply=reply),
                patch.object(MCPServer, "call_tool", return_value=reply),
            ):
                expected = reply.model_dump()
                result = await server.call_tool("sample", {})
                self.assertEqual(result.model_dump(), expected)
