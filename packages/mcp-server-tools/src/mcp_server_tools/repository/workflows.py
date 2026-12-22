"""Workflow use cases, scoped to explicit repository paths."""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Literal

from pydantic import TypeAdapter, ValidationError

from .git import (
    _requested_repo_paths,
    _staged_path_names,
    _validate_stage_path,
    current_branch,
    valid_local_branch,
    valid_remote_branch,
)
from .github_cli import (
    _gh_current_login,
    _gh_object,
    _gh_required_checks,
    _read_draft_title,
    _read_markdown_body,
    _resolve_repo,
    _temporary_body_file,
)
from .paths import validated_repo_path
from .policy import REPO_PATTERN
from .process import run_fixed
from .results import (
    AuditRepositoryResult,
    BranchResult,
    CommitResult,
    CreateIssueResult,
    CreatePullResult,
    GitHubRepository,
    HooksResult,
    Issue,
    Label,
    LabelsResult,
    MergeDetails,
    MergePullResult,
    PullRequest,
    PushForkResult,
    PushIssueResult,
    RequiredCheck,
    StageResult,
    UpstreamResult,
)
from .staged_commit import (
    CommitSnapshot,
    StagedDiffError,
    commit_snapshot,
    read_staged_diff,
)
from .validation import check_commit_message


def audit_repository_state(repo_path: str) -> AuditRepositoryResult:
    """只读审计指定仓库的根路径、当前分支、工作区状态、remote 名称及 GitHub Fork/default branch 信息。

    固定读取：git rev-parse、git status --short --branch、git remote、git branch --show-current、
    gh repo view --json parent,defaultBranchRef,nameWithOwner。Remote URL 不输出，避免意外泄露嵌入凭据。
    """
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "error": error}
    status = run_fixed(
        ["git", "status", "--short", "--branch", "--untracked-files=all"], cwd=root
    )
    remotes = run_fixed(["git", "remote"], cwd=root)
    branch = current_branch(root)
    gh = run_fixed(
        ["gh", "repo", "view", "--json", "nameWithOwner,parent,defaultBranchRef"],
        cwd=root,
    )
    gh_info: GitHubRepository | None = None
    gh_error = None
    if gh.returncode == 0:
        try:
            gh_info = TypeAdapter(GitHubRepository).validate_json(gh.stdout)
        except ValidationError:
            gh_error = "gh repo view returned invalid repository data"
    else:
        gh_error = f"gh repo view unavailable or failed (exit {gh.returncode})"
    return {
        "ok": status.returncode == 0 and remotes.returncode == 0,
        "repo_path": root,
        "current_branch": branch,
        "status_lines": status.stdout.splitlines() if status.returncode == 0 else [],
        "remotes": remotes.stdout.splitlines() if remotes.returncode == 0 else [],
        "github": gh_info,
        "github_error": gh_error,
        "errors": [
            message
            for message in (
                None if status.returncode == 0 else "git status failed",
                None if remotes.returncode == 0 else "git remote failed",
            )
            if message
        ],
    }


