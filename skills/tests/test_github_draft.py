import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "github-issues-and-pull-requests"


class GitHubDraftFilesTests(unittest.TestCase):
    def test_import_only_reviewed_candidates_without_overwriting(self):
        with tempfile.TemporaryDirectory() as temp:
            body = Path(temp) / "issue.md"
            title = body.with_suffix(".title.txt")
            command = [
                sys.executable,
                str(SKILL / "scripts" / "github_draft.py"),
                "from-mcp",
                "issue",
                str(body),
            ]
            candidate = {
                "title": "修正导出",
                "content": "## 背景与影响\n空报表失败\n## 目标与范围\n导出\n## 验收标准\n返回空列表",
                "missing_facts": [],
            }
            result = {
                "ok": True,
                "adoptable": True,
                "quality_status": "ready_for_agent_review",
                "quality_review": {
                    "language_compliant": True,
                    "evidence_supported": True,
                    "coverage_sufficient": True,
                    "missing_facts": [],
                },
                "candidate": candidate,
            }

            def run(**changes):
                payload = {
                    "ok": True,
                    "result": {
                        "isError": False,
                        "content": [],
                        "structuredContent": {**result, **changes},
                    },
                }
                return subprocess.run(
                    command, input=json.dumps(payload), text=True, capture_output=True
                )

            self.assertNotEqual(run(adoptable=False).returncode, 0)
            self.assertNotEqual(
                run(candidate={**candidate, "content": "invalid"}).returncode, 0
            )
            self.assertFalse(body.exists())
            self.assertFalse(title.exists())
            self.assertEqual(run().returncode, 0)
            self.assertNotEqual(
                run(candidate={**candidate, "title": "替换"}).returncode, 0
            )
            self.assertEqual(title.read_text().strip(), candidate["title"])
            self.assertEqual(body.read_text(), candidate["content"])

    def test_create_and_check_title_with_body_for_issue_and_pr(self):
        with tempfile.TemporaryDirectory(prefix="draft files ") as temp:
            for kind in ("issue", "pr"):
                with self.subTest(kind=kind):
                    body = Path(temp) / f"{kind}.md"
                    title = body.with_suffix(".title.txt")
                    command = [
                        sys.executable,
                        str(SKILL / "scripts" / "github_draft.py"),
                    ]
                    create = [*command, "create", kind, str(body)]
                    check = [*command, "check", kind, str(body)]
                    result = subprocess.run(
                        create, capture_output=True, text=True, check=True
                    )
                    self.assertEqual(
                        result.stdout.splitlines(), [str(body), str(title)]
                    )
                    self.assertEqual(title.read_bytes(), b"")
                    template = (SKILL / "assets" / f"{kind}.md").read_bytes()
                    self.assertEqual(body.read_bytes(), template)
                    body.write_text(
                        "\n\n".join(
                            f"{line}\n\n{'Closes #12' if line == '## 关联 Issue' else '已核对的说明。'}"
                            for line in template.decode("utf-8").splitlines()
                            if line.startswith("## ")
                        ),
                        encoding="utf-8",
                    )
                    result = subprocess.run(check, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("标题文件", result.stderr)
                    title.write_text("定稿标题\n", encoding="utf-8")
                    subprocess.run(check, capture_output=True, check=True)

                    body.unlink()
                    result = subprocess.run(create, capture_output=True)
                    self.assertEqual(result.returncode, 1)
                    self.assertFalse(body.exists())
                    self.assertEqual(title.read_text(encoding="utf-8"), "定稿标题\n")
