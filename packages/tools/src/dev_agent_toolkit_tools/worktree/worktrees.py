"""List, create and remove worktrees and copy verified untracked files."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, Field

from dev_agent_toolkit_tools.repository.git import (
    current_branch,
    require_clean_worktree,
    safe_relative_path,
    valid_local_branch,
)
from dev_agent_toolkit_tools.repository.paths import run_repo, validated_repo_path
from dev_agent_toolkit_tools.repository.policy import branch_errors
from dev_agent_toolkit_tools.repository.process import run_fixed

from .results import (
    CopyResult,
    CreateWorktreeResult,
    FileEntry,
    ListWorktreesResult,
    ManifestResult,
    RemoveWorktreeResult,
    Worktree,
)


class ManifestEntry(BaseModel):
    path: str = Field(description="仓库根目录相对 POSIX 路径")
    sha256: str = Field(
        pattern=r"^[0-9a-f]{64}$",
        description="源普通文件的 SHA-256 小写十六进制摘要，须来自 capture_untracked_file_manifest。",
    )
    size: int = Field(
        ge=0,
        description="源文件的字节数，须与 capture_untracked_file_manifest 结果一致。",
    )


def list_repository_worktrees(repo_path: str) -> ListWorktreesResult:
    """只读列出指定仓库的 worktree 路径、HEAD 和分支；不创建或移除 worktree。"""
    result, root, error = run_repo(
        repo_path, ["git", "worktree", "list", "--porcelain"]
    )
    if error:
        return {"ok": False, "worktrees": [], "error": error}
    entries: list[Worktree] = []
    current: Worktree | None = None
    for line in result.stdout.splitlines() + [""]:
        if not line:
            if current:
                entries.append(current)
                current = None
            continue
        key, _, value = line.partition(" ")
        if key == "worktree":
            current = Worktree(path=value)
        elif current is None:
            continue
        elif key == "HEAD":
            current["head"] = value
        elif key == "branch":
            current["branch"] = value.removeprefix("refs/heads/")
        elif key == "detached":
            current["detached"] = True
        elif key == "locked":
            current["locked"] = True
    if result.returncode:
        return {
            "ok": False,
            "repo_path": root,
            "worktrees": entries,
            "error": "git worktree list failed",
        }
    return {"ok": True, "repo_path": root, "worktrees": entries, "error": None}


def _absolute_new_path(path: str) -> tuple[str, None] | tuple[None, str]:
    requested = Path(path).expanduser()
    if not requested.is_absolute() or ".." in requested.parts:
        return None, "路径必须是绝对路径且不能包含 '..' 路径段"
    try:
        parent = requested.parent.resolve(strict=True)
    except (OSError, RuntimeError):
        return None, "目标父目录不存在或无法解析"
    return str(parent / requested.name), None


def _same_git_common_dir(source: str, target: str) -> bool:
    args = ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"]
    left = run_fixed(args, cwd=source)
    right = run_fixed(args, cwd=target)
    return (
        left.returncode == 0
        and right.returncode == 0
        and left.stdout.strip() == right.stdout.strip()
    )


def _sha256(path: Path) -> tuple[str | None, int | None, str | None]:
    try:
        with path.open("rb") as stream:
            digest = hashlib.sha256()
            size = 0
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
                size += len(chunk)
        return digest.hexdigest(), size, None
    except OSError:
        return None, None, "文件无法读取"


def remove_repository_worktree(
    repo_path: str, target_worktree_path: str, branch_name: str
) -> RemoveWorktreeResult:
    """仅在用户明确要求移除指定本地 worktree 并授权后执行 `git worktree remove <path>`。要求路径属于同仓库、检出 branch_name、工作区干净；副作用：删除该 worktree 目录。不会删除本地分支或远端分支，也不使用 --force。需满足适用的宿主写入审批要求。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "error": error}
    requested = Path(target_worktree_path).expanduser()
    if not requested.is_absolute() or ".." in requested.parts:
        return {"ok": False, "error": "target_worktree_path 必须是绝对路径且不含 '..'"}
    try:
        target = requested.resolve(strict=True)
    except (OSError, RuntimeError):
        return {"ok": False, "error": "目标 worktree 不存在或无法解析"}
    if target == Path(root):
        return {"ok": False, "error": "拒绝移除 repo_path 本身"}
    target_root, error = validated_repo_path(str(target))
    if target_root is None or not _same_git_common_dir(root, target_root):
        return {"ok": False, "error": error or "目标不是同一 Git 仓库的 worktree"}
    if current_branch(target_root) != branch_name:
        return {"ok": False, "error": "目标当前分支与 branch_name 不符"}
    clean = require_clean_worktree(target_root)
    if clean:
        return {"ok": False, "error": clean}
    result = run_fixed(["git", "worktree", "remove", str(target)], cwd=root)
    return {
        "ok": result.returncode == 0,
        "repo_path": root,
        "target_worktree_path": str(target),
        "branch_name": branch_name,
        "error": None
        if result.returncode == 0
        else "git worktree remove 失败；未使用 --force",
    }


