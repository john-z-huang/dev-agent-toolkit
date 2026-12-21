import json
from unittest.mock import patch

from mcp_server_register.registration import tool_catalog
from mcp_server_tools.openai import openai_client

from dev_toolkits_cli.dispatch import LocalTool
from packages.tests.commit_fixtures import CommitTestCase
from packages.tests.worktree_fixtures import isolated_git_environment


class LocalCommitTests(CommitTestCase):
    async def test_commit_checks_draft_snapshot_in_cli_event_loop(self):
        self.enterContext(isolated_git_environment())
        root = self.staged_repository()
        self.git(root, "config", "user.name", "Fixture")
        self.git(root, "config", "user.email", "fixture@example.invalid")
        catalog = tool_catalog()
        generate = LocalTool.bind(catalog["generate_git_commit_message"])
        commit = LocalTool.bind(catalog["commit_repository_changes"])
        with patch.object(
            openai_client, "parse_response", return_value=self.staged_candidate("S1")
        ):
            draft = json.loads(
                await generate.call({"repo_path": str(root), "compact": True})
            )
        self.assertTrue(draft["adoptable"])
        args = {
            "repo_path": str(root),
            "message": draft["message"],
            "expected_snapshot": draft["snapshot"],
        }
        path = root / "staged.txt"
        original = path.read_bytes()
        path.write_text("changed after review\n", encoding="utf-8")
        self.git(root, "add", "--", path.name)
        rejected = json.loads(await commit.call(args))
        self.assertEqual(
            rejected, {"ok": False, "error_code": "commit_snapshot_changed"}
        )

        path.write_bytes(original)
        self.git(root, "add", "--", path.name)
        result = json.loads(await commit.call(args))
        self.assertTrue(result["ok"])
        self.assertTrue(result["committed"])
        self.assertEqual(result["message"], draft["message"])
        self.assertEqual(result["paths"], [path.name])
