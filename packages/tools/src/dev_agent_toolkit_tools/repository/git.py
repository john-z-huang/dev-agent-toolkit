"""Git ref, status, path and index checks."""

from pathlib import Path, PurePosixPath

from .policy import REMOTE_BRANCH_PATTERN
from .process import run_fixed


def current_branch(root: str) -> str | None:
    result = run_fixed(["git", "branch", "--show-current"], cwd=root)
    return (
        result.stdout.strip()
        if result.returncode == 0 and result.stdout.strip()
        else None
    )


def valid_local_branch(root: str, name: str) -> str | None:
    result = run_fixed(["git", "check-ref-format", "--branch", name], cwd=root)
    return None if result.returncode == 0 else "branch_name 不是有效的本地分支名"


def valid_remote_branch(name: str) -> bool:
    return bool(
        name
        and REMOTE_BRANCH_PATTERN.fullmatch(name)
        and ".." not in name
        and "//" not in name
    )


def safe_relative_path(value: str) -> PurePosixPath | None:
    if not value or "\\" in value or value.startswith("/"):
        return None
    path = PurePosixPath(value)
    if path.as_posix() != value or any(part in {"", ".", ".."} for part in path.parts):
        return None
    if ".git" in path.parts:
        return None
    return path


def require_clean_worktree(cwd: str) -> str | None:
    result = run_fixed(["git", "status", "--porcelain"], cwd=cwd)
    if result.returncode != 0:
        return "无法读取 Git 工作区状态"
    if result.stdout.strip():
        return "工作区存在已暂存、未暂存或未跟踪内容"
    return None


def _requested_repo_paths(
    paths: list[str],
) -> tuple[list[PurePosixPath], None] | tuple[None, str]:
    if not paths:
        return None, "paths 不能为空"
    parsed: list[PurePosixPath] = []
    seen: set[str] = set()
    for value in paths:
        rel = safe_relative_path(value)
        if rel is None:
            return None, f"路径必须是安全、规范的仓库相对 POSIX 路径: {value!r}"
        if rel.as_posix() in seen:
            return None, f"路径重复: {value!r}"
        seen.add(rel.as_posix())
        parsed.append(rel)
    return parsed, None


def _validate_stage_path(root: str, rel: PurePosixPath) -> str | None:
    candidate = Path(root)
    for part in rel.parts[:-1]:
        candidate = candidate / part
        if candidate.is_symlink():
            return f"路径父目录不能是 symlink: {rel.as_posix()}"
        if candidate.exists() and not candidate.is_dir():
            return f"路径父组件不是目录: {rel.as_posix()}"
    candidate = candidate / rel.parts[-1]
    if candidate.is_symlink():
        return f"不能暂存 symlink: {rel.as_posix()}"
    if candidate.exists() and not candidate.is_file():
        return f"只能暂存普通文件或 tracked deletion: {rel.as_posix()}"
    if not candidate.exists():
        tracked = run_fixed(
            ["git", "ls-files", "--error-unmatch", "--", f":(literal){rel.as_posix()}"],
            cwd=root,
        )
        if tracked.returncode != 0:
            return f"不存在的路径不是 tracked deletion: {rel.as_posix()}"
    return None


def _staged_path_names(root: str) -> tuple[list[str], None] | tuple[None, str]:
    result = run_fixed(
        ["git", "diff", "--cached", "--name-only", "--no-renames", "-z"], cwd=root
    )
    if result.returncode != 0:
        return None, "无法读取 staged paths"
    return [name for name in result.stdout.split("\0") if name], None