def _new_worktree_branch_error(
    root: str, branch_name: str, base_branch: str
) -> str | None:
    """新 worktree 必须从已存在的本地基线创建全新需求分支。"""
    if branch_name in {"main", "master"} or branch_errors(branch_name):
        return "branch_name 未通过项目分支策略"
    error = valid_local_branch(root, branch_name)
    if error is not None:
        return error
    error = valid_local_branch(root, base_branch)
    if error is not None:
        return f"base_branch 无效: {error}"
    base_exists = run_fixed(
        ["git", "show-ref", "--verify", f"refs/heads/{base_branch}"], cwd=root
    )
    branch_exists = run_fixed(
        ["git", "show-ref", "--verify", f"refs/heads/{branch_name}"], cwd=root
    )
    if base_exists.returncode != 0:
        return "base_branch 必须是已核验的本地分支"
    if branch_exists.returncode == 0:
        return "branch_name 已存在；不复用未核实的旧基点"
    return None


def create_repository_worktree(
    repo_path: str, target_worktree_path: str, branch_name: str, base_branch: str
) -> CreateWorktreeResult:
    """在授权后执行 `git worktree add <target> -b <branch> <base>`。会新增本地分支和目录；不执行同步、复制未跟踪文件或需求编辑。需满足适用的宿主写入审批要求。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "error": error}
    error = _new_worktree_branch_error(root, branch_name, base_branch)
    if error:
        return {"ok": False, "error": error}
    target, error = _absolute_new_path(target_worktree_path)
    if target is None:
        assert error is not None
        return {"ok": False, "error": error}
    if Path(target).exists():
        return {"ok": False, "error": "target_worktree_path 已存在，拒绝复用或覆盖"}
    if target == root or Path(target).is_relative_to(root):
        return {"ok": False, "error": "worktree 目标不能位于源仓库目录内"}
    worktrees = run_fixed(["git", "worktree", "list", "--porcelain"], cwd=root)
    branch_ref = f"refs/heads/{branch_name}"
    if worktrees.returncode != 0:
        return {"ok": False, "error": "无法核验当前 worktree 拓扑"}
    if any(line == f"branch {branch_ref}" for line in worktrees.stdout.splitlines()):
        return {"ok": False, "error": "该分支已被其他 worktree 检出"}
    result = run_fixed(
        ["git", "worktree", "add", target, "-b", branch_name, base_branch], cwd=root
    )
    return {
        "ok": result.returncode == 0,
        "repo_path": root,
        "target_worktree_path": target,
        "branch_name": branch_name,
        "base_branch": base_branch,
        "error": None
        if result.returncode == 0
        else "git worktree add 失败；不删除或回滚用户已有路径",
    }


def _has_symlink_parent(root: Path, relative_path: PurePosixPath) -> bool:
    cursor = root
    for part in relative_path.parts[:-1]:
        cursor = cursor / part
        if cursor.is_symlink():
            return True
    return False


def capture_untracked_file_manifest(repo_path: str) -> ManifestResult:
    """只读生成未被忽略的未跟踪普通文件清单，含相对 POSIX 路径、SHA-256 和字节数；不保存文件或搬动内容。拒绝符号链接和特殊文件。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "entries": [], "error": error}
    result = run_fixed(
        ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"], cwd=root
    )
    if result.returncode != 0:
        return {"ok": False, "entries": [], "error": "git status failed"}
    entries: list[FileEntry] = []
    unsupported: list[str] = []
    for record in result.stdout.split("\0"):
        if not record.startswith("?? "):
            continue
        rel = safe_relative_path(record[3:])
        if rel is None:
            unsupported.append(record[3:])
            continue
        path = Path(root).joinpath(*rel.parts)
        try:
            if not path.is_file() or path.is_symlink():
                unsupported.append(rel.as_posix())
                continue
        except OSError:
            unsupported.append(rel.as_posix())
            continue
        digest, size, hash_error = _sha256(path)
        if hash_error or digest is None or size is None:
            unsupported.append(rel.as_posix())
            continue
        entries.append(FileEntry(path=rel.as_posix(), sha256=digest, size=size))
    return {
        "ok": not unsupported,
        "repo_path": root,
        "entries": entries,
        "unsupported_paths": unsupported,
        "note": "Git status excludes ignored files; ignored files are not included.",
    }