def switch_repository_branch(repo_path: str, branch_name: str) -> BranchResult:
    """在授权后切换指定仓库的本地分支。副作用：改变该 worktree 当前检出的分支；拒绝不安全或不存在的目标。需满足适用的宿主写入审批要求。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "error": error}
    error = valid_local_branch(root, branch_name)
    if error:
        return {"ok": False, "error": error}
    exists = run_fixed(
        ["git", "show-ref", "--verify", f"refs/heads/{branch_name}"], cwd=root
    )
    if exists.returncode != 0:
        return {
            "ok": False,
            "error": "本地目标分支不存在；不自动创建或追踪 remote 分支",
        }
    status = run_fixed(
        ["git", "status", "--porcelain", "--untracked-files=all"], cwd=root
    )
    if status.returncode != 0 or any(
        not line.startswith("?? ") for line in status.stdout.splitlines()
    ):
        return {"ok": False, "error": "存在已跟踪的暂存或未暂存更改，切换已拒绝"}
    result = run_fixed(["git", "switch", "--", branch_name], cwd=root)
    return {
        "ok": result.returncode == 0,
        "repo_path": root,
        "branch_name": branch_name,
        "error": None
        if result.returncode == 0
        else "git switch failed; existing user data was not intentionally discarded",
    }


def pull_origin_branch_fast_forward(repo_path: str, branch_name: str) -> BranchResult:
    """在授权后将当前同名本地分支以 `git pull --ff-only origin <branch>` 快进同步。要求跟踪更改干净且当前分支匹配。需满足适用的宿主写入审批要求。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "error": error}
    if not valid_remote_branch(branch_name):
        return {"ok": False, "error": "branch_name 格式无效"}
    if current_branch(root) != branch_name:
        return {"ok": False, "error": "当前分支必须与 branch_name 完全一致"}
    status = run_fixed(
        ["git", "status", "--porcelain", "--untracked-files=all"], cwd=root
    )
    if status.returncode != 0 or any(
        not line.startswith("?? ") for line in status.stdout.splitlines()
    ):
        return {"ok": False, "error": "存在已跟踪的暂存或未暂存更改，pull 已拒绝"}
    result = run_fixed(["git", "pull", "--ff-only", "origin", branch_name], cwd=root)
    return {
        "ok": result.returncode == 0,
        "repo_path": root,
        "branch_name": branch_name,
        "error": None
        if result.returncode == 0
        else "git pull --ff-only 失败；未执行非快进替代操作",
    }


def fetch_upstream_branch(repo_path: str, branch_name: str) -> UpstreamResult:
    """在授权后执行固定的 `git fetch upstream <branch>` 更新 remote-tracking 信息。需满足适用的宿主写入审批要求；不合并、不推送。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "error": error}
    if not valid_remote_branch(branch_name):
        return {"ok": False, "error": "branch_name 格式无效"}
    remote = run_fixed(["git", "remote"], cwd=root)
    if remote.returncode != 0 or "upstream" not in remote.stdout.splitlines():
        return {"ok": False, "error": "未配置 upstream remote；不自动添加 remote"}
    result = run_fixed(["git", "fetch", "upstream", branch_name], cwd=root)
    return {
        "ok": result.returncode == 0,
        "repo_path": root,
        "remote": "upstream",
        "branch_name": branch_name,
        "error": None if result.returncode == 0 else "git fetch upstream 失败",
    }


def merge_upstream_branch_fast_forward(
    repo_path: str, branch_name: str
) -> BranchResult:
    """在授权后将 upstream/<branch> 以 `git merge --ff-only` 合入当前同名本地分支。副作用：更新本地分支和工作区；不创建 merge commit。需满足适用的宿主写入审批要求。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "error": error}
    if not valid_remote_branch(branch_name):
        return {"ok": False, "error": "branch_name 格式无效"}
    if current_branch(root) != branch_name:
        return {"ok": False, "error": "当前分支必须与 branch_name 完全一致"}
    status = run_fixed(
        ["git", "status", "--porcelain", "--untracked-files=all"], cwd=root
    )
    if status.returncode != 0 or status.stdout.strip():
        return {"ok": False, "error": "工作区必须完全干净才能合并 upstream"}
    remote = run_fixed(["git", "remote"], cwd=root)
    if remote.returncode != 0 or "upstream" not in remote.stdout.splitlines():
        return {"ok": False, "error": "未配置 upstream remote；不自动添加 remote"}
    fetched = run_fixed(
        ["git", "show-ref", "--verify", f"refs/remotes/upstream/{branch_name}"],
        cwd=root,
    )
    if fetched.returncode != 0:
        return {"ok": False, "error": "upstream ref 不存在；请先单独 fetch"}
    result = run_fixed(
        ["git", "merge", "--ff-only", f"upstream/{branch_name}"], cwd=root
    )
    return {
        "ok": result.returncode == 0,
        "repo_path": root,
        "branch_name": branch_name,
        "error": None
        if result.returncode == 0
        else "git merge --ff-only 失败；保留现场",
    }


