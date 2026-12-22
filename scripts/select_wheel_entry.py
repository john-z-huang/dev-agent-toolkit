"""Prepare a single-command copy of the Dev Toolkits wheel for uv tool install."""

import base64
import configparser
import csv
import hashlib
import io
import sys
import tempfile
import zipfile
from pathlib import Path

COMMANDS = {
    "--cli-only": "dev-toolkits-cli",
    "--mcp-only": "dev-toolkits-mcp-server-cli",
}
INSTALL_DIR = Path(__file__).resolve().parents[1] / "dist" / ".install"


def record_row(name: str, content: bytes) -> list[str]:
    digest = base64.urlsafe_b64encode(hashlib.sha256(content).digest()).rstrip(b"=")
    return [name, "sha256=" + digest.decode("ascii"), str(len(content))]


def select_entry(wheel: Path, command: str) -> Path:
    suffix = "-py3-none-any.whl"
    if not wheel.name.startswith("dev_toolkits-") or not wheel.name.endswith(suffix):
        raise ValueError("请选择 dev_toolkits-<版本>-py3-none-any.whl")
    directory = INSTALL_DIR / command
    destination = directory / wheel.name
    if wheel.resolve() == destination.resolve():
        raise ValueError("原始 wheel 不能与安装副本同路径")
    info = wheel.name.removesuffix(suffix) + ".dist-info/"
    entry = info + "entry_points.txt"
    record = info + "RECORD"

    with zipfile.ZipFile(wheel) as source:
        names = source.namelist()
        if any(
            ".data/scripts/" in name or name.startswith(record + ".") for name in names
        ):
            raise ValueError("不支持带独立脚本或签名的 wheel")
        original = source.read(entry)
        config = configparser.ConfigParser(interpolation=None)
        config.read_string(original.decode())
        if config.sections() != ["console_scripts"] or set(
            config["console_scripts"]
        ) != set(COMMANDS.values()):
            raise ValueError("需要包含两个标准命令的 dev-toolkits wheel")
        target = config["console_scripts"][command]
        selected = f"[console_scripts]\n{command} = {target}\n".encode()

        # 只替换入口声明对应的记录，其他文件的原始摘要保持不变。
        rows = list(csv.reader(io.StringIO(source.read(record).decode())))
        index = rows.index(record_row(entry, original))
        rows[index] = record_row(entry, selected)
        updated = io.StringIO(newline="")
        csv.writer(updated, lineterminator="\n").writerows(rows)

        # uv 的安装记录引用源路径。按命令隔离副本，写完后再原子发布。
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            staged = Path(tmp) / wheel.name
            with zipfile.ZipFile(staged, "w") as output:
                for item in source.infolist():
                    if item.filename == entry:
                        data = selected
                    elif item.filename == record:
                        data = updated.getvalue().encode()
                    else:
                        data = source.read(item)
                    output.writestr(item, data)
            staged.replace(destination)
    return destination


if __name__ == "__main__":
    try:
        print(select_entry(Path(sys.argv[2]), COMMANDS[sys.argv[1]]))
    except (
        OSError,
        ValueError,
        KeyError,
        configparser.Error,
        zipfile.BadZipFile,
    ) as exc:
        sys.exit(f"无法准备单命令 wheel：{exc}")
