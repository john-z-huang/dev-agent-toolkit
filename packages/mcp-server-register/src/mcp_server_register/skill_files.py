"""Select the same files for the build hook and the editable server.

Keep this module standalone so an isolated Hatch build needs no runtime packages.
"""

from pathlib import Path

SKILL_NAMES = (
    "local-mcp-tools",
    "git-repository-workflows",
    "github-issues-and-pull-requests",
    "code-analysis-and-editing",
    "project-versioning",
    "shell-commands-and-runtimes",
    "code-lint-format",
    "api-input-review-and-content-generation",
    "session-history",
    "local-cli-tools",
)

SKILL_SCRIPTS = {
    "github-issues-and-pull-requests": {
        "scripts/github_draft.py",
        "scripts/validate_github_draft.py",
    },
    "git-repository-workflows": {
        "scripts/commit-review.sh",
        "scripts/commit-review_compatible.sh",
    },
}


def skill_files(root: Path) -> dict[str, dict[str, Path]]:
    """Allowlist published roots, excluding templates, tests and local additions."""
    if root.is_symlink() or len(set(SKILL_NAMES)) != len(SKILL_NAMES):
        raise ValueError("Invalid or duplicate Skill root")
    return {name: _files(root / name) for name in SKILL_NAMES}


def _files(root: Path) -> dict[str, Path]:
    if root.is_symlink() or not (root / "SKILL.md").is_file():
        raise ValueError("Missing Skill snapshot")
    files = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Skill source must not contain symlinks")
        relative = path.relative_to(root)
        if not path.is_file() or any(part.startswith(".") for part in relative.parts):
            continue
        name = relative.as_posix()
        if path.suffix == ".md" or name in SKILL_SCRIPTS.get(root.name, ()):
            files[name] = path
    return files