def configure_project_hooks_path(repo_path: str) -> HooksResult:
    """在授权后固定设置 `git config --local core.hooksPath .githooks`。要求 `.githooks/pre-commit` 和 `commit-msg` 已存在；不复制脚本、不安装远端 Hook。会修改仓库本地 Git 配置。需满足适用的宿主写入审批要求。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "error": error}
    hook_dir = Path(root) / ".githooks"
    required = [hook_dir / "pre-commit", hook_dir / "commit-msg"]
    missing = [str(path.relative_to(root)) for path in required if not path.is_file()]
    if missing:
        return {"ok": False, "error": f"缺少 Hook wrapper: {', '.join(missing)}"}
    current = run_fixed(
        ["git", "config", "--local", "--get", "core.hooksPath"], cwd=root
    )
    if current.returncode == 0 and current.stdout.strip() not in {".githooks", ""}:
        return {
            "ok": False,
            "error": f"当前 core.hooksPath={current.stdout.strip()!r}；拒绝覆盖既有设置",
        }
    result = run_fixed(
        ["git", "config", "--local", "core.hooksPath", ".githooks"], cwd=root
    )
    return {
        "ok": result.returncode == 0,
        "repo_path": root,
        "core.hooksPath": ".githooks",
        "error": None if result.returncode == 0 else "git config failed",
    }


def stage_repository_paths(repo_path: str, paths: list[str]) -> StageResult:
    """在用户明确授权且满足适用的宿主写入审批要求后，只将显式列出的普通仓库相对文件路径加入 Git index。允许精确的 tracked deletion；拒绝绝对路径、穿越、symlink、目录、重复路径及已有 staged changes。写入后核验 staged path 集合与请求完全相同；不 stage 清单外内容。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "staged_paths": [], "error": error}
    parsed, error = _requested_repo_paths(paths)
    if parsed is None:
        assert error is not None
        return {"ok": False, "staged_paths": [], "error": error}
    before, error = _staged_path_names(root)
    if before is None:
        assert error is not None
        return {"ok": False, "staged_paths": [], "error": error}
    if before:
        return {
            "ok": False,
            "staged_paths": before,
            "error": "index 已有 staged changes；先由用户决定如何处理",
        }
    for rel in parsed:
        error = _validate_stage_path(root, rel)
        if error:
            return {"ok": False, "staged_paths": [], "error": error}
    # 大清单通过标准输入传递，保留逐路径的字面量匹配和一次性暂存。
    added = run_fixed(
        ["git", "add", "--pathspec-from-file=-", "--pathspec-file-nul"],
        cwd=root,
        input_text="".join(f":(literal){rel.as_posix()}\0" for rel in parsed),
    )
    staged, read_error = _staged_path_names(root)
    expected = {rel.as_posix() for rel in parsed}
    actual = set(staged or [])
    if added.returncode != 0 or read_error or actual != expected:
        return {
            "ok": False,
            "staged_paths": staged or [],
            "error": read_error or "git add 失败或 staged paths 与显式请求不一致",
        }
    return {"ok": True, "repo_path": root, "staged_paths": sorted(actual)}


