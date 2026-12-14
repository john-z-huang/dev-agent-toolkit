"""离线 Skill 快照管理，所有写操作都在本地硬校验后执行。

macOS/Linux 使用内核 no-replace / exchange 原语发布完整目录。合作 CLI 通过
同目标的持久锁串行化；不把该锁描述为对恶意外部文件写入者的隔离机制。
"""

import argparse
import ctypes
import errno
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import tomllib
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from runpy import run_path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
# Preserve the owner recorded by previously installed snapshots.
OWNER = "dev-agent-toolkit-tools"
LEGACY = "dev-agent-toolkit"
SKILL = "local-mcp-tools"
# Use the release allowlist without importing the server or its dependencies.
_catalog = run_path(
    str(ROOT / "packages/server/src/dev_agent_toolkit_server/skill_files.py")
)
SKILL_NAMES = _catalog["SKILL_NAMES"]
MARKER = ".dev-agent-toolkit-skill.json"
MAX_FILES = 200
MAX_BYTES = 2_000_000
_SKILL_SCRIPTS = _catalog["GITHUB_SCRIPTS"]


class SkillError(Exception):
    """可以向用户显示的本地配置或完整性错误。"""


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _manifest(data: bytes) -> dict:
    try:
        value = json.loads(data)
        if (
            not isinstance(value, dict)
            or set(value) != {"schema", "owner", "skill", "version", "files"}
            or type(value["schema"]) is not int
            or value["schema"] != 1
            or value["owner"] != OWNER
            or value["skill"] not in (*SKILL_NAMES, LEGACY)
            or not isinstance(value["version"], str)
            or not 0 < len(value["version"]) <= 120
            or not isinstance(value["files"], dict)
            or not 0 < len(value["files"]) <= MAX_FILES
            or "SKILL.md" not in value["files"]
        ):
            raise ValueError
        for name, digest in value["files"].items():
            path = PurePosixPath(name)
            if (
                path.is_absolute()
                or path.as_posix() != name
                or "\\" in name
                or "\x00" in name
                or any(
                    part in {"", ".", ".."} or part.startswith(".")
                    for part in path.parts
                )
                or (path.suffix != ".md" and name not in _SKILL_SCRIPTS)
                or len(name) > 240
                or not isinstance(digest, str)
                or len(digest) != 64
                or any(char not in "0123456789abcdef" for char in digest)
            ):
                raise ValueError
        return value
    except (ValueError, TypeError, KeyError, UnicodeError):
        raise SkillError("Skill 清单无效；不执行写入") from None


def load_skill_source(source: Path, version: str) -> tuple[dict, dict[str, bytes]]:
    """Validate the checkout and assemble a managed Skill snapshot."""
    if (
        source.parent.is_symlink()
        or source.is_symlink()
        or not (source / "SKILL.md").is_file()
    ):
        raise SkillError("缺少完整 Skill 指令源")
    payload = {}
    total = 0
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise SkillError("Skill 源包含链接或特殊文件")
        if path.is_dir():
            continue
        name = relative.as_posix()
        if (
            path.suffix != ".md"
            and not (
                source.name == "github-issues-and-pull-requests"
                and name in _SKILL_SCRIPTS
            )
        ) or any(part.startswith(".") for part in relative.parts):
            raise SkillError("Skill 源只允许 Markdown 资料及指定的 GitHub 草稿脚本")
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES - total + 1)
        total += len(data)
        if total > MAX_BYTES or len(payload) >= MAX_FILES:
            raise SkillError("Skill 源超过文件数量或总大小上限")
        payload[name] = data
    header = payload["SKILL.md"].split(b"---\n", 2)
    if (
        len(header) != 3
        or header[0]
        or f"name: {source.name}".encode() not in header[1].splitlines()
    ):
        raise SkillError("Skill 名称与目录不一致")
    root = source.resolve()
    for name, data in payload.items():
        if not name.endswith(".md"):
            continue
        try:
            for link in re.findall(r"\]\(([^)]+)\)", data.decode("utf-8")):
                url = urlsplit(link)
                if url.scheme or not url.path:
                    continue
                target = (source / name).parent / unquote(url.path)
                if not target.resolve().is_relative_to(root) or not target.is_file():
                    raise SkillError(f"Skill 内部链接缺失或越界: {name}: {link}")
        except (UnicodeError, ValueError):
            raise SkillError(f"Skill Markdown 或链接无效: {name}") from None
    manifest = {
        "schema": 1,
        "owner": OWNER,
        "skill": source.name,
        "version": version,
        "files": {name: _digest(data) for name, data in payload.items()},
    }
    return _manifest(_manifest_bytes(manifest)), payload


