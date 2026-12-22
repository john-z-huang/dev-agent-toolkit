"""Exercise short requests through the real MCP adapter, with offline model replies."""

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

from jsonschema import Draft202012Validator
from mcp.client import Client
from mcp_server_tools.authoring import draft_sessions
from mcp_server_tools.openai import openai_client

from packages.tests.commit_fixtures import CommitTestCase
from .mcp_fixture import mcp


class ShortDraftTests(CommitTestCase):
    def setUp(self):
        self.parse = self.enterContext(patch.object(openai_client, "parse_response"))
        self.enterContext(
            patch.object(draft_sessions, "store", draft_sessions.DraftStore())
        )
        self.short = {"kind": "issue", "facts": "空报表导出失败，需要返回空列表。"}
        self.generated = self._generated(["F1"]).model_copy(
            update={"missing_facts": []}
        )

    async def call(self, request, name="generate_skill_content"):
        tool = next(t for t in (await self.client.list_tools()).tools if t.name == name)
        fields = tool.output_schema["$defs"]["Candidate"]["properties"]
        self.assertEqual(fields["title"]["type"], "string")
        self.assertNotIn("title", fields["title"])
        args = {"request": request}
        Draft202012Validator(tool.input_schema).validate(args)
        result = await self.client.call_tool(name, args)
        self.assertFalse(result.is_error, result.content)
        self.assertEqual(result.content, [])
        Draft202012Validator(tool.output_schema).validate(result.structured_content)
        return result.structured_content

    def changes(self):
        root = self.repository()
        self.git(root, "config", "user.name", "Fixture")
        self.git(root, "config", "user.email", "fixture@example.invalid")
        self.git(root, "config", "commit.gpgsign", "false")
        self.git(root, "config", "core.hooksPath", "/dev/null")

        def commit(file, content):
            (root / file).write_text(content)
            self.git(root, "add", "--", file)
            self.git(root, "commit", "-m", "docs: 示例")
            return subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True
            ).strip()

        base = commit("other", "unrelated")
        early = commit("a.txt", "first")
        head = commit("a.txt", "final")
        (root / "a.txt").write_text("unstaged")
        return {"repo_path": str(root), "base": base, "head": head}, early

    async def test_range_is_expanded_once_and_reviewed_without_local_context(self):
        async with Client(mcp) as self.client:
            changes, early = self.changes()
            self.parse.side_effect = [
                self._completed(
                    self.generated.model_copy(
                        update={"used_evidence_refs": ["F1", "G1"]}
                    )
                ),
                self._completed(self._review()),
            ]
            result = await self.call(
                {"kind": "pr", "facts": "单元测试通过", "changes": changes}
            )
            self.assertTrue(result["adoptable"], result)
            self.assertEqual(self.parse.await_count, 2)
            payload, review = [
                json.loads(c.kwargs["input"]) for c in self.parse.await_args_list
            ]
            self.assertEqual(payload, review["request"])
            facts = payload["evidence"][1]["content"]
            for value in (
                early,
                changes["base"],
                changes["head"],
                "a.txt",
                "+final",
                "最终净 diff",
            ):
                self.assertIn(value, facts)
            for value in ("unstaged", "unrelated", changes["repo_path"]):
                self.assertNotIn(value, str(payload))

    async def test_range_counts_distinct_paths_across_commits_and_net_diff(self):
        changes, _ = self.changes()
        root = Path(changes["repo_path"])

        def commit_changes():
            self.git(root, "add", "--", ".")
            self.git(root, "commit", "-m", "docs: 更新文件")
            changes["head"] = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True
            ).strip()

        # a.txt 已在多个提交中出现。合并历史和净差异后恰好 500 个不同路径。
        for i in range(499):
            (root / f"change-{i}.txt").write_text("updated\n")
        commit_changes()
        async with Client(mcp) as self.client:
            self.parse.side_effect = [
                self._completed(self.generated),
                self._completed(self._review()),
            ]
            result = await self.call({**self.short, "changes": changes})
            self.assertTrue(result["adoptable"], result)
            evidence = json.loads(self.parse.await_args_list[0].kwargs["input"])[
                "evidence"
            ]
            self.assertGreater(len(evidence[1]["content"].encode()), 12000)
            # 净差异仍是 500 个路径，但历史中被替换的文件也必须计入总量。
            (root / "change-0.txt").unlink()
            (root / "extra").write_text("extra")
            commit_changes()
            result = await self.call({**self.short, "changes": changes})
            self.assertEqual(result["error_code"], "git_range_too_large")
            self.assertEqual(self.parse.await_count, 2)

    async def test_unknown_empty_and_invalid_ranges_never_send(self):
        async with Client(mcp) as self.client:
            changes, _ = self.changes()
            for head, code in [
                (changes["base"], "git_range_empty"),
                ("0" * 40, "git_range_unavailable"),
            ]:
                result = await self.call(
                    {**self.short, "changes": {**changes, "head": head}}
                )
                self.assertEqual(result["error_code"], code)
            bad = await self.client.call_tool(
                "generate_skill_content",
                {"request": {**self.short, "changes": {**changes, "head": "HEAD"}}},
            )
            self.assertTrue(bad.is_error)
            self.parse.assert_not_awaited()

    async def test_missing_facts_skip_review_and_require_changed_evidence(self):
        async with Client(mcp) as self.client:
            self.parse.side_effect = [
                self._completed(self._generated(["F1"])),
                self._completed(self.generated),
                self._completed(self._review()),
            ]
            first = await self.call(
                {
                    "request_id": "short-start-0001",
                    "draft": {**self.short, "repair_once": True},
                },
                "start_issue_pr_draft",
            )
            self.assertEqual(first["error_code"], "missing_facts")
            self.assertEqual(first["revision"], 0)
            self.assertNotIn("candidate", first)
            req = {
                "request_id": "short-revise-001",
                "expected_revision": 0,
                "draft_session_id": first["draft_session_id"],
                "feedback": "补全",
            }
            blocked = await self.call(req, "revise_issue_pr_draft")
            self.assertEqual(blocked["missing_facts"], ["缺少结果证据"])
            self.assertEqual(self.parse.await_count, 1)
            req.pop("feedback")
            req.update(request_id="short-revise-002", facts="单元测试通过")
            updated = await self.call(req, "revise_issue_pr_draft")
            self.assertTrue(updated["adoptable"], updated)
            self.assertEqual(updated["revision"], 1)
            self.assertEqual(await self.call(req, "revise_issue_pr_draft"), updated)
            self.assertEqual(self.parse.await_count, 3)

    async def test_repeated_gaps_retain_facts_without_replaying_old_evidence(self):
        async with Client(mcp) as self.client:
            missing = self._completed(self._generated(["F1"]))
            self.parse.side_effect = [
                missing,
                missing,
                self._completed(self.generated),
                self._completed(self._review()),
            ]
            first = await self.call(
                {"request_id": "pending-start-01", "draft": self.short},
                "start_issue_pr_draft",
            )
            sid = first["draft_session_id"]
            req = {
                "request_id": "pending-revise-01",
                "draft_session_id": sid,
                "expected_revision": 0,
                "facts": "测试环境为 Linux",
            }
            second = await self.call(req, "revise_issue_pr_draft")
            self.assertEqual(second["revision"], 1)
            lookup = await self.client.call_tool(
                "get_issue_pr_draft", {"draft_session_id": sid}
            )
            self.assertEqual(
                lookup.structured_content["missing_facts"], second["missing_facts"]
            )
            self.assertEqual(lookup.structured_content["result"], {})
            req.update(request_id="pending-revise-02", expected_revision=1)
            self.assertEqual(
                (await self.call(req, "revise_issue_pr_draft"))["error_code"],
                "missing_facts",
            )
            self.assertEqual(self.parse.await_count, 2)
            req.update(request_id="pending-revise-03", facts="空报表测试通过")
            final = await self.call(req, "revise_issue_pr_draft")
            self.assertTrue(final["adoptable"])
            evidence = json.loads(self.parse.await_args_list[-2].kwargs["input"])[
                "evidence"
            ]
            self.assertEqual(
                [e["content"] for e in evidence],
                [self.short["facts"], "测试环境为 Linux", "空报表测试通过"],
            )

    async def test_repair_opt_in_once_no_retry_on_missing_evidence_or_refusal(self):
        async with Client(mcp) as self.client:
            negative = self._completed(
                self._review(coverage_sufficient=False, review_notes=["未覆盖 F1"])
            )
            good = self._completed(self.generated)
            req = {**self.short, "repair_once": True}
            self.parse.side_effect = [good, negative]
            self.assertFalse((await self.call(self.short))["adoptable"])
            self.assertEqual(self.parse.await_count, 2)
            self.parse.reset_mock()
            self.parse.side_effect = [good, negative, good, negative]
            result = await self.call(req)
            self.assertFalse(result["adoptable"])
            self.assertIn("prior_usage", result)
            self.assertEqual(self.parse.await_count, 4)
            self.parse.reset_mock()
            self.parse.side_effect = [
                good,
                negative,
                good,
                self._completed(self._review()),
            ]
            revised = await self.call(req)
            self.assertTrue(revised["adoptable"])
            self.assertEqual(self.parse.await_count, 4)
            generation = json.loads(self.parse.await_args_list[2].kwargs["input"])
            final_review = json.loads(self.parse.await_args_list[3].kwargs["input"])
            self.assertEqual(
                generation["evidence"], final_review["request"]["evidence"]
            )
            self.assertIn("previous_review", generation["revision_context"])
            self.assertNotIn("revision_context", final_review["request"])
            self.parse.reset_mock()
            self.parse.side_effect = [
                good,
                self._completed(self._review(missing_facts=["缺验证"])),
            ]
            self.assertFalse((await self.call(req))["adoptable"])
            self.assertEqual(self.parse.await_count, 2)
            self.parse.reset_mock()
            self.parse.side_effect = [good, self._completed(None, refusal=True)]
            self.assertEqual(
                (await self.call(req))["error_code"], "quality_review_refusal"
            )
            self.assertEqual(self.parse.await_count, 2)