def commit_repository_changes(
    repo_path: str,
    message: str,
    expected_paths: list[str] | None = None,
    expected_snapshot: CommitSnapshot | None = None,
) -> CommitResult:
    """在用户明确授权且满足适用的宿主写入审批要求后提交已暂存内容。要求 staged paths 与 expected_paths 完全相等、提交信息通过既有策略、`git diff --cached --check` 通过。运行固定 `git commit -m <message>`，不使用绕过 Hook 的参数；返回提交 OID、实际消息、提交路径及提交后的工作区状态。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "error": error}
    if expected_paths is None and expected_snapshot is None:
        return {
            "ok": False,
            "error": "必须提供已审阅的 expected_paths 或 expected_snapshot",
        }
    staged, error = _staged_path_names(root)
    if staged is None:
        assert error is not None
        return {"ok": False, "error": error}
    expected, error = _requested_repo_paths(
        staged if expected_paths is None else expected_paths
    )
    if expected is None:
        assert error is not None
        return {"ok": False, "error": error}
    wanted = {rel.as_posix() for rel in expected}
    actual = set(staged)
    if actual != wanted:
        return {
            "ok": False,
            "staged_paths": sorted(actual),
            "error": "staged paths 与 expected_paths 不完全一致；未提交",
        }
    message_check = check_commit_message(message)
    if not message_check["passed"]:
        return {
            "ok": False,
            "error": "提交信息未通过既有策略",
            "message_check": message_check,
        }
    whitespace = run_fixed(["git", "diff", "--cached", "--check"], cwd=root)
    if whitespace.returncode != 0:
        return {
            "ok": False,
            "error": "git diff --cached --check 未通过",
            "diagnostics": whitespace.stdout.splitlines(),
        }
    if expected_snapshot is not None:
        try:
            snapshot = asyncio.run(read_staged_diff(root))
            actual_snapshot = commit_snapshot(root, snapshot.sha256)
        except (StagedDiffError, OSError, UnicodeError):
            return {"ok": False, "error_code": "commit_snapshot_unavailable"}
        # The fingerprint binds the raw path records as well as patch bytes.
        if actual_snapshot != expected_snapshot or set(snapshot.paths) != wanted:
            return {"ok": False, "error_code": "commit_snapshot_changed"}
    committed = run_fixed(["git", "commit", "-m", message], cwd=root)
    if committed.returncode != 0:
        return {
            "ok": False,
            "error": f"git commit failed (exit {committed.returncode}); no hook bypass was attempted",
        }
    oid = run_fixed(["git", "rev-parse", "--verify", "HEAD"], cwd=root)
    actual_message = run_fixed(["git", "log", "-1", "--format=%B"], cwd=root)
    commit_paths = run_fixed(
        [
            "git",
            "diff-tree",
            "--root",
            "--no-commit-id",
            "--name-only",
            "--no-renames",
            "-r",
            "-z",
            "HEAD",
        ],
        cwd=root,
    )
    status = run_fixed(
        ["git", "status", "--short", "--branch", "--untracked-files=all"], cwd=root
    )
    if any(
        result.returncode != 0 for result in (oid, actual_message, commit_paths, status)
    ):
        return {
            "ok": False,
            "committed": True,
            "error": "提交已成功，但提交元数据或后续工作区状态无法完整回读",
        }
    return {
        "ok": True,
        "committed": True,
        "commit_oid": oid.stdout.strip(),
        "message": actual_message.stdout.rstrip("\n"),
        "paths": sorted(path for path in commit_paths.stdout.split("\0") if path),
        "status": status.stdout.splitlines(),
    }


def list_github_issue_labels(repo_path: str, repo: str | None = None) -> LabelsResult:
    """只读列出指定 GitHub 仓库现有 Issue labels，供 Issue 创建前复用仓库标签。最多读取 gh label list 的 100 个结果。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "labels": [], "error": error}
    resolved, error = _resolve_repo(repo, cwd=root)
    if resolved is None:
        assert error is not None
        return {"ok": False, "labels": [], "error": error}
    result = run_fixed(
        [
            "gh",
            "label",
            "list",
            "--repo",
            resolved,
            "--limit",
            "100",
            "--json",
            "name,description,color",
        ],
        cwd=root,
    )
    if result.returncode != 0:
        return {
            "ok": False,
            "repo": resolved,
            "labels": [],
            "error": f"gh label list failed (exit {result.returncode})",
        }
    try:
        labels = json.loads(result.stdout)
    except json.JSONDecodeError:
        return {
            "ok": False,
            "repo": resolved,
            "labels": [],
            "error": "gh label list returned invalid JSON",
        }
    if not isinstance(labels, list):
        return {
            "ok": False,
            "repo": resolved,
            "labels": [],
            "error": "gh label list returned a non-list",
        }
    try:
        parsed = TypeAdapter(list[Label]).validate_python(labels)
    except ValidationError:
        return {
            "ok": False,
            "repo": resolved,
            "labels": [],
            "error": "gh label list returned invalid labels",
        }
    return {"ok": True, "repo": resolved, "labels": parsed, "limit": 100}


