import json
from unittest.mock import AsyncMock, patch

from dev_agent_toolkit_tools.authoring.commit_content import generate_git_commit_message
from dev_agent_toolkit_tools.openai import openai_client
from dev_agent_toolkit_tools.repository.staged_commit import (
    commit_snapshot,
    read_staged_diff,
)
from mcp.server.mcpserver.exceptions import ToolError
from packages.server.tests.mcp_fixture import mcp
from packages.tools.tests.commit_fixtures import CommitTestCase


class CommitMCPTests(CommitTestCase):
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
        self.assertEqual(json.loads(reply.content[0].text), result)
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
        result = reply.structured_content or json.loads(reply.content[0].text)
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
        result = reply.structured_content or json.loads(reply.content[0].text)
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