def _checkout_bundle(root: Path, name: str) -> tuple[dict, dict[str, bytes]]:
    try:
        with (root / "packages" / "cli" / "pyproject.toml").open("rb") as config:
            version = tomllib.load(config)["project"]["version"]
        if not isinstance(version, str):
            raise ValueError
    except (KeyError, OSError, TypeError, ValueError):
        raise SkillError(
            "无法从 checkout 的 packages/cli/pyproject.toml 读取版本"
        ) from None
    return load_skill_source(root / "skills" / name, version)


def _target(raw: str | None, name: str = SKILL) -> Path:
    raw = raw if raw is not None else str(Path.home() / ".agents" / "skills" / name)
    if not raw or "\x00" in raw or ".." in Path(raw).parts:
        raise SkillError("目标不能为空或含路径穿越")
    target = Path(os.path.abspath(Path(raw).expanduser()))
    if target == Path(target.anchor):
        raise SkillError("不能将文件系统根目录作为 Skill 目标")
    for path in reversed((target, *target.parents)):
        if path.is_symlink():
            raise SkillError("目标或祖先目录是符号链接；请提供真实且独立的路径")
        if path.exists() and not path.is_dir():
            raise SkillError("目标或祖先不是普通目录")
        if (path / ".git").exists() or (path / ".git").is_symlink():
            raise SkillError("目标位于 Git checkout 中；不修改开发仓库")
    return target


def _read_regular(path: Path) -> bytes:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_size > MAX_BYTES
        ):
            raise SkillError("安装包含特殊文件、硬链接或过大文件")
        data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise SkillError("安装文件超过大小上限")
        return data


def _snapshot(target: Path) -> dict[str, str]:
    result = {}
    directories = set()

    def onerror(error):
        raise error

    for parent, dirs, names in os.walk(target, followlinks=False, onerror=onerror):
        for name in dirs:
            path = Path(parent) / name
            if path.is_symlink():
                raise SkillError("安装包含目录符号链接")
            directories.add(path.relative_to(target).as_posix())
        for name in names:
            path = Path(parent) / name
            result[path.relative_to(target).as_posix()] = _digest(_read_regular(path))
            if len(result) > MAX_FILES + 1:
                raise SkillError("安装包含过多文件")
    expected_dirs = {
        parent.as_posix()
        for name in result
        for parent in PurePosixPath(name).parents
        if parent != PurePosixPath(".")
    }
    if directories != expected_dirs:
        raise SkillError("安装包含额外目录；请人工核查")
    return result


def _installed(target: Path) -> tuple[dict, dict[str, str]]:
    if not target.is_dir():
        raise SkillError("目标尚未安装；请先运行 /bin/bash scripts/skills.sh install")
    try:
        data = _read_regular(target / MARKER)
    except FileNotFoundError:
        raise SkillError("目标不是本工具管理的安装") from None
    manifest = _manifest(data)
    snapshot = _snapshot(target)
    if snapshot != {**manifest["files"], MARKER: _digest(data)}:
        raise SkillError("安装内容已修改、缺失或含额外文件；请人工核查，拒绝更新")
    return manifest, snapshot


def _rename_function():
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "darwin":
        function = libc.renamex_np
        function.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        function.restype = ctypes.c_int
        return lambda source, target, exchange: function(
            source, target, 2 if exchange else 4
        )
    if sys.platform.startswith("linux") and hasattr(libc, "renameat2"):
        function = libc.renameat2
        function.argtypes = [
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_uint,
        ]
        function.restype = ctypes.c_int
        return lambda source, target, exchange: function(
            -100, source, -100, target, 2 if exchange else 1
        )
    raise SkillError("当前平台不支持安全的目录原子发布；仅支持 macOS/Linux")