def _issue_label_error(root: str, repo: str, labels: list[str]) -> str | None:
    """只接受仓库实际返回的标签，不在标签列表读取失败时猜测。"""
    label_result = run_fixed(
        ["gh", "label", "list", "--repo", repo, "--limit", "100", "--json", "name"],
        cwd=root,
    )
    if label_result.returncode != 0:
        return "无法读取仓库 labels；为避免猜标签而停止"
    try:
        available = {
            item["name"]
            for item in json.loads(label_result.stdout)
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        }
    except (json.JSONDecodeError, TypeError):
        return "仓库 labels 响应无效"
    missing = [label for label in labels if label not in available]
    if missing:
        return f"指定 label 不存在或不在前 100 项中: {missing!r}"
    return None


def create_github_issue(
    repo_path: str, repo: str, title_file: str, body_file: str, labels: list[str]
) -> CreateIssueResult:
    """读取已审阅的 title_file 和 body_file，创建并回读 GitHub Issue。需明确授权与适用宿主审批。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "created": False, "error": error}
    if not REPO_PATTERN.fullmatch(repo):
        return {"ok": False, "created": False, "error": "repo 必须为 owner/repo"}
    if not labels or any(not label.strip() for label in labels):
        return {
            "ok": False,
            "created": False,
            "error": "至少需要一个非空 label",
        }
    try:
        title = _read_draft_title(title_file)
        body = _read_markdown_body(body_file)
    except ValueError as exc:
        return {"ok": False, "created": False, "error": str(exc)}
    label_error = _issue_label_error(root, repo, labels)
    if label_error:
        return {"ok": False, "created": False, "error": label_error}
    login, error = _gh_current_login(root)
    if login is None:
        assert error is not None
        return {"ok": False, "created": False, "error": error}
    temporary, upload_file = _temporary_body_file(body)
    try:
        args = [
            "gh",
            "issue",
            "create",
            "--repo",
            repo,
            "--title",
            title,
            "--body-file",
            upload_file,
            "--assignee",
            "@me",
        ]
        for label in labels:
            args.extend(["--label", label])
        created = run_fixed(args, cwd=root)
        if created.returncode != 0:
            return {
                "ok": False,
                "created": False,
                "error": f"gh issue create failed (exit {created.returncode})",
            }
    finally:
        temporary.cleanup()
    match = re.search(r"/issues/(\d+)\s*$", created.stdout.strip())
    if not match:
        return {
            "ok": False,
            "created": True,
            "error": "Issue 创建命令返回成功，但无法解析 Issue URL；请人工回读，不要重复创建",
        }
    number = int(match.group(1))
    details, error = _gh_object(
        [
            "gh",
            "issue",
            "view",
            str(number),
            "--repo",
            repo,
            "--json",
            "number,title,state,labels,assignees",
        ],
        root,
    )
    if error:
        return {"ok": False, "created": True, "issue_number": number, "error": error}
    try:
        issue = TypeAdapter(Issue).validate_python(details)
    except ValidationError:
        return {
            "ok": False,
            "created": True,
            "issue_number": number,
            "error": "Issue 已创建，回读字段不完整或格式无效",
        }
    label_names = {item["name"] for item in issue["labels"]}
    assignees = {item["login"] for item in issue["assignees"]}
    verified = (
        issue["state"] == "OPEN"
        and set(labels).issubset(label_names)
        and login in assignees
    )
    return {
        "ok": verified,
        "created": True,
        "repo": repo,
        "issue": issue,
        "error": None
        if verified
        else "Issue 已创建，但开放状态、labels 或 @me assignee 回读校验失败",
    }


def push_issue_branch_to_origin(
    repo_path: str, repo: str, branch_name: str, issue_number: int
) -> PushIssueResult:
    """在明确推送授权后执行固定的 `git push origin <branch_name>`。要求当前本地分支匹配、工作区干净，且指定 GitHub Issue 开放、带 label 并指派给当前 gh 用户。副作用：向 origin 更新该分支；不强推。需满足适用的宿主写入审批要求。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "error": error}
    if (
        not REPO_PATTERN.fullmatch(repo)
        or issue_number <= 0
        or not valid_remote_branch(branch_name)
    ):
        return {"ok": False, "error": "repo/issue_number/branch_name 参数无效"}
    if branch_name in {"main", "master"} or current_branch(root) != branch_name:
        return {"ok": False, "error": "只允许推送当前检出的非主分支"}
    status = run_fixed(
        ["git", "status", "--porcelain", "--untracked-files=all"], cwd=root
    )
    if status.returncode != 0 or status.stdout.strip():
        return {"ok": False, "error": "工作区必须完全干净才能推送"}
    issue, error = _gh_object(
        [
            "gh",
            "issue",
            "view",
            str(issue_number),
            "--repo",
            repo,
            "--json",
            "number,state,labels,assignees",
        ],
        root,
    )
    if error:
        return {"ok": False, "error": error}
    login, error = _gh_current_login(root)
    if login is None:
        assert error is not None
        return {"ok": False, "error": error}
    labels = issue.get("labels") or []
    assignees = issue.get("assignees") or []
    if (
        issue.get("state") != "OPEN"
        or not labels
        or login
        not in {item.get("login") for item in assignees if isinstance(item, dict)}
    ):
        return {
            "ok": False,
            "error": "Issue 必须开放、具备至少一个 label 并指派给当前 gh 用户",
        }
    result = run_fixed(["git", "push", "origin", branch_name], cwd=root)
    return {
        "ok": result.returncode == 0,
        "repo_path": root,
        "repo": repo,
        "branch_name": branch_name,
        "issue_number": issue_number,
        "error": None
        if result.returncode == 0
        else "git push origin failed; no force push was attempted",
    }


