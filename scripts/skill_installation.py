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
from collections.abc import Callable
from contextlib import contextmanager
from functools import cache
from pathlib import Path, PurePosixPath
from runpy import run_path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
OWNER = "dev-toolkits"
# 已安装的旧版清单仍需通过完整性检查，下一次更新时写入新标识。
LEGACY_OWNERS = ("dev-toolkits-cli", "dev-agent-toolkit-tools")
TOOLKIT = "dev-agent-toolkit"
SKILL = "local-mcp-tools"
# Use the release allowlist without importing the server or its dependencies.
_catalog = run_path(
    str(ROOT / "packages/mcp-server-register/src/mcp_server_register/skill_files.py")
)
SKILL_NAMES = _catalog["SKILL_NAMES"]
MARKER = ".dev-agent-toolkit-skill.json"
MAX_FILES = 200
MAX_BYTES = 2_000_000
_SKILL_SCRIPTS = _catalog["SKILL_SCRIPTS"]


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
            or value["owner"] not in (OWNER, *LEGACY_OWNERS)
            or value["skill"] not in (*SKILL_NAMES, TOOLKIT)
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
                or (
                    path.suffix != ".md"
                    and name not in _SKILL_SCRIPTS.get(value["skill"], ())
                )
                or len(name) > 240
                or not isinstance(digest, str)
                or len(digest) != 64
                or any(char not in "0123456789abcdef" for char in digest)
            ):
                raise ValueError
        return value
    except (ValueError, TypeError, KeyError, UnicodeError):
        raise SkillError("Skill 清单无效；不执行写入") from None


def _has_skill_name(entry: bytes, name: str) -> bool:
    header = entry.split(b"---\n", 2)
    return (
        len(header) == 3
        and not header[0]
        and f"name: {name}".encode() in header[1].splitlines()
    )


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
            path.suffix != ".md" and name not in _SKILL_SCRIPTS.get(source.name, ())
        ) or any(part.startswith(".") for part in relative.parts):
            raise SkillError("Skill 源只允许 Markdown 资料及该 Skill 明确列出的脚本")
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES - total + 1)
        total += len(data)
        if total > MAX_BYTES or len(payload) >= MAX_FILES:
            raise SkillError("Skill 源超过文件数量或总大小上限")
        payload[name] = data
    if not _has_skill_name(payload["SKILL.md"], source.name):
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
        with (root / "packages" / "dev-toolkits" / "pyproject.toml").open(
            "rb"
        ) as config:
            version = tomllib.load(config)["project"]["version"]
        if not isinstance(version, str):
            raise ValueError
    except (KeyError, OSError, TypeError, ValueError):
        raise SkillError(
            "无法从 checkout 的 packages/dev-toolkits/pyproject.toml 读取版本"
        ) from None
    return load_skill_source(root / "skills" / name, version)


def _target(raw: str | None, name: str = SKILL) -> Path:
    if raw is None:
        raw = str(Path.home() / ".agents" / "skills" / TOOLKIT / name)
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
        raise SkillError("目标尚未安装；请先运行 ./scripts/skills.sh install")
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


Bundle = tuple[dict, dict[str, bytes]]
BundleLoader = Callable[[Path, str], Bundle]


