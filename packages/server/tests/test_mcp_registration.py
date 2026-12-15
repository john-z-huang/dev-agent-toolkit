from __future__ import annotations

import asyncio
import inspect
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import get_type_hints
from unittest.mock import patch

from dev_agent_toolkit_server.descriptions import (
    PARAMETER_DESCRIPTIONS,
    TOOL_DESCRIPTIONS,
)
from dev_agent_toolkit_tools.memory import codex_session_facts as service
from dev_agent_toolkit_tools.memory.codex_session_facts import (
    CodexSessionSource,
)
from dev_agent_toolkit_tools.repository import validation, workflows
from dev_agent_toolkit_tools.worktree import worktrees
from mcp.server import MCPServer
from mcp.types import CallToolResult, TextContent
from pydantic import create_model

from packages.server.tests.mcp_assertions import MCPTestCase, tool_json
from packages.server.tests.mcp_fixture import mcp as complete_server
from packages.tools.tests.worktree_fixtures import isolated_git_environment


class MCPRegistrationTests(MCPTestCase):
    A = "00000000-0000-4000-8000-000000000005"

    async def test_all_tools_registered_with_described_schemas(self) -> None:
        self.assertIn("本地开发工作流 MCP 服务", complete_server.description)
        tools = await complete_server.list_tools()
        self.assertEqual(len(tools), 50)
        by_name = {tool.name: tool for tool in tools}
        self.assertEqual(len(by_name), len(tools))
        self.assertEqual(by_name.keys(), TOOL_DESCRIPTIONS.keys())
        self.assertEqual(by_name.keys(), PARAMETER_DESCRIPTIONS.keys())
        self.assertIn("get_mcp_environment", by_name)
        self.assertNotIn("decide_skill_workflow", by_name)
        for tool in tools:
            self.assertTrue(tool.description, tool.name)
            self.assertIsNotNone(tool.output_schema, tool.name)
            self.assertEqual(tool.output_schema["type"], "object", tool.name)

            self.assert_described_properties(tool.input_schema, tool.name)
        deterministic_names = {
            "get_codex_session_summary_guidance",
            "order_codex_session_sources",
            "prepare_codex_session_memory",
            "serena_memory_tail_read",
            "serena_memory_write_check",
        }
        ai_names = {
            "decide_codex_session_action",
            "generate_skill_content",
            "check_api_input",
        }
        names = deterministic_names | ai_names
        self.assertTrue(names.issubset(by_name))
        for name in deterministic_names:
            tool = by_name[name]
            self.assertTrue(tool.annotations.read_only_hint)
            self.assertFalse(tool.annotations.destructive_hint)
            self.assertTrue(tool.annotations.idempotent_hint)
            self.assertFalse(tool.annotations.open_world_hint)
            self.assertEqual(tool.input_schema["type"], "object")
        self.assertIn(
            "custom_questions",
            by_name["get_codex_session_summary_guidance"].input_schema["properties"],
        )
        self.assertIn(
            "sources", by_name["order_codex_session_sources"].input_schema["properties"]
        )
        self.assertIn(
            "source", by_name["prepare_codex_session_memory"].input_schema["properties"]
        )
        for name in ai_names:
            tool = by_name[name]
            self.assertTrue(tool.annotations.read_only_hint)
            self.assertFalse(tool.annotations.destructive_hint)
            self.assertFalse(tool.annotations.idempotent_hint)
            self.assertTrue(tool.annotations.open_world_hint)

    async def test_network_git_annotations_and_discovery_examples_are_explicit(
        self,
    ) -> None:
        tools = {tool.name: tool for tool in await complete_server.list_tools()}
        for name in ("pull_origin_branch_fast_forward", "fetch_upstream_branch"):
            self.assertTrue(tools[name].annotations.open_world_hint)

        self.assertTrue(tools["audit_worktree_base_sync"].annotations.read_only_hint)
        self.assertTrue(tools["audit_worktree_base_sync"].annotations.open_world_hint)
        for name in (
            "fetch_repository_branch",
            "merge_repository_branch",
            "rebase_repository_branch",
        ):
            self.assertFalse(tools[name].annotations.read_only_hint)
            self.assertTrue(tools[name].annotations.open_world_hint)

        audit_schema = tools["audit_worktree_base_sync"].input_schema
        self.assertEqual(
            set(audit_schema["properties"]), {"repo_path", "base_ref", "remote"}
        )
        self.assertIn("null", str(audit_schema["properties"]["remote"]))
        fetch_schema = tools["fetch_repository_branch"].input_schema
        self.assertEqual(
            set(fetch_schema["properties"]), {"repo_path", "remote", "branch_name"}
        )
        merge_schema = tools["merge_repository_branch"].input_schema
        self.assertTrue(
            {"expected_head_oid", "expected_base_oid"}.issubset(
                merge_schema["required"]
            )
        )
        rebase_schema = tools["rebase_repository_branch"].input_schema
        self.assertTrue(
            {
                "expected_head_oid",
                "expected_base_oid",
                "old_base_oid",
                "remote",
            }.issubset(rebase_schema["properties"])
        )
        for name, phrases in {
            "audit_worktree_base_sync": (
                "publication_status=unknown",
                "不会 fetch",
                "ahead_by/behind_by",
            ),
            "fetch_repository_branch": (
                "FETCH_HEAD",
                "compare-and-swap",
                "不调用 OpenAI",
            ),
            "merge_repository_branch": (
                "expected_head_oid",
                "--no-overwrite-ignore",
                "普通 merge commit",
            ),
            "rebase_repository_branch": ("live 查询", "禁止 rebase", "old_base_oid"),
        }.items():
            for phrase in phrases:
                self.assertIn(phrase, tools[name].description, (name, phrase))

        branch_tool = tools["create_repository_branch"]
        self.assertFalse(branch_tool.annotations.read_only_hint)
        self.assertFalse(branch_tool.annotations.destructive_hint)
        self.assertFalse(branch_tool.annotations.idempotent_hint)
        self.assertFalse(branch_tool.annotations.open_world_hint)
        self.assertIn("expected_head_oid", branch_tool.input_schema["properties"])
        self.assertIn(
            "null", str(branch_tool.input_schema["properties"]["expected_head_oid"])
        )
        self.assertTrue(
            branch_tool.input_schema["properties"]["expected_head_oid"].get(
                "description"
            )
        )
        self.assertIn("OID是唯一并发条件", branch_tool.description)

        descriptions = {
            "copy_untracked_files_to_worktree": ("结构示例：",),
            "create_github_issue": ("示例：",),
            "cleanup_merged_pr_local_branch": ("示例：",),
            "prepare_codex_session_memory": ("示例：",),
        }
        for name, markers in descriptions.items():
            description = tools[name].description
            marker = next(marker for marker in markers if marker in description)
            example_text = description.split(marker, 1)[1]
            example, _ = json.JSONDecoder().raw_decode(example_text.lstrip())
            self.assertIsInstance(example, dict)

        copy_example, _ = json.JSONDecoder().raw_decode(
            tools["copy_untracked_files_to_worktree"]
            .description.split("结构示例：", 1)[1]
            .lstrip()
        )
        self.assertEqual(len(copy_example["manifest"][0]["sha256"]), 64)
        self.assertEqual(set(copy_example["manifest"][0]), {"path", "sha256", "size"})
        prepare_example, _ = json.JSONDecoder().raw_decode(
            tools["prepare_codex_session_memory"]
            .description.split("示例：", 1)[1]
            .lstrip()
        )
        CodexSessionSource.model_validate(prepare_example["source"])
        self.assertEqual(
            set(prepare_example), {"repo_path", "source", "summary", "evidence_refs"}
        )

        example_services = {
            "copy_untracked_files_to_worktree": worktrees.copy_untracked_files_to_worktree,
            "create_github_issue": workflows.create_github_issue,
            "create_github_pull_request": workflows.create_github_pull_request,
            "cleanup_merged_pr_local_branch": validation.cleanup_merged_pr_local_branch,
            "prepare_codex_session_memory": service.prepare_codex_session_memory,
        }
        for name, target in example_services.items():
            marker = (
                "结构示例：" if name == "copy_untracked_files_to_worktree" else "示例："
            )
            text = tools[name].description.split(marker, 1)[1].lstrip()
            example, _ = json.JSONDecoder().raw_decode(text)
            signature = inspect.signature(target)
            hints = get_type_hints(target)
            fields = {
                param_name: (
                    hints[param_name],
                    ...
                    if parameter.default is inspect.Parameter.empty
                    else parameter.default,
                )
                for param_name, parameter in signature.parameters.items()
            }
            input_model = create_model(f"{target.__name__}Input", **fields)
            input_model.model_validate(example)

    async def test_draft_session_discovery(self):
        tools = {t.name: t for t in await complete_server.list_tools()}
        for name in (
            "start_issue_pr_draft",
            "revise_issue_pr_draft",
            "get_issue_pr_draft",
            "close_issue_pr_draft",
        ):
            tool = tools[name]
            self.assertIn("进程", tool.description)
            self.assertIn("1800", tool.description)
            self.assertIn("遵守当前用户授权", tool.description)
            self.assertTrue(tool.input_schema["properties"])
        self.assertFalse(tools["start_issue_pr_draft"].annotations.read_only_hint)
        self.assertTrue(tools["get_issue_pr_draft"].annotations.read_only_hint)
        self.assertFalse(tools["close_issue_pr_draft"].annotations.open_world_hint)

    async def test_create_repository_branch_via_mcp_call_tool(self) -> None:
        self.enterContext(isolated_git_environment())
        with tempfile.TemporaryDirectory(prefix="mcp branch tool 日本語 ") as temp:
            repo = Path(temp) / "repo with spaces"
            repo.mkdir()
            (
                await asyncio.to_thread(
                    subprocess.run, ["git", "init", "-q"], cwd=repo, check=True
                )
            )
            (
                await asyncio.to_thread(
                    subprocess.run,
                    ["git", "config", "user.name", "Synthetic"],
                    cwd=repo,
                    check=True,
                )
            )
            (
                await asyncio.to_thread(
                    subprocess.run,
                    ["git", "config", "user.email", "fixture@example.invalid"],
                    cwd=repo,
                    check=True,
                )
            )
            (repo / "tracked").write_bytes(b"baseline\n")
            (
                await asyncio.to_thread(
                    subprocess.run, ["git", "add", "tracked"], cwd=repo, check=True
                )
            )
            (
                await asyncio.to_thread(
                    subprocess.run,
                    ["git", "commit", "-qm", "baseline"],
                    cwd=repo,
                    check=True,
                )
            )
            head_oid = (
                await asyncio.to_thread(
                    subprocess.run,
                    ["git", "rev-parse", "HEAD"],
                    cwd=repo,
                    check=True,
                    capture_output=True,
                    text=True,
                )
            ).stdout.strip()
            raw = await complete_server.call_tool(
                "create_repository_branch",
                {
                    "repo_path": str(repo),
                    "branch_name": "feat/mcp-call",
                    "expected_head_oid": head_oid,
                },
            )
            self.assertFalse(raw.is_error)
            data = raw.structured_content
            self.assertTrue(data["ok"], data)
            self.assertTrue(data["created"])
            self.assertEqual(data["start_head_oid"], head_oid)

    async def test_preserves_errors_and_nonredundant_content(self) -> None:
        payload = {"ok": True}
        duplicate = TextContent(text=json.dumps(payload))
        summary = TextContent(text="操作完成")
        for reply in (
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
                result = await complete_server.call_tool("sample", {})
                self.assertEqual(result.model_dump(), expected)

    async def test_real_tool_calls_return_expected_guidance_order_and_memory_payload(
        self,
    ) -> None:
        guidance_result = await complete_server.call_tool(
            "get_codex_session_summary_guidance", {}
        )
        guidance = tool_json(guidance_result)
        self.assertEqual(guidance["ok"], True)
        self.assertEqual(len(guidance["questions"]), 7)

        source_input = {
            "source_link": f"codex://threads/{self.A}",
            "created_at": "2026-01-01T00:00:00Z",
            "title": "测试会话",
        }
        order_result = await complete_server.call_tool(
            "order_codex_session_sources", {"sources": [source_input]}
        )
        ordered = tool_json(order_result)
        self.assertEqual(ordered["deduplicated_count"], 1)
        self.assertTrue(ordered["ready"])

        with patch.object(
            service, "validated_repo_path", return_value=("/tmp/fixture", None)
        ):
            prepare_result = await complete_server.call_tool(
                "prepare_codex_session_memory",
                {
                    "repo_path": "/tmp/fixture",
                    "source": source_input,
                    "summary": "## User format\nRaw summary.",
                    "evidence_refs": ["turn:2"],
                },
            )
        prepared = tool_json(prepare_result)
        self.assertEqual(prepared["status"], "prepared")
        self.assertTrue(
            prepared["payload"]["content"].endswith("## User format\nRaw summary.")
        )


if __name__ == "__main__":
    unittest.main()
