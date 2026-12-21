from __future__ import annotations

import asyncio
import json
import shlex
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from mcp_server_tools import local_mcp
from mcp_server_tools.openai.openai_client import (
    GPT_LUNA_MODEL,
    GPT_SOL_MODEL,
)
from mcp import Client, StdioServerParameters
from packages.tests.mcp_assertions import MCPTestCase

WORKSPACE = Path(__file__).resolve().parents[2]


class StdioTests(MCPTestCase):
    async def test_local_mcp_bridge_discovers_and_calls_fresh_stdio(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            prefix = Path(temporary) / "dev-toolkits-cli"
            executable = prefix / "bin" / "dev-toolkits-mcp-server-cli"
            executable.parent.mkdir(parents=True)
            (prefix / "uv-receipt.toml").touch()
            executable.write_text(
                "#!/bin/bash\n"
                f"cd -- {shlex.quote(str(WORKSPACE))} || exit 1\n"
                f"exec {shlex.quote(sys.executable)} -m dev_toolkits_mcp_server_cli\n"
            )
            executable.chmod(0o700)
            with patch.object(local_mcp, "sys", SimpleNamespace(prefix=str(prefix))):
                listing = await local_mcp.call_updated_local_mcp()
                self.assertEqual(listing["status"], "listed")
                self.assertNotIn(
                    local_mcp.BRIDGE_NAME, {tool["name"] for tool in listing["tools"]}
                )
                self.assertEqual(
                    await local_mcp.call_updated_local_mcp(local_mcp.BRIDGE_NAME),
                    {"ok": False, "status": "tool_not_available"},
                )
                self.assertEqual(
                    {"list_repository_worktrees", "get_mcp_server_build_info"},
                    {tool["name"] for tool in listing["tools"]},
                )
                response = await local_mcp.call_updated_local_mcp(
                    "get_mcp_server_build_info", {}
                )
                self.assertEqual(response["status"], "called")
                self.assertEqual(response["result"]["content"], [])
                self.assertEqual(
                    response["result"]["structuredContent"]["server_version"],
                    listing["server_version"],
                )
                response = await local_mcp.call_updated_local_mcp(
                    "create_repository_branch"
                )
                self.assertEqual(
                    response, {"ok": False, "status": "tool_not_available"}
                )

    async def test_environment_and_bridge_in_both_stdio_protocols(
        self,
    ) -> None:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "dev_toolkits_mcp_server_cli"],
            cwd=WORKSPACE,
        )
        for mode in ("auto", "legacy"):
            with self.subTest(mode=mode):
                async with asyncio.timeout(10), Client(params, mode=mode) as client:
                    catalog = {
                        tool.name: tool for tool in (await client.list_tools()).tools
                    }
                    self.assertFalse(any("codex" in name.lower() for name in catalog))
                    result = await client.call_tool(
                        "call_updated_local_mcp",
                        {"arguments": {"unsupported": "仅供校验"}},
                    )
                    self.assertTrue(result.is_error)
                    self.assertTrue(result.content)
                    self.assertIsNone(result.structured_content)
                    self.assertNotIn("仅供校验", str(result.content))
                    discovery = catalog["get_mcp_environment"]
                    self.assertTrue(discovery.annotations.read_only_hint)
                    reply = await client.call_tool("get_mcp_environment")
                    self.assertFalse(reply.is_error)
                    self.assertEqual(reply.content, [])
                    declaration = reply.structured_content
                    self.assertEqual(set(declaration), {"names"})
                    self.assertEqual(
                        set(declaration["names"]),
                        {
                            "OPENAI_API_KEY",
                            "OPENAI_BASE_URL",
                            "OPENAI_TIMEOUT_MAX_RETRIES",
                            "HTTP_PROXY",
                            "HTTPS_PROXY",
                            "ALL_PROXY",
                            "NO_PROXY",
                            "http_proxy",
                            "https_proxy",
                            "all_proxy",
                            "no_proxy",
                        },
                    )

    async def test_issue_pr_metadata_over_stdio_initialize_and_tools_list(self) -> None:
        from mcp_server_register.instructions import (
            CLI_FALLBACK_DESCRIPTION,
            OPENAI_NETWORK_DESCRIPTION,
        )
        from mcp_server_tools.authoring.short_draft import ShortDraft

        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "dev_toolkits_mcp_server_cli"],
            cwd=WORKSPACE,
            env={},
        )
        async with asyncio.timeout(20), Client(params) as client:
            instructions = client.instructions
            self.assertEqual(client.server_info.name, "dev-toolkits-mcp-server-cli")
            self.assertIn(CLI_FALLBACK_DESCRIPTION, instructions)
            self.assertEqual(instructions.count(OPENAI_NETWORK_DESCRIPTION), 1)
            for phrase in (
                "Code Agent",
                "mcp-client-cli",
                "registry list",
                "tools/schema",
                "structuredContent",
                "写入审批以当前宿主的权限和配置为准",
                "无需安装或模拟其他宿主的机制",
                "本服务不读取宿主历史",
                "timeout",
            ):
                self.assertIn(phrase, instructions)
            for phrase in (
                "Issue",
                "PR",
                "最小充分",
                "所有待交付的 git commit patch",
                "已内置默认布局",
                "output_format",
                "默认中文",
                "language_override",
                "needs_revision",
                "两次",
            ):
                self.assertIn(phrase, instructions)
            for phrase in (
                "httpx2.AsyncClient(trust_env=True)",
                "HTTPS_PROXY",
                "ALL_PROXY",
                "NO_PROXY",
                "get_mcp_environment",
                "request_timeout",
            ):
                self.assertIn(phrase, instructions)
            for phrase in (
                "OPENAI_TIMEOUT_SECONDS=180",
                "OPENAI_TIMEOUT_MAX_RETRIES",
                "最多6次",
                "api_timeout",
            ):
                self.assertIn(phrase, instructions)
            tools = {tool.name: tool for tool in (await client.list_tools()).tools}
            self.assertIn("get_mcp_server_build_info", instructions)
            build_info = tools["get_mcp_server_build_info"]
            self.assertEqual(build_info.input_schema.get("properties", {}), {})
            self.assertTrue(build_info.annotations.read_only_hint)
            self.assertFalse(build_info.annotations.open_world_hint)
            running_build = (
                await client.call_tool(build_info.name, {})
            ).structured_content
            self.assertEqual(set(running_build), {"server_version", "git_commit"})
            self.assertEqual(
                running_build["server_version"], client.server_info.version
            )
            self.assertNotIn("describeNamespace", instructions)
            self.assertNotIn("call_updated_local_mcp", instructions)
            bridge = tools["call_updated_local_mcp"]
            self.assert_described_properties(bridge.input_schema, bridge.name)
            self.assertEqual(
                set(bridge.input_schema["properties"]), {"tool_name", "arguments"}
            )
            self.assertTrue(bridge.annotations.read_only_hint)
            self.assertFalse(bridge.annotations.open_world_hint)
            self.assertNotIn("dev-agent-toolkit/local-stdio", bridge.meta or {})
            self.assertIn("title_file", instructions)
            self.assertIn("body_file", instructions)
            for name in ("create_github_issue", "create_github_pull_request"):
                tool = tools[name]
                schema = tool.input_schema
                self.assertNotIn("title", schema["properties"])
                self.assertNotIn("body", schema["properties"])
                for field in ("title_file", "body_file"):
                    self.assertIn(field, schema["required"])
                    self.assertEqual(schema["properties"][field]["type"], "string")
                    self.assertIn(
                        "绝对路径", schema["properties"][field]["description"]
                    )
                self.assertIn("--title", tool.description)
                self.assertIn("--body-file", tool.description)
                self.assertFalse(tool.annotations.read_only_hint)
                self.assertTrue(tool.annotations.open_world_hint)
            self.assertNotIn("gitlab", instructions.lower())
            self.assertNotIn("glab", instructions.lower())
            for name in (
                "audit_gitlab_repository_state",
                "list_gitlab_issue_labels",
                "create_gitlab_issue",
                "push_gitlab_issue_branch_to_origin",
                "create_gitlab_merge_request",
                "merge_gitlab_merge_request",
                "audit_issue_mr_policy",
                "push_gitlab_fork_main_fast_forward",
                "cleanup_merged_mr_local_branch",
            ):
                self.assertNotIn(name, tools)
        self.assertIn(f"Decisions 固定使用 {GPT_LUNA_MODEL}", instructions)
        self.assertIn(f"Responses 固定使用 {GPT_SOL_MODEL}", instructions)
        for name, models in {
            "check_branch_names": (GPT_LUNA_MODEL,),
            "check_commit_message": (GPT_LUNA_MODEL,),
            "audit_issue_pr_policy": (GPT_LUNA_MODEL,),
            "generate_skill_content": (GPT_SOL_MODEL,),
            "check_api_input": (GPT_LUNA_MODEL,),
            "start_issue_pr_draft": (GPT_SOL_MODEL,),
            "revise_issue_pr_draft": (GPT_SOL_MODEL,),
            "generate_git_commit_message": (GPT_SOL_MODEL,),
            "web_search": (GPT_LUNA_MODEL, GPT_SOL_MODEL),
        }.items():
            for phrase in (
                *models,
                "OPENAI_API_KEY",
                "OPENAI_BASE_URL",
                "OpenAI 请求配置",
                "api_timeout",
            ):
                self.assertIn(phrase, tools[name].description, name)
            self.assertNotIn(OPENAI_NETWORK_DESCRIPTION, tools[name].description, name)
            self.assertNotIn("proxy", tools[name].input_schema.get("properties", {}))
        for name, detail in (
            ("revise_issue_pr_draft", "draft_revision_conflict"),
            (
                "generate_git_commit_message",
                "staged_sha256",
            ),
            ("web_search", "search_evidence_missing"),
        ):
            self.assertIn(detail, tools[name].description, name)
            self.assertNotIn(detail, instructions)
        for name, tool_metadata in tools.items():
            description = tool_metadata.description
            self.assertNotRegex(description, r"\b(?:Codex|Pi)\b", name)
            if not tool_metadata.annotations.read_only_hint:
                self.assertIn("适用的宿主写入审批", description, name)
        generation = tools["generate_skill_content"]
        self.assertIn("不得伪造链接", generation.description)
        self.assertIn(
            "不接受本地路径或单独的会话 ID",
            json.dumps(generation.input_schema, ensure_ascii=False),
        )
        for name in (
            "start_issue_pr_draft",
            "revise_issue_pr_draft",
            "get_issue_pr_draft",
            "close_issue_pr_draft",
        ):
            self.assertIn("process_memory", tools[name].description)
            self.assertIn("1800", tools[name].description)
            self.assert_described_properties(tools[name].input_schema, name)
        for name in ("start_issue_pr_draft", "revise_issue_pr_draft"):
            self.assertIn("无需传通用模板", tools[name].description)
        commit_tool = tools["generate_git_commit_message"]
        self.assertIn("本次选定提交", commit_tool.description)
        self.assertIn("check_commit_message", commit_tool.description)
        self.assertIn("OPENAI_BASE_URL", commit_tool.description)
        self.assertIn("cached diff", commit_tool.description)
        self.assertIn("单行中文标题与按需正文", commit_tool.description)
        self.assertIn("无需传通用模板", commit_tool.description)
        self.assertEqual(
            set(commit_tool.input_schema["properties"]), {"repo_path", "compact"}
        )
        self.assertIs(
            commit_tool.input_schema["properties"]["compact"]["default"], False
        )
        self.assertEqual(commit_tool.input_schema["required"], ["repo_path"])
        example, _ = json.JSONDecoder().raw_decode(
            commit_tool.description.split("示例：", 1)[1]
        )
        self.assertEqual(set(example), set(commit_tool.input_schema["required"]))
        self.assertTrue(Path(example["repo_path"]).is_absolute())
        self.assertFalse(commit_tool.input_schema["additionalProperties"])
        self.assertTrue(commit_tool.annotations.read_only_hint)
        self.assertTrue(commit_tool.annotations.open_world_hint)
        self.assert_described_properties(commit_tool.input_schema, commit_tool.name)
        tool = tools["generate_skill_content"]
        for phrase in (
            "前后行为",
            "复现",
            "实际验证",
            "user_provided",
            "默认中文",
            "adoptable",
            "quality_review",
            "不会读写",
            "OPENAI_BASE_URL",
            "所有待交付的 git commit patch",
            "merge-base",
            "纯需求/缺陷 Issue 尚无对应提交",
            "无需传通用模板",
            "编号已核实的同仓库 Issue 默认生成真实关闭引用",
        ):
            self.assertIn(phrase, tool.description)
        schema_text = json.dumps(tool.input_schema, ensure_ascii=False)
        for phrase in (
            "language_override",
            "instruction_ref",
            "language",
            "user_provided",
            "实际/期望/影响",
            "已完成diff",
            "所有待交付commit patch",
            "完整提交列表",
            "最后一次提交",
            "默认中文",
            "已内置布局",
            "优先于默认布局",
        ):
            self.assertIn(phrase, schema_text)
        for marker, kind in (("Issue示例：", "issue"), ("PR示例：", "pr")):
            example, _ = json.JSONDecoder().raw_decode(
                tool.description.split(marker, 1)[1]
            )
            self.assertEqual(ShortDraft.model_validate(example["request"]).kind, kind)
        self.assertTrue(tool.annotations.read_only_hint)
        self.assertTrue(tool.annotations.open_world_hint)
        self.assertFalse(tool.annotations.idempotent_hint)

    async def test_real_stdio_initialize_and_search_discovery(self):
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "dev_toolkits_mcp_server_cli"],
            cwd=WORKSPACE,
            env={},
        )
        async with asyncio.timeout(20), Client(params) as client:
            self.assertIn("公开网络搜索", client.instructions)
            tools = {item.name: item for item in (await client.list_tools()).tools}
            tool = tools["web_search"]
            for phrase in (
                GPT_LUNA_MODEL,
                GPT_SOL_MODEL,
                "Decisions",
                "OPENAI_BASE_URL",
                "search_evidence_missing",
                "Client CLI",
            ):
                self.assertIn(phrase, tool.description)
            self.assertTrue(tool.annotations.read_only_hint)
            self.assertTrue(tool.annotations.open_world_hint)
            self.assertFalse(tool.annotations.idempotent_hint)
            schema = tool.input_schema
            self.assertEqual(schema["required"], ["request"])
            request = schema["$defs"]["WebSearchRequest"]
            self.assertFalse(request["additionalProperties"])
            self.assertEqual(request["required"], ["query"])
            self.assertTrue(
                all(field["description"] for field in request["properties"].values())
            )