def _created_pr_matches(
    details: PullRequest,
    login: str,
    base_branch: str,
    head_branch: str,
    ref_pattern: re.Pattern[str],
) -> bool:
    """回读必须同时保留开放状态、指定分支、受派人和 Issue 关闭关联。"""
    assignees = {
        item.get("login")
        for item in details.get("assignees", [])
        if isinstance(item, dict)
    }
    verified = (
        details.get("state") == "OPEN"
        and details.get("baseRefName") == base_branch
        and details.get("headRefName") == head_branch
        and login in assignees
        and ref_pattern.search(details.get("body") or "") is not None
    )
    return verified


def _pr_reference_policy(
    base_branch: str, head_branch: str, body: str, issue_number: int
) -> tuple[re.Pattern[str] | None, str | None]:
    """校验两个不同的远端分支名，并编译用于创建后回读的关闭 Issue 关联。"""
    if (
        not valid_remote_branch(base_branch)
        or not valid_remote_branch(head_branch)
        or base_branch == head_branch
    ):
        return None, "base_branch/head_branch 无效或相同"
    pattern = re.compile(
        rf"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#\s*{issue_number}\b",
        re.IGNORECASE,
    )
    if not pattern.search(body):
        return None, f"PR body 必须包含 Closes/Fixes/Resolves #{issue_number}"
    return pattern, None


