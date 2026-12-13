from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

LAUNCHER = Path(__file__).resolve().parents[1] / "dev-agent-toolkit"


@unittest.skipUnless(Path("/bin/bash").is_file(), "requires Bash")
class SetupLauncherTests(unittest.TestCase):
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
                str(LAUNCHER.parent / "mcp-server"),
                "--out-dir",
                str(LAUNCHER.parent / "dist"),
            ]
            for operation, options, command in (
                ("--mcp-server-build", ["--wheel"], server_build),
                ("--uv-build", ["--wheel"], server_build),
                (
                    "--mcp-server-install",
                    ["--force", "dist with spaces/package.whl"],
                    install,
                ),
                (
                    "--uv-tool-install",
                    ["--force", "dist with spaces/package.whl"],
                    install,
                ),
            ):
                with self.subTest(operation=operation):
                    result = subprocess.run(
                        [str(LAUNCHER), operation, *options],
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
            (dist / "dev_agent_toolkit_tools-2.3.3-py3-none-any.whl").touch()
            version = "2.3.4rc1"
            env = {
                **os.environ,
                "PATH": f"{root}:/usr/bin:/bin",
                "EXPECTED_PROJECT": str(checkout / "mcp-server"),
                "PROJECT_VERSION": version,
            }
            wheel = dist / f"dev_agent_toolkit_tools-{version}-py3-none-any.whl"
            for install in ("--mcp-server-install", "--uv-tool-install"):
                command = [str(launcher), install]
                with self.subTest(install=install, wheel="missing"):
                    result = subprocess.run(
                        command, cwd=root, env=env, capture_output=True, check=False
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertIn(
                        b"./dev-agent-toolkit --mcp-server-build", result.stderr
                    )
                    self.assertEqual(result.stdout, b"")

                wheel.touch()
                for options in ([], ["--force"]):
                    with self.subTest(install=install, options=options):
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
                            [
                                "tool",
                                "install",
                                "--managed-python",
                                *options,
                                str(wheel),
                            ],
                        )
                wheel.unlink()

    def test_help_only_advertises_server_build_commands(self) -> None:
        result = subprocess.run(
            [str(LAUNCHER), "--help"],
            capture_output=True,
            check=False,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("dev_agent_toolkit_tools（MCP Server）", result.stdout)
        self.assertIn("--mcp-server-build", result.stdout)
        self.assertIn("--mcp-server-install", result.stdout)
        self.assertNotIn("mcp-client", result.stdout)

    def test_python_lookup_failure_does_not_fall_back_to_installed_manager(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            uv = root / "uv"
            uv.write_text("#!/bin/bash\nexit 19\n", encoding="utf-8")
            uv.chmod(0o755)
            cli = root / "dev-agent-toolkit"
            cli.write_text("#!/bin/bash\nexit 99\n", encoding="utf-8")
            cli.chmod(0o755)
            result = subprocess.run(
                [str(LAUNCHER), "--skills-update", "--dry-run"],
                env={**os.environ, "PATH": f"{root}:/usr/bin:/bin"},
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 19, result.stderr)

    def test_document_operations_run_checkout_python_without_installing_tools(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            checkout = root / "checkout with spaces"
            checkout.mkdir()
            launcher = checkout / LAUNCHER.name
            shutil.copy2(LAUNCHER, launcher)
            uv = root / "uv"
            uv.write_text(
                "#!/bin/bash\n"
                'printf "%s\\0" "$@" >> "$CALL_LOG"\n'
                'printf "%s\\n" "$DOCUMENT_PYTHON"\n',
                encoding="utf-8",
            )
            python = root / "document python"
            python.write_text(
                '#!/bin/bash\nprintf "%s\\0" "$PYTHONPATH" "$@"\nexit 24\n',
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
            for operation, command, options in (
                ("--skills-install", ["skills", "install"], ["--target", "a b/*"]),
                ("--skills-update", ["skills", "update"], ["--dry-run"]),
                ("--skills-show", ["skills", "show"], []),
                ("--agents-install", ["agents", "update"], ["--help"]),
                (
                    "--agents-update",
                    ["agents", "update"],
                    ["--source", "a b/*;$(echo x)"],
                ),
                ("--agents-show", ["agents", "show"], []),
            ):
                with self.subTest(operation=operation):
                    log.write_bytes(b"")
                    result = subprocess.run(
                        ["/bin/bash", str(launcher), operation, *options],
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
                            str(checkout / "mcp-server"),
                            "-B",
                            "-P",
                            "-S",
                            "-m",
                            "dev_agent_toolkit_tools.cli",
                            "--source-root",
                            str(checkout),
                            *command,
                            *options,
                        ],
                    )

    def test_removed_options_are_rejected(self) -> None:
        for operation in (
            "--server",
            "--env-only",
            "--mcp-client-build",
            "--mcp-client-install",
            "--codex-mcp-client-install",
            "--mcp-client",
        ):
            with self.subTest(operation=operation):
                result = subprocess.run(
                    ["/bin/bash", str(LAUNCHER), operation],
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
                    "--skills-install",
                    "--target",
                    str(target),
                ],
                env={**os.environ, "PATH": str(root)},
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 127)
            self.assertFalse(target.exists())
