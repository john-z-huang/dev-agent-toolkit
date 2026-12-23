"""为脚本和审阅库测试选择真实 Bash，不依赖调用者的登录 Shell。"""

import os
import shutil
import subprocess
import sys
import warnings
from collections.abc import Iterator
from functools import cache

Version = tuple[int, int]
HOMEBREW = ("/opt/homebrew", "/usr/local")


def _version(shell: str) -> Version | None:
    try:
        # -p 跳过 BASH_ENV 及导入的函数，直接读取解释器内建版本。
        result = subprocess.run(
            [
                shell,
                "-p",
                "-c",
                'printf "%s %s" "${BASH_VERSINFO[0]}" "${BASH_VERSINFO[1]}"',
            ],
            capture_output=True,
            timeout=5,
            check=True,
        )
        major, minor = result.stdout.split()
        return int(major), int(minor)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def _candidates() -> Iterator[str]:
    yield "bash"
    yield "/bin/bash"
    if sys.platform == "darwin":
        for prefix in HOMEBREW:
            yield f"{prefix}/bin/bash"
            yield f"{prefix}/opt/bash/bin/bash"
    yield "bash3.2"
    yield "bash32"


@cache
def bash_pair(minimum: Version) -> tuple[str, str]:
    """返回现代版和兼容版的绝对路径。单版本环境仍执行可用的行为测试。"""
    versions: dict[str, Version] = {}
    modern = legacy = None
    for name in ("BASH_MODERN", "BASH32", *_candidates()):
        explicit = name in ("BASH_MODERN", "BASH32")
        candidate = os.getenv(name) if explicit else name
        if not candidate:
            continue
        path = shutil.which(candidate)
        version = None
        if path:
            path = os.path.abspath(path)
            version = versions.get(path) or _version(path)
        if version is None or path is None:
            if explicit:
                raise ValueError(f"{name} 无法运行 Bash: {candidate}")
            continue
        versions[path] = version
        if name == "BASH_MODERN" and version < minimum:
            raise ValueError(
                f"BASH_MODERN 需要 Bash {minimum[0]}.{minimum[1]} 或更高版本"
            )
        if name == "BASH32" and version != (3, 2):
            raise ValueError("BASH32 需要真实 Bash 3.2")
        if version >= minimum and not modern:
            modern = path
        if version == (3, 2) and not legacy:
            legacy = path
        if modern and legacy:
            return modern, legacy
    if not versions:
        raise RuntimeError("未找到可运行的 Bash")
    missing = []
    if not modern:
        missing.append(f"{minimum[0]}.{minimum[1]}+")
    if not legacy:
        missing.append("3.2")
    warnings.warn(f"缺少 Bash {', '.join(missing)}，本次未完成跨版本验证", stacklevel=2)
    fallback = next(iter(versions))
    return modern or fallback, legacy or fallback