def manage_skill(
    action: str,
    raw_target: str | None = None,
    *,
    name: str = SKILL,
    dry_run: bool = False,
    source_root: Path = ROOT,
    _load_bundle: BundleLoader | None = None,
) -> dict:
    if action not in {"install", "update", "show"}:
        raise SkillError("未知 Skill 操作")
    if name not in SKILL_NAMES:
        raise SkillError("未知 Skill 名称")
    load_bundle = _load_bundle or _checkout_bundle
    try:
        return _manage_skill(
            action,
            raw_target,
            name=name,
            dry_run=dry_run,
            bundle=load_bundle(source_root, name),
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
            raise SkillError("目标已存在；受管安装请运行 ./scripts/skills.sh update")
        return None, None
    current, snapshot = _installed(target)
    if current["skill"] != name:
        raise SkillError("目标属于其他 Skill，拒绝更新")
    return current, snapshot


def _old_skill_snapshot_matches(stage: Path, before: dict | None) -> bool:
    """交换后的旧目录不可读或发生变化时，一律要求撤回并保留现场。"""
    try:
        return _snapshot(stage) == before
    except (SkillError, OSError):
        return False


def _monolithic_snapshot(root: Path) -> dict | None:
    """识别默认位置的旧单体。新布局的受管清单都位于子目录。"""
    marker = root / MARKER
    has_children = any((root / name).exists() for name in SKILL_NAMES)
    if marker.exists():
        if _manifest(_read_regular(marker))["skill"] != TOOLKIT:
            raise SkillError("父目录属于其他 Skill，拒绝覆盖")
        if has_children:
            raise SkillError("父目录同时包含单体清单和子 Skill，拒绝整体覆盖")
    else:
        entry = root / "SKILL.md"
        if not entry.exists():
            return None
        # 手工安装的旧版没有清单，用入口名称核实归属。
        if not _has_skill_name(_read_regular(entry), TOOLKIT):
            raise SkillError("父目录入口不属于 dev-agent-toolkit，拒绝覆盖")
        if has_children:
            return None
    return _snapshot(root)


def _write_navigation(root: Path) -> bool:
    """导航仅用于本地安装，只列出已有入口，不参与 MCP 快照。"""
    links = [
        f"- [{name}]({name}/SKILL.md)\n"
        for name in SKILL_NAMES
        if not (root / name).is_symlink()
        and not (root / name / "SKILL.md").is_symlink()
        and (root / name / "SKILL.md").is_file()
    ]
    content = (
        f"---\nname: {TOOLKIT}\ndescription: 查看本地已安装的 Dev Toolkits 子 Skill 和入口。\n---\n\n"
        "# Dev Toolkits\n\n"
        "每个子 Skill 都可以独立使用。按任务直接打开对应入口，查看操作指令和参考资料。\n\n"
        + "".join(links)
    ).encode()
    entry = root / "SKILL.md"
    if entry.exists() and _read_regular(entry) == content:
        return False
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as stream:
        try:
            stream.write(content)
            stream.flush()
            os.replace(stream.name, entry)
        finally:
            Path(stream.name).unlink(missing_ok=True)
    return True


def _publish_skill(
    target: Path,
    before: dict | None,
    manifest: dict,
    payload: dict[str, bytes],
    *,
    with_parent: bool,
):
    """先构建完整目录，再原子发布。交换后核对旧目录，防止丢弃并发写入。"""
    parent_identity = target.parent.stat()
    stage = Path(
        tempfile.mkdtemp(prefix=f".{target.name}.skill-stage-", dir=target.parent)
    )
    cleanup_snapshot = None
    try:
        child = stage
        if with_parent:
            child = stage / manifest["skill"]
            child.mkdir()
        _write_skill_stage(child, payload, manifest)
        _, cleanup_snapshot = _installed(child)
        if with_parent:
            _write_navigation(stage)
            cleanup_snapshot = _snapshot(stage)
        _target(str(target))
        if not os.path.samestat(target.parent.stat(), parent_identity) or (
            before is not None and _snapshot(target) != before
        ):
            raise SkillError("发布前检测到并发目录修改；保留现有安装")
        _publish(stage, target, exchange=before is not None)
        if before is not None:
            cleanup_snapshot = before
            if not _old_skill_snapshot_matches(stage, before):
                _publish(stage, target, exchange=True)
                cleanup_snapshot = None
                raise SkillError(
                    f"检测到外部并发修改；已撤回更新，请核查暂存目录 {stage}"
                )
    finally:
        if (
            stage.exists()
            and cleanup_snapshot is not None
            and _snapshot(stage) == cleanup_snapshot
        ):
            shutil.rmtree(stage)


def _manage_skill(
    action: str, raw_target: str | None, *, name: str, dry_run: bool, bundle: Bundle
) -> dict:
    manifest, payload = bundle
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
        if current["skill"] != name:
            raise SkillError("目标属于其他 Skill，请用 --name 选择对应名称")
        return {
            **result,
            "status": "installed",
            "installed_version": current["version"],
        }
    current, _ = _skill_preflight(action, target, name)
    root = target.parent if raw_target is None else None
    old_root = _monolithic_snapshot(root) if root is not None else None
    if old_root is not None:
        result["replace_directory"] = str(root)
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
    # 默认安装共享父级导航以及旧版单体的锁。显式目标仍独立发布。
    lock_target = root or target
    lock_target.parent.mkdir(parents=True, exist_ok=True)
    _target(str(target))
    with _lock(lock_target):
        _, before = _skill_preflight(action, target, name)
        if root is not None and _monolithic_snapshot(root) != old_root:
            raise SkillError("安装前父目录已变化，请重新预览")
        if root is not None and (old_root is not None or not root.exists()):
            _publish_skill(root, old_root, manifest, payload, with_parent=True)
        else:
            changed = before != {
                **manifest["files"],
                MARKER: _digest(_manifest_bytes(manifest)),
            }
            if changed:
                _publish_skill(target, before, manifest, payload, with_parent=False)
            if root is not None:
                changed |= _write_navigation(root)
            if not changed:
                return {**result, "status": "unchanged", "changed": False}
        return {
            **result,
            "status": "installed" if action == "install" else "updated",
            "changed": True,
        }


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
    # 指定目录仍为旧版单项接口，省略所有选择参数才走全量预检和发布。
    all_skills = all_skills or (name is None and target is None)
    names = SKILL_NAMES if all_skills else (name or SKILL,)

    # 仅在本次调用内复用预检通过的源文件。目标状态仍在发布前和锁内重新读取。
    load_bundle = cache(_checkout_bundle)

    def run(preview: bool) -> list[dict]:
        results = []
        for selected in names:
            try:
                results.append(
                    manage_skill(
                        action,
                        target,
                        name=selected,
                        dry_run=preview,
                        _load_bundle=load_bundle,
                    )
                )
            except SkillError as error:
                done = [item["skill"] for item in results if item.get("changed")]
                detail = (
                    f"。已写入 {', '.join(done)}，用 show --all 核对" if done else ""
                )
                if all_skills and not done and action != "show":
                    detail = "。部分安装请先用 show --all 核实，按名称对缺项执行 install --name，对受管项执行 update --name"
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
        ("install", "安装子 Skill，直接覆盖默认位置的旧版单体目录，不留备份。"),
        ("update", "更新完整且未修改的受管安装"),
        ("show", "查看来源版本、目标状态和已安装版本"),
    ):
        command = commands.add_parser(
            action,
            help=description,
            description=description,
            epilog=f"默认目录 ~/.agents/skills/{TOOLKIT}/<name>/，父级 SKILL.md 仅提供导航。",
        )
        selection = command.add_mutually_exclusive_group()
        selection.add_argument("--name", choices=SKILL_NAMES, help="只选择指定 Skill")
        selection.add_argument(
            "--all",
            action="store_true",
            help="全部 Skill（未指定名称和目录时默认），按目录分别发布",
        )
        command.add_argument(
            "--target",
            help="单项完整目标目录，不生成父级导航，省略 --name 时为 local-mcp-tools",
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
