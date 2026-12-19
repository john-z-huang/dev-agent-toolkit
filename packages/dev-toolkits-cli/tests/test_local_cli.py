"""Exercise CLI and MCP against the same public handlers, without live API calls."""

import io
import json
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from jsonschema import Draft202012Validator
from mcp import Client
from mcp_server_register import create_server
from mcp_server_register.registration import tool_catalog
from mcp_server_tools.authoring import draft_sessions
from mcp_server_tools.openai import api_input_review, openai_client

import dev_toolkits_cli as cli
from dev_toolkits_cli.dispatch import LocalTool
from packages.tests.ai_workflow_fixtures import ContentGenerationTestCase


def _without_labels(value):
    # MCP 仅对部分工具删除冗余标题，保留名为 title 的业务字段。
    if isinstance(value, dict):
        return {
            key: _without_labels(item)
            for key, item in value.items()
            if key != "title" or not isinstance(item, str)
        }
    if isinstance(value, list):
        return [_without_labels(item) for item in value]
    return value


class CatalogTests(unittest.IsolatedAsyncioTestCase):
    async def test_every_tool_matches_discovery(self):
        catalog = tool_catalog()
        async with Client(create_server()) as client:
            tools = (await client.list_tools()).tools
        self.assertEqual(list(catalog), [tool.name for tool in tools])
        for tool in tools:
            with self.subTest(name=tool.name):
                schema = LocalTool.bind(catalog[tool.name]).schema()
                self.assertEqual(schema["name"], tool.name)
                self.assertEqual(schema["description"], tool.description)
                # CLI 拒绝所有未知选项，MCP 保留已发布的额外字段策略。
                self.assertEqual(
                    _without_labels(schema["inputSchema"]),
                    _without_labels(
                        {**tool.input_schema, "additionalProperties": False}
                    ),
                )
                self.assertEqual(
                    _without_labels(schema["outputSchema"]),
                    _without_labels(tool.output_schema),
                )

    async def test_success_and_business_failure_are_plain_objects(self):
        catalog = tool_catalog()
        async with Client(create_server()) as client:
            for name, args in (
                ("get_mcp_environment", {}),
                (
                    "get_codex_session_summary_guidance",
                    {"custom_template": "事实\n结果"},
                ),
                ("get_issue_pr_draft", {"draft_session_id": "absent"}),
                ("call_updated_local_mcp", {"tool_name": "call_updated_local_mcp"}),
                ("check_commit_message", {"message": "bad"}),
            ):
                with self.subTest(name=name):
                    local = LocalTool.bind(catalog[name])
                    result = json.loads(await local.call(args))
                    mcp = await client.call_tool(name, args)
                    self.assertFalse(mcp.is_error)
                    self.assertEqual(mcp.content, [])
                    self.assertEqual(result, mcp.structured_content)
                    Draft202012Validator(local.schema()["outputSchema"]).validate(
                        result
                    )


