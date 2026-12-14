"""离线验证搜索输入、失败处理和结果校验。"""

from __future__ import annotations

import copy
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from packages.tools.tests.ai_workflow_fixtures import (
    choice_answer,
    configured_env,
    decision_response,
)
from dev_agent_toolkit_tools.authoring import web_search as service
from dev_agent_toolkit_tools.openai import openai_client
from pydantic import ValidationError
from packages.tools.tests.web_search_fixtures import search_response


class WebSearchTests(unittest.IsolatedAsyncioTestCase):
    async def test_failed_classification_never_starts_search(self):
        for response in (
            decision_response(),
            decision_response(choice_answer("search_effort", "max", ("max",))),
            SimpleNamespace(refusal="refused", answers=[]),
        ):
            with (
                patch.object(
                    openai_client, "create_decision", AsyncMock(return_value=response)
                ),
                patch.object(
                    openai_client, "create_web_search_response", AsyncMock()
                ) as search,
            ):
                result = await service.web_search(
                    service.WebSearchRequest(query="公开问题")
                )
            self.assertFalse(result["ok"])
            self.assertEqual(result["stage"], "effort_selection")
            search.assert_not_awaited()

    async def test_missing_configuration_and_rejected_review_send_zero_search_requests(
        self,
    ):
        for name in ("OPENAI_API_KEY", "OPENAI_BASE_URL"):
            for value in (None, "", "   "):
                env = configured_env()
                env.pop(name)
                if value is not None:
                    env[name] = value
                with (
                    patch.dict(os.environ, env, clear=True),
                    patch.object(openai_client, "AsyncOpenAI") as sdk,
                    patch(
                        "dev_agent_toolkit_tools.openai.api_input_review.review_api_input",
                        AsyncMock(return_value={"passed": True}),
                    ),
                ):
                    with self.assertRaises(openai_client.OpenAIWorkflowError):
                        await openai_client.create_web_search_response(
                            instructions="搜索公开资料",
                            input="asyncio",
                            allowed_domains=[],
                            reasoning_effort="low",
                        )
                    sdk.assert_not_called()
        with (
            patch.dict(os.environ, configured_env(), clear=True),
            patch.object(openai_client, "AsyncOpenAI") as sdk,
            patch(
                "dev_agent_toolkit_tools.openai.api_input_review.review_api_input",
                AsyncMock(return_value={"passed": False, "status": "needs_revision"}),
            ),
        ):
            with self.assertRaises(openai_client.OpenAIWorkflowError):
                await openai_client.create_web_search_response(
                    instructions="公开搜索",
                    input="公开问题",
                    allowed_domains=[],
                    reasoning_effort="low",
                )
            sdk.assert_not_called()

    def test_response_failures_cannot_be_reported_as_success(self):
        cases = []
        data = search_response()
        data["status"] = "incomplete"
        cases.append((data, "search_response_incomplete"))
        data = search_response()
        data["output"].pop(0)
        cases.append((data, "search_not_completed"))
        data = search_response()
        data["output"][1]["content"][0]["annotations"] = []
        cases.append((data, "search_evidence_missing"))
        data = search_response()
        data["output"][1]["content"] = [{"type": "refusal", "refusal": "refused"}]
        cases.append((data, "search_refused"))
        for url, end in (("javascript:alert(1)", 4), ("https://example.com", 999)):
            data = search_response()
            data["output"][1]["content"][0]["annotations"][0].update(
                url=url, end_index=end
            )
            cases.append((data, "invalid_search_citation"))
        for data, code in cases:
            result = service._search_result(
                SimpleNamespace(model_dump=lambda **kwargs: data)
            )
            self.assertEqual(result, {"ok": False, "error_code": code})
        data = copy.deepcopy(search_response())
        data["output"][0]["action"]["sources"] = None
        self.assertTrue(
            service._search_result(SimpleNamespace(model_dump=lambda **kwargs: data))[
                "ok"
            ]
        )

    def test_input_constraints(self):
        for changes in (
            {"query": " "},
            {"query": "x" * 8001},
            {"allowed_domains": None},
            {"response_language": " "},
            {"model": "other"},
            {"reasoning_effort": "high"},
            *(
                {"allowed_domains": [domain]}
                for domain in (
                    "https://example.com",
                    "example.com/path",
                    "example.com:443",
                    "*.example.com",
                    "127.0.0.1",
                )
            ),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                service.WebSearchRequest(**({"query": "公开问题"} | changes))


if __name__ == "__main__":
    unittest.main()
