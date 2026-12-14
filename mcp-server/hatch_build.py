"""从 Skill 源构建独立资源；sdist 自带同一份源，不回溯开发仓库。"""

import os
import re
import runpy
import subprocess
import tempfile
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface

_GIT_COMMIT_FILE = "git-commit.txt"
_SKILL_INSTALLATION = runpy.run_path(
    str(
        Path(__file__).parent / "dev_agent_toolkit_tools/services/skill_installation.py"
    )
)


def _source_git_commit(root: Path) -> str | None:
    """Capture the source HEAD or reuse the commit carried by the sdist."""
    try:
        if (root / "skill-source").is_dir():
            commit = (root / _GIT_COMMIT_FILE).read_text(encoding="ascii").strip()
        elif (root.parent / ".git").exists():
            environment = {
                key: value
                for key, value in os.environ.items()
                if not key.startswith("GIT_")
            }
            environment["GIT_NO_LAZY_FETCH"] = "1"
            result = subprocess.run(
                [
                    "git",
                    "--no-pager",
                    "--no-optional-locks",
                    "-C",
                    str(root.parent),
                    "rev-parse",
                    "--verify",
                    "HEAD^{commit}",
                ],
                env=environment,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                check=True,
                timeout=5,
            )
            commit = result.stdout.decode("ascii").strip()
        else:
            return None
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return None
    return commit if re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", commit) else None


class CustomBuildHook(BuildHookInterface):
    def initialize(self, version, build_data):
        root = Path(self.root)
        # sdist 中优先使用封装的源；仅开发构建从仓库的唯一源取得资源。
        source = root / "skill-source"
        if not source.exists():
            source = root.parent / "skills" / "dev-agent-toolkit"
        manifest, payload = _SKILL_INSTALLATION["load_skill_source"](
            source, self.metadata.version
        )

        self._stage = tempfile.TemporaryDirectory(
            prefix="dev-agent-toolkit-skill-build-"
        )
        # Only the skill subtree is bundled. Keep Git metadata next to it.
        staging_root = Path(self._stage.name)
        stage = staging_root / "skill"
        for name, data in payload.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        destination = "skill-source"
        if self.target_name == "wheel":
            (stage / "manifest.json").write_bytes(
                _SKILL_INSTALLATION["_manifest_bytes"](manifest)
            )
            destination = "dev_agent_toolkit_tools/skill_bundle"
        build_data.setdefault("force_include", {})[str(stage)] = destination

        commit = _source_git_commit(root)
        if commit is not None:
            commit_file = staging_root / _GIT_COMMIT_FILE
            commit_file.write_text(commit + "\n", encoding="ascii")
            if self.target_name == "wheel":
                build_data["extra_metadata"][str(commit_file)] = _GIT_COMMIT_FILE
            else:
                build_data["force_include"][str(commit_file)] = _GIT_COMMIT_FILE

    def finalize(self, version, build_data, artifact_path):
        self._stage.cleanup()