def create_github_pull_request(
    repo_path: str,
    repo: str,
    title_file: str,
    body_file: str,
    base_branch: str,
    head_branch: str,
    issue_number: int,
) -> CreatePullResult:
    """读取已审阅的 title_file 和 body_file，创建并回读关联 PR。需明确授权与适用宿主审批。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "created": False, "error": error}
    if not REPO_PATTERN.fullmatch(repo) or issue_number <= 0:
        return {
            "ok": False,
            "created": False,
            "error": "repo/issue_number 参数无效",
        }
    try:
        title = _read_draft_title(title_file)
        body = _read_markdown_body(body_file)
    except ValueError as exc:
        return {"ok": False, "created": False, "error": str(exc)}
    ref_pattern, reference_error = _pr_reference_policy(
        base_branch, head_branch, body, issue_number
    )
    if reference_error:
        return {"ok": False, "created": False, "error": reference_error}
    assert ref_pattern is not None
    issue, error = _gh_object(
        [
            "gh",
            "issue",
            "view",
            str(issue_number),
            "--repo",
            repo,
            "--json",
            "number,state",
        ],
        root,
    )
    if error or issue.get("state") != "OPEN":
        return {
            "ok": False,
            "created": False,
            "error": error or "Issue 必须处于 OPEN 状态",
        }
    exists = run_fixed(
        ["git", "show-ref", "--verify", f"refs/heads/{head_branch}"], cwd=root
    )
    if exists.returncode != 0:
        return {
            "ok": False,
            "created": False,
            "error": "本地 head_branch 不存在；先完成本地验证和推送",
        }
    login, error = _gh_current_login(root)
    if login is None:
        assert error is not None
        return {"ok": False, "created": False, "error": error}
    temporary, upload_file = _temporary_body_file(body)
    try:
        created = run_fixed(
            [
                "gh",
                "pr",
                "create",
                "--repo",
                repo,
                "--title",
                title,
                "--body-file",
                upload_file,
                "--base",
                base_branch,
                "--head",
                head_branch,
                "--assignee",
                "@me",
            ],
            cwd=root,
        )
        if created.returncode != 0:
            return {
                "ok": False,
                "created": False,
                "error": f"gh pr create failed (exit {created.returncode})",
            }
    finally:
        temporary.cleanup()
    match = re.search(r"/pull/(\d+)\s*$", created.stdout.strip())
    if not match:
        return {
            "ok": False,
            "created": True,
            "error": "PR 创建命令返回成功，但无法解析 PR URL；请人工回读，不要重复创建",
        }
    number = int(match.group(1))
    details, error = _gh_object(
        [
            "gh",
            "pr",
            "view",
            str(number),
            "--repo",
            repo,
            "--json",
            "number,title,state,baseRefName,headRefName,body,assignees",
        ],
        root,
    )
    if error:
        return {"ok": False, "created": True, "pr_number": number, "error": error}
    try:
        pull_request = TypeAdapter(PullRequest).validate_python(details)
    except ValidationError:
        return {
            "ok": False,
            "created": True,
            "pr_number": number,
            "error": "PR 已创建，回读字段不完整或格式无效",
        }
    verified = _created_pr_matches(
        pull_request, login, base_branch, head_branch, ref_pattern
    )
    return {
        "ok": verified,
        "created": True,
        "repo": repo,
        "pull_request": pull_request,
        "error": None
        if verified
        else "PR 已创建，但 state/base/head/Issue 关联/assignee 回读校验失败",
    }


def merge_github_pull_request(
    repo_path: str,
    repo: str,
    pr_number: int,
    merge_method: Literal["squash", "merge", "rebase"],
) -> MergePullResult:
    """在明确授权合并后运行固定 `gh pr merge <number> --<merge_method>`，先核验 PR OPEN/MERGEABLE，必需检查须全部通过或确认未配置。base 为 main 时只允许 squash，不使用 --admin、--auto、--delete-branch。远端合并并关闭 PR 后返回合并前的 `pre_merge_head_oid`，供后续本地分支清理核验。需满足适用的宿主写入审批要求。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "error": error}
    if not REPO_PATTERN.fullmatch(repo) or pr_number <= 0:
        return {"ok": False, "error": "repo/pr_number 参数无效"}
    pr, error = _gh_object(
        [
            "gh",
            "pr",
            "view",
            str(pr_number),
            "--repo",
            repo,
            "--json",
            "number,state,baseRefName,headRefName,mergeable,reviewDecision,headRefOid",
        ],
        root,
    )
    if error:
        return {"ok": False, "error": error}
    if pr.get("state") != "OPEN" or pr.get("mergeable") != "MERGEABLE":
        return {"ok": False, "error": "PR 必须为 OPEN 且 mergeable=MERGEABLE"}
    if pr.get("baseRefName") == "main" and merge_method != "squash":
        return {"ok": False, "error": "目标 base 为 main，按策略只能 squash merge"}
    if pr.get("reviewDecision") == "CHANGES_REQUESTED":
        return {"ok": False, "error": "PR 有 changes requested review"}
    checks, error = _gh_required_checks(
        repo,
        pr_number,
        head=pr.get("headRefName"),
        base=pr.get("baseRefName"),
        cwd=root,
    )
    if error:
        return {"ok": False, "error": error}
    try:
        checks = TypeAdapter(list[RequiredCheck]).validate_python(checks)
    except ValidationError:
        return {"ok": False, "error": "required checks 响应格式无效"}
    if any(check["bucket"] != "pass" for check in checks):
        return {"ok": False, "error": "required checks 未全部通过", "checks": checks}
    result = run_fixed(
        ["gh", "pr", "merge", str(pr_number), f"--{merge_method}", "--repo", repo],
        cwd=root,
    )
    if result.returncode != 0:
        return {
            "ok": False,
            "error": f"gh pr merge failed (exit {result.returncode}); no admin/auto fallback was attempted",
        }
    final, error = _gh_object(
        [
            "gh",
            "pr",
            "view",
            str(pr_number),
            "--repo",
            repo,
            "--json",
            "number,state,mergedAt,baseRefName,headRefName,mergeCommit",
        ],
        root,
    )
    try:
        readback = (
            TypeAdapter(MergeDetails).validate_python(final) if not error else None
        )
    except ValidationError:
        readback = None
    verified = (
        readback is not None
        and readback["state"] == "MERGED"
        and readback["baseRefName"] == pr.get("baseRefName")
    )
    return {
        "ok": verified,
        "merged": verified,
        "repo": repo,
        "pull_request": readback,
        "pre_merge_head_oid": pr.get("headRefOid"),
        "error": error
        or (
            None
            if verified
            else "merge command succeeded but PR merged state/base could not be verified"
        ),
    }