def _publish(source: Path, target: Path, *, exchange: bool) -> None:
    if _rename_function()(os.fsencode(source), os.fsencode(target), exchange) != 0:
        code = ctypes.get_errno()
        if code in {errno.EEXIST, errno.ENOTEMPTY}:
            raise SkillError("目标已被其他进程创建；原内容保留")
        raise SkillError(f"目录原子发布失败（errno={code}）；不降级为非原子覆盖")


@contextmanager
def _lock(target: Path):
    import fcntl

    path = target.parent / f".{target.name}.skill-install.lock"
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise SkillError("安装锁不是独立普通文件")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SkillError("另一个安装/更新正在进行；请稍后重试") from None
        yield
    finally:
        os.close(fd)
    # 不删除锁文件，防止第三个进程锁住不同 inode。


def manage_skill(
    action: str,
    raw_target: str | None = None,
    *,
    name: str = SKILL,
    dry_run: bool = False,
    source_root: Path = ROOT,
) -> dict:
    try:
        return _manage_skill(
            action, raw_target, name=name, dry_run=dry_run, source_root=source_root
        )
    except OSError:
        raise SkillError(
            "本地文件访问失败；检查权限、目录类型及残留暂存目录后重试"
        ) from None


def _write_skill_stage(stage: Path, payload: dict[str, bytes], manifest: dict) -> None:
    """完整写入并同步暂存快照，正式发布前不触碰现有安装。"""
    for name, data in payload.items():
        path = stage / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    with (stage / MARKER).open("xb") as stream:
        stream.write(_manifest_bytes(manifest))
        stream.flush()
        os.fsync(stream.fileno())


def _skill_preflight(
    action: str, target: Path, name: str
) -> tuple[dict | None, dict | None]:
    """重新核对目标边界，安装拒绝覆盖，更新要求完整受管快照。"""
    _target(str(target))
    if action == "install":
        if target.exists():
            raise SkillError(
                "目标已存在；受管安装请运行 /bin/bash scripts/skills.sh update"
            )
        return None, None
    current, snapshot = _installed(target)
    if current["skill"] == LEGACY:
        raise SkillError(
            "原 Skill 已拆分。保留旧目录，用 show --target 查看清单，再用 install --name 或 install --all 安装到新目录"
        )
    if current["skill"] != name:
        raise SkillError("目标属于其他 Skill，拒绝更新")
    return current, snapshot


def _old_skill_snapshot_matches(stage: Path, before: dict | None) -> bool:
    """交换后的旧目录不可读或发生变化时，一律要求撤回并保留现场。"""
    try:
        return _snapshot(stage) == before
    except (SkillError, OSError):
        return False


def _manage_skill(
    action: str, raw_target: str | None, *, name: str, dry_run: bool, source_root: Path
) -> dict:
    if action not in {"install", "update", "show"}:
        raise SkillError("未知 Skill 操作")
    if name not in SKILL_NAMES:
        raise SkillError("未知 Skill 名称")
    manifest, payload = _checkout_bundle(source_root, name)
    target = _target(raw_target, name)
    result = {
        "ok": True,
        "target": str(target),
        "skill": name,
        "package_version": manifest["version"],
    }

    if action == "show":
        if not target.exists():
            return {**result, "status": "not_installed", "installed_version": None}
        current, _ = _installed(target)
        if current["skill"] == LEGACY:
            return {
                **result,
                "skill": LEGACY,
                "status": "legacy",
                "installed_version": current["version"],
                "files": sorted(current["files"]),
                "replacements": SKILL_NAMES,
            }
        if current["skill"] != name:
            raise SkillError("目标属于其他 Skill，请用 --name 选择对应名称")
        return {
            **result,
            "status": "installed",
            "installed_version": current["version"],
        }
    current, _ = _skill_preflight(action, target, name)
    _rename_function()  # 写入前确认平台能力；文件系统支持由原子操作判定。
    if dry_run:
        old = current["files"] if current else {}
        files = manifest["files"]
        return {
            **result,
            "status": "preview",
            "action": action,
            "changed": False,
            "write": sorted(
                path for path, digest in files.items() if old.get(path) != digest
            ),
            "remove": sorted(old.keys() - files.keys()),
        }
    target.parent.mkdir(parents=True, exist_ok=True)
    _target(str(target))
    with _lock(target):
        _, before = _skill_preflight(action, target, name)
        if before == {**manifest["files"], MARKER: _digest(_manifest_bytes(manifest))}:
            return {**result, "status": "unchanged", "changed": False}
        parent_identity = target.parent.stat()
        stage = Path(
            tempfile.mkdtemp(prefix=f".{target.name}.skill-stage-", dir=target.parent)
        )
        cleanup_snapshot = None
        try:
            _write_skill_stage(stage, payload, manifest)
            _, cleanup_snapshot = _installed(stage)
            # 在发布前重复边界、目录身份与完整快照检查。
            _, latest = _skill_preflight(action, target, name)
            parent_now = target.parent.stat()
            if latest != before or (parent_now.st_dev, parent_now.st_ino) != (
                parent_identity.st_dev,
                parent_identity.st_ino,
            ):
                raise SkillError("发布前检测到并发目录修改；保留现有安装")
            _publish(stage, target, exchange=action == "update")
            if action == "update":
                cleanup_snapshot = before
                old_matches = _old_skill_snapshot_matches(stage, before)
                if not old_matches:
                    # 交换后旧目录仍完整保存。发现非合作写入时撤回，并保留现场。
                    _publish(stage, target, exchange=True)
                    cleanup_snapshot = None
                    raise SkillError(
                        f"检测到外部并发修改；已撤回更新，请核查暂存目录 {stage}"
                    )
            return {
                **result,
                "status": "installed" if action == "install" else "updated",
                "changed": True,
            }
        finally:
            # 不删除未知或被外部修改的内容；中断可能留下隐藏暂存副本，但正式目标始终完整。
            if (
                stage.exists()
                and cleanup_snapshot is not None
                and _snapshot(stage) == cleanup_snapshot
            ):
                shutil.rmtree(stage)


