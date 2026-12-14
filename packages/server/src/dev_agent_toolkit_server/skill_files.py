"""Select the same files for the build hook and the editable server.

Keep this module standalone so an isolated Hatch build needs no runtime packages.
"""

from pathlib import Path

_SCRIPTS = {"scripts/github_draft.py", "scripts/validate_github_draft.py"}


def skill_files(root: Path) -> dict[str, Path]:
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
        if path.suffix == ".md" or name in _SCRIPTS:
            files[name] = path
    return files