def push_fork_main_fast_forward(repo_path: str, repo: str) -> PushForkResult:
    """在明确授权后仅将已确认 Fork 的本地 main 快进推送为 origin/main。要求 GitHub parent 非空、upstream/main 是本地 main 的祖先、当前检出 main 且工作区完全干净。副作用：更新个人 Fork 的 origin/main；不强推。需满足适用的宿主写入审批要求。"""
    root, error = validated_repo_path(repo_path)
    if root is None:
        assert error is not None
        return {"ok": False, "error": error}
    if not REPO_PATTERN.fullmatch(repo):
        return {"ok": False, "error": "repo 必须为 owner/repo"}
    fork, error = _gh_object(
        ["gh", "repo", "view", repo, "--json", "parent,defaultBranchRef"], root
    )
    if error or not fork.get("parent"):
        return {"ok": False, "error": error or "目标不是 GitHub Fork"}
    default_branch = (fork.get("defaultBranchRef") or {}).get("name")
    if default_branch != "main" or current_branch(root) != "main":
        return {
            "ok": False,
            "error": "只支持默认分支为 main 且当前检出 main 的 Fork 镜像同步",
        }
    status = run_fixed(
        ["git", "status", "--porcelain", "--untracked-files=all"], cwd=root
    )
    if status.returncode != 0 or status.stdout.strip():
        return {"ok": False, "error": "main 工作区必须完全干净"}
    remotes = run_fixed(["git", "remote"], cwd=root)
    if remotes.returncode != 0 or not {"upstream", "origin"}.issubset(
        remotes.stdout.splitlines()
    ):
        return {"ok": False, "error": "必须预先配置 upstream 和 origin remotes"}
    ancestor = run_fixed(
        ["git", "merge-base", "--is-ancestor", "upstream/main", "main"], cwd=root
    )
    if ancestor.returncode != 0:
        return {"ok": False, "error": "upstream/main 尚未快进合入本地 main"}
    pushed = run_fixed(["git", "push", "origin", "main"], cwd=root)
    return {
        "ok": pushed.returncode == 0,
        "repo_path": root,
        "repo": repo,
        "branch": "main",
        "error": None
        if pushed.returncode == 0
        else "git push origin main 失败；未强推",
    }
