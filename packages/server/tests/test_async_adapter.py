import unittest
from types import SimpleNamespace
from unittest.mock import patch

from dev_agent_toolkit_tools.authoring import ai_workflow
from dev_agent_toolkit_tools.openai import openai_client
from jsonschema import Draft202012Validator
from mcp.client import Client
from packages.server.tests.mcp_fixture import mcp


class AsyncAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_generate_skill_content_returns_only_structured_data(self):
        request = {
            "kind": "plan",
            "user_request": "生成计划",
            "evidence": [
                {"reference_id": "F1", "origin": "user_provided", "content": "检查输出"}
            ],
        }
        candidate = ai_workflow.GeneratedContent(
            title="计划",
            content="检查输出",
            used_evidence_refs=["F1"],
            missing_facts=[],
            review_notes=[],
        )
        response = SimpleNamespace(
            status="completed", output_parsed=candidate, output=[]
        )
        with patch.object(
            openai_client, "parse_response", return_value=response
        ) as generate:
            async with Client(mcp) as client:
                tools = (await client.list_tools()).tools
                schema = next(
                    t.output_schema for t in tools if t.name == "generate_skill_content"
                )
                result = await client.call_tool(
                    "generate_skill_content", {"request": request}
                )
        generate.assert_awaited_once()
        self.assertFalse(result.is_error, result.content)
        validator = Draft202012Validator(schema)
        validator.validate(result.structured_content)
        self.assertEqual(result.structured_content["candidate"], candidate.model_dump())
        self.assertFalse(
            validator.is_valid(
                {
                    **result.structured_content,
                    "candidate": {"content": "检查输出", "references": ["F1"]},
                }
            )
        )
        self.assertFalse(validator.is_valid({"ok": False}))
        self.assertEqual(result.content, [])
        with patch.object(
            openai_client,
            "parse_response",
            side_effect=openai_client.OpenAIWorkflowError("missing_api_key"),
        ):
            async with Client(mcp) as client:
                failed = await client.call_tool(
                    "generate_skill_content", {"request": request}
                )
        self.assertFalse(failed.is_error)
        self.assertEqual(failed.content, [])
        validator.validate(failed.structured_content)
        self.assertEqual(failed.structured_content["error_code"], "missing_api_key")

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
