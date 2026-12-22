import asyncio
import subprocess
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator
from mcp.client import Client

from .mcp_fixture import mcp as complete_server
from packages.tests.worktree_fixtures import isolated_git_environment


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

            async with Client(complete_server) as client:
                tools = {tool.name: tool for tool in (await client.list_tools()).tools}
                for name in (
                    "audit_worktree_base_sync",
                    "merge_repository_branch",
                    "rebase_repository_branch",
                    "continue_repository_merge",
                    "continue_repository_rebase",
                    "abort_repository_merge",
                    "abort_repository_rebase",
                ):
                    with self.subTest(tool=name):
                        self.assertIn("不限制文件数量", tools[name].description)
                        self.assertIn("256 KiB", tools[name].description)
                raw = await client.call_tool(
                    "audit_worktree_base_sync",
                    {"repo_path": str(repo), "base_ref": "main", "remote": None},
                )
            self.assertFalse(raw.is_error, raw.content)
            self.assertEqual(raw.content, [])
            payload = raw.structured_content
            Draft202012Validator(
                tools["audit_worktree_base_sync"].output_schema
            ).validate(payload)
            self.assertTrue(payload["ok"], payload)
            self.assertEqual(payload["status"], "up_to_date")
            self.assertEqual(payload["head_oid"], base_oid)
            self.assertEqual(payload["publication_status"], "unknown")
            self.assertFalse(payload["network_accessed"])
