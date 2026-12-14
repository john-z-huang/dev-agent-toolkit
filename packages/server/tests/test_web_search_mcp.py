import json
import os
import unittest
from unittest.mock import AsyncMock, patch

import httpx2
from dev_agent_toolkit_tools.openai import openai_client
from mcp import Client
from packages.server.tests.mcp_assertions import tool_json
from packages.server.tests.mcp_fixture import mcp
from packages.tools.tests.ai_workflow_fixtures import (
    choice_answer,
    configured_env,
    decision_response,
)
from packages.tools.tests.web_search_fixtures import search_response


class WebSearchMCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_sdk_routing_and_search_use_same_query_and_enforced_controls(self):
        for effort in ("low", "medium", "high"):
            with self.subTest(effort=effort):
                requests, clients = [], []

                async def handler(request):
                    payload = json.loads(request.content)
                    requests.append((request.url.path, payload))
                    if request.url.path.endswith("/decisions"):
                        answer = decision_response(
                            choice_answer(
                                "search_effort", effort, ("low", "medium", "high")
                            )
                        )
                        data = json.loads(
                            json.dumps(answer, default=lambda value: vars(value))
                        )
                    else:
                        data = search_response()
                    return httpx2.Response(200, json=data)

                client_type = httpx2.AsyncClient

                class CapturedClient(client_type):
                    def __init__(self, **kwargs):
                        super().__init__(
                            transport=httpx2.MockTransport(handler), **kwargs
                        )
                        clients.append(self)

                review = AsyncMock(return_value={"passed": True})
                with (
                    patch.dict(os.environ, configured_env(), clear=True),
                    patch.object(openai_client.httpx2, "AsyncClient", CapturedClient),
                    patch(
                        "dev_agent_toolkit_tools.openai.api_input_review.review_api_input",
                        review,
                    ),
                ):
                    async with Client(mcp) as client:
                        result = tool_json(
                            await client.call_tool(
                                "web_search",
                                {
                                    "request": {
                                        "query": "查找 asyncio 官方文档",
                                        "allowed_domains": ["DOCS.python.org"],
                                    }
                                },
                            )
                        )
                self.assertTrue(result["ok"], result)
                self.assertEqual(result["model"], openai_client.GPT_SOL_MODEL)
                self.assertEqual(result["reasoning_effort"], effort)
                self.assertEqual(result["citations"][0]["block_index"], 0)
                self.assertEqual(result["search_call_count"], 1)
                self.assertEqual(len(result["sources"]), 1)
                self.assertEqual(review.await_count, 2)
                self.assertEqual(len(requests), 2)
                self.assertTrue(all(client.is_closed for client in clients))
                decision, search = requests[0][1], requests[1][1]
                self.assertEqual(decision["model"], openai_client.GPT_LUNA_MODEL)
                self.assertNotIn("reasoning", decision)
                self.assertEqual(decision["questions"][0]["type"], "choice")
                self.assertEqual(
                    json.loads(decision["input"][0]["content"]),
                    json.loads(search["input"]),
                )
                self.assertEqual(search["model"], openai_client.GPT_SOL_MODEL)
                self.assertEqual(search["reasoning"], {"effort": effort})
                self.assertEqual(search["tool_choice"], "required")
                self.assertEqual(search["include"], ["web_search_call.action.sources"])
                self.assertEqual(
                    search["tools"][0]["filters"],
                    {"allowed_domains": ["docs.python.org"]},
                )
                self.assertTrue(search["tools"][0]["external_web_access"])
                self.assertFalse(search["store"])
                self.assertEqual(json.loads(review.call_args_list[1].args[1]), search)
