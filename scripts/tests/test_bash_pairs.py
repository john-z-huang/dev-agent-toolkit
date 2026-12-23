"""Exercise both implementations and the original path under the older interpreter."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
HELPER = "dev-toolkits-helper"


class BashPairTests(unittest.TestCase):
    def test_isolated_scripts_preserve_arguments_and_do_not_retry(self):
        with tempfile.TemporaryDirectory(prefix="Bash pairs ") as tmp:
            root = Path(tmp)
            checkout = root / "source tree\n"
            scripts = checkout / "scripts"
            scripts.mkdir(parents=True)
            # 记录每次转发，失败时不可换版重试或重新执行安装。
            uv = root / "uv"
            uv.write_text(
                '#!/bin/sh\nprintf "%s\\0" "$@" >> "$CALL_LOG"\nexit 23\n',
                encoding="utf-8",
            )
            uv.chmod(0o755)
            log = root / "calls"
            env = {
                "CALL_LOG": str(log),
                "PATH": f"{root}:/usr/bin:/bin",
                "CDPATH": str(root),
            }
            build = [
                "build",
                "--managed-python",
                str(checkout / "packages/dev-toolkits"),
                "--out-dir",
                str(checkout / "dist"),
            ]
            lookup = ["python", "find", "--system", "--no-python-downloads", ">=3.11"]
            options = ["--force", "", "a b/*\nc"]
            cases = [
                (["mcp", "build", *options], 23, [*build, *options]),
                (["skills", "show"], 23, lookup),
                (
                    ["mcp", "install", "--both", *options, "a b.whl"],
                    23,
                    ["tool", "install", "--managed-python", *options, "a b.whl"],
                ),
                (
                    ["mcp", "install", "a.whl"],
                    23,
                    ["tool", "install", "--managed-python", "a.whl"],
                ),
                (
                    ["mcp", "install", "--", "--help", "--both", "a.whl"],
                    23,
                    [
                        "tool",
                        "install",
                        "--managed-python",
                        "--",
                        "--help",
                        "--both",
                        "a.whl",
                    ],
                ),
                (["mcp", "install", "--help"], 0, []),
                (["mcp", "install", "--cli-only", "--both"], 2, []),
                (
                    ["mcp", "install"],
                    23,
                    [
                        "version",
                        "--short",
                        "--project",
                        str(checkout / "packages/dev-toolkits"),
                    ],
                ),
            ]
            for suffix in ("_compatible", ""):
                for file in (
                    HELPER + suffix,
                    f"scripts/build{suffix}.sh",
                    f"scripts/skills{suffix}.sh",
                ):
                    shutil.copy2(ROOT / file, checkout / file)
                # 先只复制兼容文件，验证缺少现代实现时仍可运行。
                shells = [os.getenv("BASH32", "/bin/bash")]
                if not suffix:
                    shells.append(os.getenv("BASH_MODERN", "bash"))
                for shell in shells:
                    for args, code, expected in cases:
                        with self.subTest(shell=shell, suffix=suffix, args=args):
                            log.write_bytes(b"")
                            result = subprocess.run(
                                [shell, checkout / (HELPER + suffix), *args],
                                cwd=root,
                                env=env,
                                capture_output=True,
                                timeout=10,
                            )
                            self.assertEqual(result.returncode, code, result.stderr)
                            self.assertEqual(
                                log.read_bytes(),
                                b"".join(os.fsencode(v) + b"\0" for v in expected),
                            )
