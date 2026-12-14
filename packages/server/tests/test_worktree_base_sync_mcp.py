import asyncio
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from packages.server.tests.mcp_fixture import mcp as complete_server
from packages.tools.tests.worktree_fixtures import isolated_git_environment


class WorktreeBaseSyncMcpTests(unittest.IsolatedAsyncioTestCase):
    async def test_audit_is_discoverable_and_callable_with_synthetic_input(
        self,
    ) -> None:
        self.enterContext(isolated_git_environment())
        with tempfile.TemporaryDirectory(prefix="mcp base audit ") as temp:
            repo = Path(temp) / "repo"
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
            (repo / "base.txt").write_text("base\n", encoding="utf-8")
            (
                await asyncio.to_thread(
                    subprocess.run, ["git", "add", "base.txt"], cwd=repo, check=True
                )
            )
            (
                await asyncio.to_thread(
                    subprocess.run,
                    ["git", "commit", "-m", "baseline"],
                    cwd=repo,
                    check=True,
                )
            )
            (
                await asyncio.to_thread(
                    subprocess.run,
                    ["git", "branch", "-M", "main"],
                    cwd=repo,
                    check=True,
                )
            )
            base_oid = (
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
                "audit_worktree_base_sync",
                {"repo_path": str(repo), "base_ref": "main", "remote": None},
            )
            self.assertFalse(raw.is_error)
            payload = json.loads(raw.content[0].text)
            self.assertTrue(payload["ok"], payload)
            self.assertEqual(payload["status"], "up_to_date")
            self.assertEqual(payload["head_oid"], base_oid)
            self.assertEqual(payload["publication_status"], "unknown")
            self.assertFalse(payload["network_accessed"])
