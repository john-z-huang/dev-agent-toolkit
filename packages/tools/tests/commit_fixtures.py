import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from dev_agent_toolkit_tools.authoring import ai_workflow
from packages.tools.tests.ai_workflow_fixtures import ContentGenerationTestCase


class CommitTestCase(ContentGenerationTestCase):
    def repository(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve()
        self.git(root, "init", "--quiet")
        return root

    def git(self, root, *arguments):
        subprocess.run(["git", *arguments], cwd=root, capture_output=True, check=True)

    def staged_candidate(self, *refs):
        return self._completed(
            ai_workflow.GeneratedContent(
                title="feat: 添加暂存文件",
                content="",
                used_evidence_refs=list(refs),
                missing_facts=[],
                review_notes=[],
            )
        )

    def staged_repository(self):
        root = self.repository()
        (root / "staged.txt").write_text("staged-marker\n", encoding="utf-8")
        self.git(root, "add", "--", "staged.txt")
        return root