class LocalCLITests(unittest.TestCase):
    def invoke(self, *args, data=b"", code=0):
        output, error = io.BytesIO(), io.StringIO()
        with (
            patch.object(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(data))),
            patch.object(sys, "stdout", SimpleNamespace(buffer=output)),
            patch.object(sys, "stderr", error),
        ):
            status = cli.main(list(args))
        self.assertEqual(status, code, error.getvalue())
        if code:
            self.assertEqual(output.getvalue(), b"")
            return json.loads(error.getvalue())["error"]
        self.assertEqual(error.getvalue(), "")
        return json.loads(output.getvalue())

    def test_pipe_preserves_text_without_loading_mcp(self):
        script = """
# 禁止加载 MCP 包，核对普通 CLI 调用确实独立
import sys
sys.modules["mcp"] = None
sys.modules["mcp_server_protocol_impl"] = None
from dev_toolkits_cli import main
raise SystemExit(main())
"""
        template = '结果 = "完成"\r\n$HOME\n\n'
        process = subprocess.run(
            [
                sys.executable,
                "-c",
                script,
                "call",
                "get_codex_session_summary_guidance",
                "--stdin",
                "custom_template",
                "--json",
                '{"custom_questions":["完成了什么？"]}',
            ],
            input=template.encode(),
            capture_output=True,
            timeout=15,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        payload = json.loads(process.stdout)
        self.assertEqual(payload["template"], template)
        self.assertEqual(payload["questions"], ["完成了什么？"])

    def test_json_pipe_and_literal_fields(self):
        name = "get_codex_session_summary_guidance"
        inputs = {"custom_questions": ["a", "b"], "custom_template": "x=y"}
        from_object = self.invoke(
            "call", name, "--json", "-", data=json.dumps(inputs).encode()
        )
        from_array = self.invoke(
            "call",
            name,
            "--arg",
            "custom_template=x=y",
            "--stdin-json",
            "custom_questions",
            data=b'["a","b"]',
        )
        self.assertEqual(from_object, from_array)
        self.assertEqual(from_array["template"], "x=y")
        self.assertEqual(from_array["questions"], ["a", "b"])
        self.assertIn(name, self.invoke("list"))
        self.assertEqual(self.invoke("schema", name)["name"], name)

    def test_nested_pipe_and_async_review(self):
        content = "合成正文\n"
        with patch.object(
            api_input_review,
            "review_api_input",
            side_effect=RuntimeError("private input"),
        ) as review:
            error = self.invoke(
                "call",
                "check_api_input",
                "--arg",
                "request.purpose=核对",
                "--stdin",
                "request.content",
                data=content.encode(),
                code=1,
            )
        review.assert_awaited_once_with("核对", content)
        self.assertEqual(error, "tool_error")

    def test_bad_arguments_never_dispatch_or_echo_values(self):
        with patch.object(api_input_review, "review_api_input") as review:
            for argv, data, expected in (
                (["--json", "-"], b"{", "invalid_json"),
                (["--json", "-"], b"[]", "expected_object"),
                (
                    ["--json", "-"],
                    b'{"request":{"content":"private","content":"two"}}',
                    "duplicate_argument",
                ),
                (["--json", "-", "--stdin", "request"], b"", "multiple_stdin"),
                (["--json", "{}", "--json", "{}"], b"", "duplicate_option"),
                (
                    ["--arg", "request=private", "--stdin", "request.content"],
                    b"x",
                    "conflicting_arguments",
                ),
                (
                    ["--arg", "request.purpose=private", "--arg", "request.purpose=b"],
                    b"",
                    "duplicate_argument",
                ),
                (["--stdin", "request.content"], b"\xff", "invalid_utf8"),
                (
                    [
                        "--json",
                        '{"request":{"purpose":"p","content":"c","extra":"private"}}',
                    ],
                    b"",
                    "invalid_arguments",
                ),
                (["--json", '{"unknown":"private"}'], b"", "invalid_arguments"),
                (["--private"], b"", "invalid_options"),
            ):
                with self.subTest(argv=argv):
                    self.assertEqual(
                        self.invoke(
                            "call", "check_api_input", *argv, data=data, code=2
                        ),
                        expected,
                    )
            self.assertEqual(self.invoke("call", "__import__", code=2), "unknown_tool")
            review.assert_not_awaited()

    def test_session_stops_before_following_call_on_invalid_input(self):
        data = b'{"tool":"get_mcp_environment","extra":1}\n{"tool":"get_mcp_environment"}\n'
        self.assertEqual(
            self.invoke("session", data=data, code=2), "invalid_session_call"
        )


class DraftSessionTests(ContentGenerationTestCase):
    async def test_draft_roundtrip_uses_one_process(self):
        output = io.BytesIO()

        def line(tool, **arguments):
            return json.dumps({"tool": tool, "arguments": arguments}).encode() + b"\n"

        def requests():
            yield line(
                "start_issue_pr_draft",
                request={
                    "request_id": "synthetic-start-01",
                    "draft": {"kind": "issue", "facts": "空报表失败"},
                },
            )
            first = json.loads(output.getvalue())
            self.assertEqual(first["error_code"], "missing_facts")
            sid = first["draft_session_id"]
            yield line(
                "revise_issue_pr_draft",
                request={
                    "draft_session_id": sid,
                    "expected_revision": first["revision"],
                    "request_id": "synthetic-revise-01",
                    "facts": "单元测试通过",
                },
            )
            yield line("get_issue_pr_draft", draft_session_id=sid)
            yield line("close_issue_pr_draft", draft_session_id=sid)
            yield line("get_issue_pr_draft", draft_session_id=sid)

        candidate = self._generated(["F1"]).model_copy(update={"missing_facts": []})
        with (
            patch.object(draft_sessions, "store", draft_sessions.DraftStore()),
            patch.object(
                openai_client,
                "parse_response",
                side_effect=[
                    self._completed(self._generated(["F1"])),
                    self._completed(candidate),
                    self._completed(self._review()),
                ],
            ) as parse,
        ):
            await cli._run(cli._parse(["session"]), requests(), output)
        self.assertEqual(parse.await_count, 3)
        _, revised, read, closed, gone = map(json.loads, output.getvalue().splitlines())
        self.assertTrue(revised["adoptable"])
        self.assertEqual(read["revision"], 1)
        self.assertEqual(read["result"]["candidate"], revised["candidate"])
        self.assertEqual(closed["status"], "closed")
        self.assertEqual(gone["error_code"], "draft_session_unavailable")
