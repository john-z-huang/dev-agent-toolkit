import json
from unittest.mock import AsyncMock, patch

from jsonschema import Draft202012Validator
from mcp.client import Client

from mcp_server_tools.authoring.commit_content import generate_git_commit_message
from mcp_server_tools.openai import openai_client
from mcp_server_tools.repository.staged_commit import (
    commit_snapshot,
    read_staged_diff,
)
from mcp.server.mcpserver.exceptions import ToolError
from .mcp_fixture import mcp
from packages.tests.commit_fixtures import CommitTestCase


class CommitMCPTests(CommitTestCase):
    async def test_large_stage_draft_and_snapshot_commit(self):
        root = self.repository()
        self.git(root, "config", "user.name", "Fixture")
        self.git(root, "config", "user.email", "fixture@example.invalid")
        self.git(root, "config", "commit.gpgsign", "false")
        self.git(root, "config", "core.hooksPath", "/dev/null")
        paths = [f"change-{i:03}.txt" for i in range(500)] + ["last [file].txt"]
        for path in paths:
            (root / path).write_text("example " * 100 + "end\n")
        name = "generate_git_commit_message"
        async with Client(mcp) as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            self.assertIn("不限制文件数量", tools[name].description)

            async def call(tool, **args):
                result = await client.call_tool(tool, {"repo_path": str(root), **args})
                self.assertFalse(result.is_error, result.content)
                self.assertEqual(result.content, [])
                Draft202012Validator(tools[tool].output_schema).validate(
                    result.structured_content
                )
                return result.structured_content

            staged = await call("stage_repository_paths", paths=paths)
            self.assertEqual(staged["staged_paths"], paths)
            refs = [f"S{i}" for i in range(1, len(paths) + 1)]
            with patch.object(
                openai_client,
                "parse_response",
                return_value=self.staged_candidate(*refs),
            ) as parse:
                result = await call(name, compact=True)
                self.assertTrue(result["adoptable"], result)
                self.assertEqual(result["staged_path_count"], len(paths))
                sent = parse.await_args.kwargs
                self.assertTrue(openai_client.structured_response_fits(**sent))
                self.assertEqual(
                    [
                        item["reference_id"]
                        for item in json.loads(sent["input"])["evidence"]
                    ],
                    refs,
                )
                parse.assert_awaited_once()
            args = {
                "message": result["message"],
                "expected_snapshot": result["snapshot"],
            }
            last = root / paths[-1]
            original = last.read_bytes()
            last.write_text("changed\n")
            self.git(root, "add", "--", last.name)
            rejected = await call("commit_repository_changes", **args)
            self.assertEqual(rejected["error_code"], "commit_snapshot_changed")
            last.write_bytes(original)
            self.git(root, "add", "--", last.name)
            committed = await call("commit_repository_changes", **args)
            self.assertTrue(committed["committed"])
            self.assertEqual(committed["paths"], paths)

    async def test_compact_snapshot_binds_paths_without_repeating_them(self):
        root = self.staged_repository()
        self.git(root, "config", "user.name", "Fixture")
        self.git(root, "config", "user.email", "fixture@example.invalid")
        self.git(root, "config", "commit.gpgsign", "false")
        self.git(root, "config", "core.hooksPath", "/dev/null")
        async with Client(mcp) as client:
            tools = {tool.name: tool for tool in (await client.list_tools()).tools}

            async def call(name, **kwargs):
                reply = await client.call_tool(name, {"repo_path": str(root), **kwargs})
                self.assertFalse(reply.is_error, reply.content)
                self.assertEqual(reply.content, [])
                Draft202012Validator(tools[name].output_schema).validate(
                    reply.structured_content
                )
                return reply.structured_content

            with patch.object(
                openai_client,
                "parse_response",
                return_value=self.staged_candidate("S1"),
            ):
                draft = await call("generate_git_commit_message", compact=True)
            self.assertEqual(draft["staged_path_count"], 1)
            self.assertNotIn("staged_paths", draft)
            self.assertNotIn("staged_sha256", draft)
            action = "commit_repository_changes"
            args = {"message": draft["message"]}
            self.assertFalse((await call(action, **args))["ok"])
            args["expected_snapshot"] = draft["snapshot"]
            self.assertFalse(
                (await call(action, expected_paths=["other.txt"], **args))["ok"]
            )
            self.git(root, "mv", "staged.txt", "new.txt")
            self.assertEqual(
                (await call(action, **args))["error_code"], "commit_snapshot_changed"
            )
            self.git(root, "mv", "new.txt", "staged.txt")
            result = await call(action, **args)
            self.assertTrue(result["committed"])
            self.assertEqual(result["paths"], ["staged.txt"])

    async def test_staged_generation_sends_only_index(self):
        root = self.repository()
        tracked = root / "staged file.txt"
        tracked.write_text("staged-marker\n", encoding="utf-8")
        self.git(root, "add", "--", tracked.name)
        tracked.write_text("unstaged-marker\n", encoding="utf-8")
        (root / "untracked.txt").write_text("untracked-marker\n", encoding="utf-8")

        with patch.object(
            openai_client,
            "parse_response",
            new=AsyncMock(return_value=self.staged_candidate("S1")),
        ) as parse:
            reply = await mcp.call_tool(
                "generate_git_commit_message",
                {"repo_path": str(root)},
            )

        self.assertFalse(reply.is_error)
        result = reply.structured_content
        self.assertEqual(reply.content, [])
        parse.assert_awaited_once()
        payload = parse.call_args.kwargs["input"]
        self.assertIn("staged-marker", payload)
        self.assertNotIn("unstaged-marker", payload)
        self.assertNotIn("untracked-marker", payload)
        self.assertEqual(result["staged_paths"], [tracked.name])
        self.assertRegex(result["staged_sha256"], r"^[0-9a-f]{64}$")
        self.assertTrue(result["adoptable"])
        self.assertEqual(result["message"], "feat: 添加暂存文件")
        self.assertNotIn("candidate", result)
        self.assertEqual(tracked.read_text(encoding="utf-8"), "unstaged-marker\n")

    async def test_commit_rechecks_snapshot_even_when_staged_paths_match(self):
        root = self.staged_repository()
        with patch.object(
            openai_client, "parse_response", return_value=self.staged_candidate("S1")
        ):
            draft = await generate_git_commit_message(str(root))
        self.assertTrue(draft["adoptable"])
        arguments = {
            "repo_path": str(root),
            "message": draft["message"],
            "expected_paths": draft["staged_paths"],
            "expected_snapshot": draft["snapshot"],
        }
        (root / "staged.txt").write_text("changed-after-review\n", encoding="utf-8")
        self.git(root, "add", "--", "staged.txt")
        reply = await mcp.call_tool("commit_repository_changes", arguments)
        result = reply.structured_content
        self.assertEqual(result, {"ok": False, "error_code": "commit_snapshot_changed"})
        self.assertFalse(
            (root / ".git" / "refs" / "heads" / draft["snapshot"]["branch"]).exists()
        )

        self.git(root, "config", "user.name", "Fixture")
        self.git(root, "config", "user.email", "fixture@example.invalid")
        self.git(root, "config", "commit.gpgsign", "false")
        self.git(root, "config", "core.hooksPath", "/dev/null")
        current = await read_staged_diff(str(root))
        arguments["expected_snapshot"] = commit_snapshot(
            str(root), current.sha256
        ).model_dump()
        reply = await mcp.call_tool("commit_repository_changes", arguments)
        result = reply.structured_content
        self.assertTrue(result["committed"], result)
        self.assertEqual(result["message"], draft["message"])
        self.assertEqual(result["paths"], ["staged.txt"])

    async def test_commit_tool_rejects_removed_arguments(self):
        with (
            patch.object(openai_client, "parse_response") as parse,
            self.assertRaisesRegex(ToolError, "Invalid tool arguments"),
        ):
            await mcp.call_tool(
                "generate_git_commit_message",
                {
                    "repo_path": str(self.staged_repository()),
                    "request": {"diff": "extra"},
                },
            )
        parse.assert_not_called()
