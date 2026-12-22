import json
import logging
import unittest
from io import StringIO
from unittest.mock import patch

from jsonschema import Draft202012Validator
from mcp_server_tools.limits import MAX_UPLOAD_BYTES
from mcp_server_tools.openai import api_input_policy, api_input_review, openai_client
from mcp import Client
from .mcp_fixture import mcp


class ApiInputReviewMcpTests(unittest.IsolatedAsyncioTestCase):
    async def test_complete_review_json_counts_utf8_and_rejects_one_extra_byte(self):
        purpose = "审核示例"
        content = "资料\n" * 10000
        payload = openai_client._policy_review_payload(
            api_input_review._audit_input(purpose, content),
            api_input_review._questions(),
        )
        overhead = len(openai_client._payload_text(payload).encode())
        # 用单字节且无需转义的字符补足完整请求，保留真实的嵌套 JSON 开销。
        content += " " * (MAX_UPLOAD_BYTES - overhead)
        self.assertTrue(api_input_review.review_request_fits(purpose, content))
        self.assertFalse(api_input_review.review_request_fits(purpose, content + "x"))
        async with Client(mcp) as client:
            tool = next(
                t
                for t in (await client.list_tools()).tools
                if t.name == "check_api_input"
            )
            self.assertIn(str(MAX_UPLOAD_BYTES), tool.description)
            with patch.object(openai_client, "_make_client") as make:
                result = await client.call_tool(
                    tool.name,
                    {"request": {"purpose": purpose, "content": content + "x"}},
                )
            make.assert_not_called()
            self.assertFalse(result.is_error, result.content)
            self.assertEqual(result.content, [])
            Draft202012Validator(tool.output_schema).validate(result.structured_content)
            self.assertEqual(
                result.structured_content["error_code"], "request_too_large"
            )
            self.assertFalse(result.structured_content["external_review_performed"])

    async def test_initialization_and_discovery_publish_default_network_permission(
        self,
    ):
        async with Client(mcp, raise_exceptions=True) as client:
            instructions = client.instructions
            listed = await client.list_tools()
        tool = next(item for item in listed.tools if item.name == "check_api_input")
        self.assertIn("默认允许", instructions)
        self.assertIn("无需前置审核", instructions)
        self.assertIn("无需重复确认", instructions)
        self.assertIn("默认允许", tool.description)
        self.assertIn("无需前置审核", tool.description)
        self.assertIn("不授权 Git 操作、文件写入或外部发布", tool.description)
        self.assertNotIn("审核通过不授权外发", tool.description)
        schema_text = json.dumps(tool.input_schema, ensure_ascii=False)
        self.assertIn("默认允许", schema_text)
        self.assertIn("无需重复确认", schema_text)
        self.assertTrue(tool.annotations.read_only_hint)
        self.assertTrue(tool.annotations.open_world_hint)

    async def test_registered_schema_and_invalid_arguments_do_not_echo_or_log_values(
        self,
    ):
        with self.assertLogs("mcp.server.mcpserver.server", level="INFO") as logs:
            async with Client(mcp, raise_exceptions=True) as client:
                listed = await client.list_tools()
                tool = next(
                    item for item in listed.tools if item.name == "check_api_input"
                )
                result = await client.call_tool(
                    "check_api_input",
                    {
                        "request": {
                            "purpose": "review synthetic sample",
                            "content": 42,
                            "extra": "synthetic-private-value-123",
                        },
                    },
                )
        self.assertTrue(result.is_error)
        response_text = "\n".join(
            item.text for item in result.content if hasattr(item, "text")
        )
        self.assertNotIn("synthetic-private-value-123", response_text)
        self.assertNotIn("synthetic-private-value-123", "\n".join(logs.output))
        schema = tool.input_schema
        self.assertEqual(set(schema["properties"]), {"request"})
        request_schema = schema["properties"]["request"]
        if "$ref" in request_schema:
            ref = request_schema["$ref"].split("/")[-1]
            request_schema = schema["$defs"][ref]
        self.assertEqual(set(request_schema["properties"]), {"purpose", "content"})
        self.assertEqual(set(request_schema["required"]), {"purpose", "content"})
        self.assertFalse(request_schema["additionalProperties"])
        self.assertEqual(
            request_schema["properties"]["purpose"]["maxLength"],
            api_input_policy.MAX_FIELD_BYTES,
        )
        self.assertEqual(
            request_schema["properties"]["content"]["maxLength"],
            api_input_policy.MAX_FIELD_BYTES,
        )

    @patch(
        "mcp_server_tools.openai.api_input_review.review_api_input",
        return_value={
            "passed": True,
            "status": "passed",
            "stage": "complete",
            "input_hash": "a" * 64,
            "external_review_performed": True,
            "findings": [],
            "policy_version": api_input_policy.POLICY_VERSION,
        },
    )
    async def test_extra_tool_argument_value_is_sanitized_at_real_mcp_boundary(
        self, review
    ):
        logger = logging.getLogger("mcp.server.mcpserver.server")
        stream = StringIO()
        handler = logging.StreamHandler(stream)
        previous_level = logger.level
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
        try:
            async with Client(mcp, raise_exceptions=True) as client:
                result = await client.call_tool(
                    "check_api_input",
                    {
                        "request": {
                            "purpose": "review",
                            "content": "ordinary synthetic content",
                        },
                        "extra": "synthetic-extra-secret-456",
                    },
                )
        finally:
            logger.removeHandler(handler)
            logger.setLevel(previous_level)
            handler.close()
        self.assertFalse(result.is_error, result.content)
        self.assertTrue(result.structured_content["passed"])
        self.assertEqual(result.content, [])
        review.assert_awaited_once_with("review", "ordinary synthetic content")
        self.assertNotIn("synthetic-extra-secret-456", result.model_dump_json())
        self.assertNotIn("synthetic-extra-secret-456", stream.getvalue())