def _untracked_source_status_error(source: str, entry: ManifestEntry) -> str | None:
    """复制前重新读取 Git 状态；清单中的文件仍须未跟踪且未被忽略。"""
    ignored = run_fixed(
        ["git", "check-ignore", "--no-index", "--quiet", "--", entry.path], cwd=source
    )
    if ignored.returncode == 0:
        return f"路径现在被忽略，拒绝复制: {entry.path}"
    tracked = run_fixed(
        ["git", "ls-files", "--error-unmatch", "--", entry.path], cwd=source
    )
    if tracked.returncode == 0:
        return f"路径已跟踪，拒绝复制: {entry.path}"
    current = run_fixed(
        [
            "git",
            "status",
            "--porcelain=v1",
            "-z",
            "--untracked-files=all",
            "--",
            entry.path,
        ],
        cwd=source,
    )
    if current.returncode != 0 or current.stdout.split("\0")[0] != f"?? {entry.path}":
        return f"路径当前不是 Git 未跟踪文件: {entry.path}"
    return None


def _manifest_sources(
    source: str, manifest: list[ManifestEntry]
) -> tuple[list[tuple[PurePosixPath, Path, ManifestEntry]], str | None]:
    """完整核验清单后才允许开始复制，防止后续无效项造成部分写入。"""
    validated: list[tuple[PurePosixPath, Path, ManifestEntry]] = []
    seen: set[str] = set()
    for entry in manifest:
        relative = safe_relative_path(entry.path)
        if relative is None or entry.path in seen:
            return [], f"manifest 路径无效或重复: {entry.path!r}"
        seen.add(entry.path)
        source_file = Path(source).joinpath(*relative.parts)
        if _has_symlink_parent(Path(source), relative):
            return [], f"源路径包含 symlink 目录: {entry.path}"
        if source_file.is_symlink() or not source_file.is_file():
            return [], f"源文件已不存在、不是普通文件或为 symlink: {entry.path}"
        digest, size, error = _sha256(source_file)
        if error or digest != entry.sha256 or size != entry.size:
            return [], f"源文件指纹与清单不一致: {entry.path}"
        error = _untracked_source_status_error(source, entry)
        if error:
            return [], error
        validated.append((relative, source_file, entry))
    return validated, None


def _copy_manifest_entry(
    target: Path, rel: PurePosixPath, source_file: Path, entry: ManifestEntry
) -> None:
    """独占创建目标文件，并在计入 copied 列表前回读其大小和指纹。"""
    destination = target.joinpath(*rel.parts)
    cursor = target
    for part in rel.parts[:-1]:
        cursor = cursor / part
        if cursor.exists() and (cursor.is_symlink() or not cursor.is_dir()):
            raise ValueError(f"目标路径父组件冲突: {rel.as_posix()}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() or destination.is_symlink():
        raise ValueError(f"目标路径已存在，拒绝覆盖: {rel.as_posix()}")
    with source_file.open("rb") as src, destination.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    digest, size, hash_error = _sha256(destination)
    if hash_error or digest != entry.sha256 or size != entry.size:
        raise ValueError(f"目标复制后指纹不匹配: {rel.as_posix()}")


def copy_untracked_files_to_worktree(
    repo_path: str, target_worktree_path: str, manifest: list[ManifestEntry]
) -> CopyResult:
    """在授权后按先前清单复制未跟踪文件到同仓库 worktree。只复制 SHA-256/size 完全匹配的普通文件；拒绝覆盖、路径穿越、symlink 及目标不是同一仓库 worktree。需满足适用的宿主写入审批要求。"""
    source, error = validated_repo_path(repo_path)
    if source is None:
        assert error is not None
        return {"ok": False, "copied": [], "error": error}
    target_requested = Path(target_worktree_path).expanduser()
    if not target_requested.is_absolute() or ".." in target_requested.parts:
        return {
            "ok": False,
            "copied": [],
            "error": "target_worktree_path 必须为绝对路径且不能包含 '..'",
        }
    try:
        target = target_requested.resolve(strict=True)
    except (OSError, RuntimeError):
        return {"ok": False, "copied": [], "error": "目标 worktree 不存在或无法解析"}
    target_root, error = validated_repo_path(str(target))
    if target_root is None or not _same_git_common_dir(source, target_root):
        return {
            "ok": False,
            "copied": [],
            "error": error or "目标不属于同一 Git 仓库的 worktree",
        }
    if not manifest:
        return {"ok": False, "copied": [], "error": "manifest 不能为空"}
    validated, manifest_error = _manifest_sources(source, manifest)
    if manifest_error:
        return {"ok": False, "copied": [], "error": manifest_error}
    copied: list[str] = []
    try:
        for rel, source_file, entry in validated:
            _copy_manifest_entry(target, rel, source_file, entry)
            copied.append(rel.as_posix())
    except (OSError, ValueError) as exc:
        return {"ok": False, "copied": copied, "error": str(exc)}
    return {
        "ok": True,
        "copied": copied,
        "target_worktree_path": str(target),
        "staged": False,
    }
