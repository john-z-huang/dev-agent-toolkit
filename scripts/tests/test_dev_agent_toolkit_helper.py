from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

LAUNCHER = Path(__file__).resolve().parents[2] / "dev-agent-toolkit-helper"


@unittest.skipUnless(Path("/bin/bash").is_file(), "requires Bash")
class ToolkitHelperTests(unittest.TestCase):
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
                str(LAUNCHER.parent / "packages" / "dev-toolkits-cli"),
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
            (dist / "dev_toolkits_cli-2.3.3-py3-none-any.whl").touch()
            version = "2.3.4rc1"
            env = {
                **os.environ,
                "PATH": f"{root}:/usr/bin:/bin",
                "EXPECTED_PROJECT": str(checkout / "packages" / "dev-toolkits-cli"),
                "PROJECT_VERSION": version,
            }
            wheel = dist / f"dev_toolkits_cli-{version}-py3-none-any.whl"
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
                self.assertIn(f"/bin/bash ./{LAUNCHER.name} ", result.stdout)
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
