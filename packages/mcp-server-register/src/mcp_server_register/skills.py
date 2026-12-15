"""Load the project's allowlisted files once, independently of the caller's cwd."""

from pathlib import Path

from mcp_server_protocol_impl.extensions import SkillsExtension

from .skill_files import skill_files


def load_skills() -> SkillsExtension:
    package = Path(__file__).resolve().parent
    root = package / "_skills"
    if package.parent.parts[-3:] == ("packages", "mcp-server-register", "src"):
        root = package.parents[3] / "skills"
    return SkillsExtension(
        {
            name: {path: file.read_bytes() for path, file in files.items()}
            for name, files in skill_files(root).items()
        }
    )
