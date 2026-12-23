from __future__ import annotations

import base64
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path

LAUNCHER = Path(__file__).resolve().parents[2] / "dev-toolkits-helper"


@unittest.skipUnless(Path("/bin/bash").is_file(), "requires Bash")
class ToolkitHelperTests(unittest.TestCase):
    def test_install_rejects_conflicting_modes_before_uv(self) -> None:
        for options in (["--cli-only", "--mcp-only"], ["--both", "--cli-only"]):
            with self.subTest(options=options):
                result = subprocess.run(
                    ["/bin/bash", LAUNCHER, "mcp", "install", *options],
                    env={"PATH": "/usr/bin:/bin"},
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn("安装模式", result.stderr)

    def test_wheel_selector_requires_one_mode_and_one_path(self) -> None:
        selector = LAUNCHER.parent / "scripts/select_wheel_entry.py"
        for args in (
            [],
            ["--cli-only"],
            ["--cli-only", "--mcp-only", "x.whl"],
            ["--cli-only", "x.whl", "extra"],
        ):
            with self.subTest(args=args):
                result = subprocess.run(
                    [sys.executable, selector, *args], capture_output=True, text=True
                )
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("Traceback", result.stderr)

    def test_install_selected_commands_from_one_wheel(self) -> None:
        with tempfile.TemporaryDirectory(prefix="toolkit install ") as tmp:
            root = Path(tmp).resolve()
            project = LAUNCHER.parent / "packages/dev-toolkits"
            checkout = root / "checkout"
            scripts = checkout / "scripts"
            scripts.mkdir(parents=True)
            shutil.copy2(LAUNCHER, checkout)
            shutil.copy2(LAUNCHER.with_name(LAUNCHER.name + "_compatible"), checkout)
            shutil.copy2(LAUNCHER.parent / "scripts/select_wheel_entry.py", scripts)
            member = checkout / "packages/dev-toolkits"
            member.mkdir(parents=True)
            shutil.copy2(project / "pyproject.toml", member)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            env = {
                **os.environ,
                "UV_OFFLINE": "1",
                "UV_PYTHON_DOWNLOADS": "never",
                "UV_TOOL_DIR": str(root / "tools"),
                "UV_TOOL_BIN_DIR": str(bin_dir),
            }

            def run(*args, success=True):
                result = subprocess.run(
                    args, cwd=root, env=env, capture_output=True, text=True, timeout=90
                )
                self.assertEqual(result.returncode == 0, success, result.stderr)
                return result.stdout if success else result.stderr

            dist = checkout / "dist"
            run(
                "uv",
                "build",
                "--wheel",
                "--no-build-isolation",
                "--python",
                sys.executable,
                "--out-dir",
                dist,
                project,
            )
            (wheel,) = dist.glob("*.whl")
            original = wheel.read_bytes()
            version = tomllib.loads((member / "pyproject.toml").read_text())["project"][
                "version"
            ]
            local, server = "dev-toolkits-cli", "dev-toolkits-mcp-server-cli"
            install = ["/bin/bash", checkout / LAUNCHER.name, "mcp", "install"]

            # 指定路径时不能误用默认 wheel，损坏的输入不能触发安装。
            custom = root / wheel.name
            custom.write_bytes(b"invalid wheel")
            self.assertIn(
                "无法准备", run(*install, "--cli-only", custom, success=False)
            )
            self.assertEqual(list(bin_dir.iterdir()), [])
            custom.write_bytes(original)
            collision = dist / ".install" / local / wheel.name
            collision.parent.mkdir(parents=True)
            collision.write_bytes(original)
            self.assertIn(
                "同路径", run(*install, "--cli-only", collision, success=False)
            )
            self.assertEqual(collision.read_bytes(), original)

            # 即便强制安装，未选择的同名外部命令也不受影响。
            other = bin_dir / server
            other.write_bytes(b"external command")
            run(*install, "--force", "--cli-only", custom)
            self.assertEqual(other.read_bytes(), b"external command")
            self.assertEqual(
                json.loads(run(bin_dir / local, "call", "call_updated_local_mcp")),
                {"ok": False, "status": "installation_unavailable"},
            )
            other.unlink()
            for options, expected in (
                (["--cli-only"], {local}),
                (["--mcp-only", "--offline", custom], {server}),
                (["--both"], {local, server}),
                (["--mcp-only"], {server}),
                ([], {local, server}),
            ):
                with self.subTest(options=options):
                    run(*install, *options)
                    self.assertEqual({p.name for p in bin_dir.iterdir()}, expected)
                    listing = run("uv", "tool", "list", "--show-paths")
                    self.assertIn(f"dev-toolkits v{version}", listing)
                    for name in (local, server):
                        self.assertEqual(
                            str(bin_dir / name) in listing, name in expected
                        )
                        if name in expected:
                            self.assertEqual(
                                run(bin_dir / name, "--version").strip(),
                                f"{name} {version}",
                            )

            self.assertEqual(wheel.read_bytes(), original)
            self.assertEqual(custom.read_bytes(), original)
            for command in (local, server):
                variant = dist / ".install" / command / wheel.name
                with zipfile.ZipFile(variant) as archive:
                    info = f"dev_toolkits-{version}.dist-info/"
                    entry = info + "entry_points.txt"
                    content = archive.read(entry)
                    digest = (
                        base64.urlsafe_b64encode(hashlib.sha256(content).digest())
                        .decode()
                        .rstrip("=")
                    )
                    rows = list(
                        csv.reader(archive.read(info + "RECORD").decode().splitlines())
                    )
                    self.assertIn([entry, "sha256=" + digest, str(len(content))], rows)
            run("uv", "tool", "uninstall", "dev-toolkits")
            self.assertEqual(list(bin_dir.iterdir()), [])

    def test_uv_operations_forward_only_the_selected_command(self) -> None:
        with tempfile.TemporaryDirectory(prefix="uv launcher ") as directory:
            root = Path(directory).resolve()
            uv = root / "uv"
            uv.write_text(
                "#!/bin/bash\nprintf '%s\\0' \"$@\"\nexit 23\n", encoding="utf-8"
            )
            uv.chmod(0o755)
            install = ["tool", "install", "--managed-python"]
            server_build = [
                "build",
                "--managed-python",
                str(LAUNCHER.parent / "packages" / "dev-toolkits"),
                "--out-dir",
                str(LAUNCHER.parent / "dist"),
            ]
            for action, options, command in (
                ("build", ["--wheel"], server_build),
                ("install", ["--force", "dist with spaces/package.whl"], install),
            ):
                with self.subTest(action=action):
                    result = subprocess.run(
                        [str(LAUNCHER), "mcp", action, *options],
                        cwd=root,
                        env={**os.environ, "PATH": f"{root}:/usr/bin:/bin"},
                        capture_output=True,
                        check=False,
                    )
                    self.assertEqual(result.returncode, 23, result.stderr)
                    self.assertEqual(
                        result.stdout.decode().split("\0")[:-1], [*command, *options]
                    )

    def test_default_tool_install_requires_the_current_project_wheel(self) -> None:
        with tempfile.TemporaryDirectory(prefix="uv launcher ") as directory:
            root = Path(directory).resolve()
            checkout = root / "checkout with spaces"
            dist = checkout / "dist"
            dist.mkdir(parents=True)
            launcher = checkout / LAUNCHER.name
            shutil.copy2(LAUNCHER, launcher)
            shutil.copy2(LAUNCHER.with_name(LAUNCHER.name + "_compatible"), checkout)
            uv = root / "uv"
            uv.write_text(
                "#!/bin/bash\n"
                'if [ "$1" = version ]; then\n'
                '    [[ $# -eq 4 && "$2" == --short && "$3" == --project &&\n'
                '       "$4" == "$EXPECTED_PROJECT" ]] || exit 19\n'
                '    printf "%s\\n" "$PROJECT_VERSION"\n'
                "else\n"
                '    printf "%s\\0" "$@"\n'
                "fi\n",
                encoding="utf-8",
            )
            uv.chmod(0o755)
            (dist / "dev_toolkits-2.3.3-py3-none-any.whl").touch()
            version = "2.3.4rc1"
            # 同一版本的旧发行包不能替代新包。
            (dist / f"dev_toolkits_cli-{version}-py3-none-any.whl").touch()
            env = {
                **os.environ,
                "PATH": f"{root}:/usr/bin:/bin",
                "EXPECTED_PROJECT": str(checkout / "packages" / "dev-toolkits"),
                "PROJECT_VERSION": version,
            }
            wheel = dist / f"dev_toolkits-{version}-py3-none-any.whl"
            command = [str(launcher), "mcp", "install"]
            result = subprocess.run(
                command, cwd=root, env=env, capture_output=True, check=False
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn(f"./{LAUNCHER.name} mcp build".encode(), result.stderr)
            self.assertEqual(result.stdout, b"")

            wheel.touch()
            for options in ([], ["--force"]):
                with self.subTest(options=options):
                    result = subprocess.run(
                        [*command, *options],
                        cwd=root,
                        env=env,
                        capture_output=True,
                        check=False,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(
                        result.stdout.decode().split("\0")[:-1],
                        ["tool", "install", "--managed-python", *options, str(wheel)],
                    )

    def test_help_lists_only_the_requested_groups(self) -> None:
        for args in ([], ["--help"], ["mcp", "-h"], ["skills", "--help"]):
            with self.subTest(args=args):
                result = subprocess.run(
                    [str(LAUNCHER), *args], capture_output=True, text=True, check=True
                )
                self.assertIn(f"./{LAUNCHER.name} ", result.stdout)
                for command in (
                    "mcp build",
                    "mcp install",
                    "skills install",
                    "skills update",
                    "skills show",
                ):
                    self.assertEqual(
                        command in result.stdout,
                        len(args) < 2 or command.startswith(args[0] + " "),
                    )
                self.assertNotIn("mcp-client", result.stdout)
                self.assertNotIn("--mcp-server-", result.stdout)
                self.assertNotIn("--skills-", result.stdout)

    def test_python_lookup_failure_does_not_fall_back_to_installed_manager(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            uv = root / "uv"
            uv.write_text("#!/bin/bash\nexit 19\n", encoding="utf-8")
            uv.chmod(0o755)
            cli = root / LAUNCHER.name
            cli.write_text("#!/bin/bash\nexit 99\n", encoding="utf-8")
            cli.chmod(0o755)
            result = subprocess.run(
                [str(LAUNCHER), "skills", "update", "--dry-run"],
                env={**os.environ, "PATH": f"{root}:/usr/bin:/bin"},
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 19, result.stderr)

    def test_skills_actions_run_checkout_python_without_installing_tools(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            checkout = root / "checkout with spaces"
            (checkout / "scripts").mkdir(parents=True)
            shutil.copy2(
                LAUNCHER.parent / "scripts" / "skills.sh", checkout / "scripts"
            )
            shutil.copy2(
                LAUNCHER.parent / "scripts" / "skills_compatible.sh",
                checkout / "scripts",
            )
            launcher = checkout / LAUNCHER.name
            shutil.copy2(LAUNCHER, launcher)
            shutil.copy2(LAUNCHER.with_name(LAUNCHER.name + "_compatible"), checkout)
            uv = root / "uv"
            uv.write_text(
                "#!/bin/bash\n"
                'printf "%s\\0" "$@" >> "$CALL_LOG"\n'
                'printf "%s\\n" "$DOCUMENT_PYTHON"\n',
                encoding="utf-8",
            )
            python = root / "document python"
            python.write_text(
                '#!/bin/bash\nprintf "%s\\0" "$@"\nexit 24\n',
                encoding="utf-8",
            )
            for executable in (uv, python):
                executable.chmod(0o755)
            log = root / "calls"
            environment = {
                **os.environ,
                "PATH": f"{root}:/usr/bin:/bin",
                "CALL_LOG": str(log),
                "DOCUMENT_PYTHON": str(python),
            }
            for action, options in (
                ("install", ["--target", "a b/*"]),
                ("update", ["--dry-run"]),
                ("show", []),
            ):
                with self.subTest(action=action):
                    log.write_bytes(b"")
                    result = subprocess.run(
                        ["/bin/bash", str(launcher), "skills", action, *options],
                        cwd=root,
                        env=environment,
                        capture_output=True,
                        check=False,
                    )
                    self.assertEqual(result.returncode, 24, result.stderr)
                    self.assertEqual(
                        log.read_bytes().decode().split("\0")[:-1],
                        [
                            "python",
                            "find",
                            "--system",
                            "--no-python-downloads",
                            ">=3.11",
                        ],
                    )
                    self.assertEqual(
                        result.stdout.decode().split("\0")[:-1],
                        [
                            "-B",
                            "-I",
                            "-S",
                            str(checkout / "scripts" / "skill_installation.py"),
                            action,
                            *options,
                        ],
                    )

    def test_missing_and_misplaced_actions_are_rejected_before_dispatch(self) -> None:
        for args in (["mcp"], ["skills"], ["mcp", "update"], ["skills", "build"]):
            with self.subTest(args=args):
                result = subprocess.run(
                    [str(LAUNCHER), *args],
                    env={"PATH": "/usr/bin:/bin"},
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn(" ".join(args), result.stderr)

    def test_removed_options_are_rejected(self) -> None:
        for operation in (
            "--mcp-server-build",
            "--mcp-server-install",
            "--uv-build",
            "--uv-tool-install",
            "--skills-install",
            "--skills-update",
            "--skills-show",
            "--server",
            "--env-only",
            "--mcp-client-build",
            "--mcp-client-install",
            "--codex-mcp-client-install",
            "--mcp-client",
            "--agents-install",
            "--agents-update",
            "--agents-show",
        ):
            with self.subTest(operation=operation):
                result = subprocess.run(
                    ["/bin/bash", str(LAUNCHER), operation],
                    env={"PATH": "/usr/bin:/bin"},
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn(operation.encode(), result.stderr)

    def test_missing_uv_fails_before_document_writes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            # 只提供入口定位所需命令，确保不会意外调用本机 uv。
            dirname = shutil.which("dirname")
            if dirname is None:
                self.skipTest("requires dirname")
            (root / "dirname").symlink_to(dirname)
            target = root / "skill"
            result = subprocess.run(
                [
                    "/bin/bash",
                    str(LAUNCHER),
                    "skills",
                    "install",
                    "--target",
                    str(target),
                ],
                env={**os.environ, "PATH": str(root)},
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 127)
            self.assertFalse(target.exists())
