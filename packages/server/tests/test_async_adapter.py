import unittest
from types import SimpleNamespace
from unittest.mock import patch

from dev_agent_toolkit_tools.authoring import ai_workflow
from dev_agent_toolkit_tools.openai import openai_client
from mcp.client import Client
from packages.server.tests.mcp_fixture import mcp


class AsyncAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_mcp_adapter_awaits_api_service_and_preserves_result(self):
        """通过 MCP 实际调用工具，取得校验结果，并确认异步 API 边界被等待。"""
        values = ai_workflow.DECISION_CHOICES
        response = SimpleNamespace(
            refusal=None,
            answers=[
                SimpleNamespace(
                    type="choice",
                    name="commit_policy",
                    choice="compliant",
                    confidence=1.0,
                    probabilities=[
                        SimpleNamespace(value=value, probability=1 / len(values))
                        for value in values
                    ],
                )
            ],
        )
        with patch.object(
            openai_client, "create_decision", return_value=response
        ) as decide:
            async with Client(mcp) as client:
                result = await client.call_tool(
                    "check_commit_message", {"message": "fix: 修复空输入"}
                )
        self.assertFalse(result.is_error)
        self.assertEqual(result.content, [])
        self.assertTrue(result.structured_content["passed"])
        decide.assert_awaited_once()