def _manifest_bytes(manifest: dict) -> bytes:
    return (
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode("utf-8")


def manage_selection(
    action: str,
    target: str | None,
    *,
    name: str | None,
    all_skills: bool,
    dry_run: bool,
) -> dict:
    if all_skills and target is not None:
        raise SkillError("--target 只适用于单个 Skill，不能与 --all 合用")
    names = SKILL_NAMES if all_skills else (name or SKILL,)
    legacy = Path.home() / ".agents" / "skills" / LEGACY
    if target is None and legacy.exists():
        print(
            f"原 Skill 已拆分，保留 {legacy}。用 show --target 查看原文件，install --name 或 install --all 加 --dry-run 预览新文件。请重新核验授权。",
            file=sys.stderr,
        )

    def run(preview: bool) -> list[dict]:
        results = []
        for selected in names:
            try:
                results.append(
                    manage_skill(action, target, name=selected, dry_run=preview)
                )
            except SkillError as error:
                done = [item["skill"] for item in results if item.get("changed")]
                detail = (
                    f"。已写入 {', '.join(done)}，用 show --all 核对" if done else ""
                )
                raise SkillError(f"{selected}: {error}{detail}") from None
        return results

    # No writes if any target fails preflight. Publication stays atomic per directory.
    if all_skills and action != "show" and not dry_run:
        run(True)
    results = run(dry_run)
    return {"ok": True, "skills": results} if all_skills else results[0]


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="skills.sh", description="从当前源码仓库管理 Skill 快照"
    )
    commands = parser.add_subparsers(dest="action", required=True)
    for action, description in (
        ("install", "首次安装，拒绝覆盖现有目录"),
        ("update", "更新完整且未修改的受管安装"),
        ("show", "查看来源版本、目标状态和已安装版本"),
    ):
        command = commands.add_parser(action, help=description)
        selection = command.add_mutually_exclusive_group()
        selection.add_argument(
            "--name", choices=SKILL_NAMES, help=f"选择一个 Skill，默认 {SKILL}"
        )
        selection.add_argument(
            "--all", action="store_true", help="显式选择全部 Skill，按目录分别发布"
        )
        command.add_argument(
            "--target", help="单个 Skill 的完整目标目录，默认 ~/.agents/skills/<name>"
        )
        if action != "show":
            command.add_argument(
                "--dry-run", action="store_true", help="仅预检，不写入"
            )
    args = parser.parse_args()
    try:
        result = manage_selection(
            args.action,
            args.target,
            name=args.name,
            all_skills=args.all,
            dry_run=getattr(args, "dry_run", False),
        )
    except SkillError as error:
        print(
            json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
