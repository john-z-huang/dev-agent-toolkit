import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "github-issues-and-pull-requests"


class GitHubDraftFilesTests(unittest.TestCase):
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
