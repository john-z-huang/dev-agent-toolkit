"""Bundle the workspace libraries and source revision into the CLI release."""

import os
import re
import subprocess
import tempfile
from pathlib import Path
from runpy import run_path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface

_GIT_COMMIT_FILE = "git-commit.txt"
_BUNDLED_PACKAGES = {
    "mcp-server-register": "mcp_server_register",
    "mcp-server-tools": "mcp_server_tools",
    "mcp-server-protocol-impl": "mcp_server_protocol_impl",
}


def _source_git_commit(root: Path) -> str | None:
    """Capture the source HEAD or reuse the commit carried by the sdist."""
    try:
        if (root / _GIT_COMMIT_FILE).is_file():
            commit = (root / _GIT_COMMIT_FILE).read_text(encoding="ascii").strip()
        elif (root.parent.parent / ".git").exists():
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
                    str(root.parent.parent),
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
    _stage: tempfile.TemporaryDirectory | None = None

    def initialize(self, version, build_data):
        root = Path(self.root)
        # The sdist carries all bundled packages under src/. Rebuilding it
        # must not consult another checkout or resolve private distributions.
        if version != "editable":
            for member, package in _BUNDLED_PACKAGES.items():
                if (root / "src" / package).is_dir():
                    continue
                source = root.parent / member / "src" / package
                destination = (
                    package if self.target_name == "wheel" else f"src/{package}"
                )
                build_data["force_include"][str(source)] = destination
                if member == "mcp-server-register":
                    # Load the standalone selector without importing the server
                    # (and its runtime dependencies) into the build environment.
                    select_files = run_path(str(source / "skill_files.py"))[
                        "skill_files"
                    ]
                    for skill, files in select_files(
                        root.parent.parent / "skills"
                    ).items():
                        for name, path in files.items():
                            build_data["force_include"][str(path)] = (
                                f"{destination}/_skills/{skill}/{name}"
                            )

        commit = _source_git_commit(root)
        if commit is None:
            return
        self._stage = tempfile.TemporaryDirectory(prefix="toolkit-build-")
        commit_file = Path(self._stage.name) / _GIT_COMMIT_FILE
        commit_file.write_text(commit + "\n", encoding="ascii")
        if self.target_name == "wheel":
            build_data["extra_metadata"][str(commit_file)] = _GIT_COMMIT_FILE
        else:
            build_data["force_include"][str(commit_file)] = _GIT_COMMIT_FILE

    def finalize(self, version, build_data, artifact_path):
        if self._stage is not None:
            self._stage.cleanup()
