from __future__ import annotations

import json
import unittest
from subprocess import CompletedProcess
from unittest.mock import patch

from dev_agent_toolkit_tools.repository import github_cli, workflows


class GitHubMergeTests(unittest.TestCase):
    def setUp(self):
        self.pr = {
            "state": "OPEN",
            "mergeable": "MERGEABLE",
            "baseRefName": "release/v1",
            "headRefName": "fix/example",
            "headRefOid": "a" * 40,
        }
        self.checks = CompletedProcess(
            [], 1, "", "no checks reported on the 'fix/example' branch\n"
        )
        self.protection = {"enforcement_level": "off", "contexts": [], "checks": []}
        self.rules = []
        self.read = self.enterContext(
            patch.object(github_cli, "run_fixed", side_effect=self.read_gh)
        )
        self.merge = self.enterContext(
            patch.object(workflows, "run_fixed", return_value=CompletedProcess([], 0))
        )
        self.enterContext(
            patch.object(workflows, "validated_repo_path", return_value=("/repo", None))
        )

    def read_gh(self, args, *, cwd):
        self.assertEqual(cwd, "/repo")
        if args[:3] == ["gh", "pr", "view"]:
            data = (
                self.pr
                if not self.merge.called
                else {
                    "number": 12,
                    "state": "MERGED",
                    "mergedAt": "2026-11-01T12:00:00Z",
                    "baseRefName": self.pr["baseRefName"],
                    "headRefName": self.pr["headRefName"],
                    "mergeCommit": {"oid": "b" * 40},
                }
            )
        elif args[:3] == ["gh", "pr", "checks"]:
            self.assertIn("--required", args)
            return self.checks
        elif args == ["gh", "api", "repos/owner/repo/branches/release%2Fv1"]:
            data = {
                "name": "release/v1",
                "protection": {"required_status_checks": self.protection},
            }
        elif args == ["gh", "api", "repos/owner/repo/rules/branches/release%2Fv1"]:
            if isinstance(self.rules, CompletedProcess):
                return self.rules
            data = self.rules
        else:
            self.fail(args)
        return CompletedProcess(args, 0, json.dumps(data), "")

    def run_merge(self):
        return workflows.merge_github_pull_request("/repo", "owner/repo", 12, "squash")

    def test_missing_reports_require_confirmation_on_the_base_branch(self):
        for prefix in ("no checks", "no required checks"):
            with self.subTest(prefix=prefix):
                self.merge.reset_mock()
                self.checks.stderr = f"{prefix} reported on the 'fix/example' branch\n"
                self.rules = [{"type": "pull_request"}]
                result = self.run_merge()
                self.assertTrue(result["ok"], result)
                self.assertEqual(result["pre_merge_head_oid"], self.pr["headRefOid"])
                self.merge.assert_called_once_with(
                    ["gh", "pr", "merge", "12", "--squash", "--repo", "owner/repo"],
                    cwd="/repo",
                )

    def test_missing_required_results_or_unknown_configuration_stop_merge(self):
        for protection, rules in (
            ({"enforcement_level": "everyone", "contexts": ["ci"]}, []),
            (self.protection, [{"type": "required_status_checks"}]),
            (self.protection, [{"type": "workflows"}]),
            (self.protection, CompletedProcess([], 1, "", "access denied")),
            (None, []),
            (self.protection, {"message": "invalid"}),
        ):
            with self.subTest(protection=protection, rules=rules):
                self.protection, self.rules = protection, rules
                self.assertFalse(self.run_merge()["ok"])
        self.merge.assert_not_called()

    def test_other_failures_never_become_empty_checks(self):
        for code, stdout, stderr in (
            (1, "", "authentication failed"),
            (1, "", "no checks reported on the 'other' branch"),
            (1, '[{"bucket":"fail"}]', self.checks.stderr),
            (8, "", self.checks.stderr),
            (0, "invalid JSON", ""),
            (0, '[{"name":"ci","bucket":"pending"}]', ""),
            (0, '[{"name":"ci","bucket":"fail"}]', ""),
            (0, '[{"bucket":"pass"}]', ""),
        ):
            with self.subTest(code=code, stdout=stdout, stderr=stderr):
                self.read.reset_mock()
                self.checks = CompletedProcess([], code, stdout, stderr)
                self.assertFalse(self.run_merge()["ok"])
                self.assertEqual(self.read.call_count, 2)
        self.merge.assert_not_called()

    def test_reported_passing_checks_need_no_extra_api_calls(self):
        self.checks = CompletedProcess([], 0, '[{"name":"ci","bucket":"pass"}]', "")
        self.assertTrue(self.run_merge()["ok"])
        self.assertEqual(self.read.call_count, 3)
