"""Rebuild and run the standalone server wheel outside the checkout."""

import asyncio
import configparser
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path

from mcp import StdioServerParameters

from packages.cli.tests.test_skills_stdio import SOURCE, check_snapshot

ROOT = Path(__file__).resolve().parents[3]


class MCPDistributionTests(unittest.TestCase):
    def test_cli_options_do_not_start_stdio(self):
        project = tomllib.loads((ROOT / "packages/cli/pyproject.toml").read_text())[
            "project"
        ]
        for argument, code, expected in (
            ("--help", 0, "--version"),
            ("--version", 0, f"{project['name']} {project['version']}"),
            ("skills", 2, "skills"),
        ):
            with self.subTest(argument=argument):
                result = subprocess.run(
                    [sys.executable, "-m", "dev_agent_toolkit_cli", argument],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertIn(expected, result.stderr if code else result.stdout)

    def test_server_wheel_from_sdist(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            project = root / "checkout with spaces"
            package = project / "packages"
            shutil.copytree(
                ROOT / "packages",
                package,
                ignore=shutil.ignore_patterns(
                    ".venv", "__pycache__", ".ruff_cache", "dist"
                ),
            )
            scripts = project / "scripts"
            scripts.mkdir()
            shutil.copy2(ROOT / "scripts" / "build.sh", scripts)
            source = project / "skills"
            for original in SOURCE.glob("*/SKILL.md"):
                shutil.copytree(
                    original.parent,
                    source / original.parent.name,
                    ignore=shutil.ignore_patterns("__pycache__"),
                )
            github = source / "github-issues-and-pull-requests"
            entry = github / "SKILL.md"
            entry.write_bytes(
                entry.read_bytes().replace(
                    b"---\n", b"---\nmetadata:\n  revision: 'v2'\n", 1
                )
            )
            nested = github / "references/nested"
            nested.mkdir()
            (nested / "example.md").write_bytes("测试\r\n".encode())
            snapshot = {
                "dev_agent_toolkit_server/_skills/"
                + path.relative_to(source).as_posix(): path
                for path in source.rglob("*")
                if path.is_file()
            }
            (github / ".local.md").write_text("not part of the release")
            (github / "scripts/other.py").write_text("raise AssertionError()")

            def run(*argv):
                result = subprocess.run(
                    argv, cwd=root, text=True, capture_output=True, timeout=90
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return result.stdout.strip()

            run("git", "init", "-q", str(project))
            run(
                "git",
                "-C",
                str(project),
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.com",
                "commit",
                "--allow-empty",
                "-qm",
                "fixture",
            )
            commit = run("git", "-C", str(project), "rev-parse", "HEAD")
            # uv builds the wheel from the sdist in an isolated directory.
            run(
                "/bin/bash",
                str(scripts / "build.sh"),
                "--offline",
                "--no-build-isolation",
                "--python",
                sys.executable,
            )
            dist = project / "dist"
            (sdist,) = dist.glob("*.tar.gz")
            (wheel,) = dist.glob("*.whl")
            with tarfile.open(sdist) as archive:
                names = {name.partition("/")[2] for name in archive.getnames()}
                self.assertIn("git-commit.txt", names)
                self.assertTrue({"src/" + name for name in snapshot} <= names)
                self.assertFalse(
                    any(
                        name.startswith(
                            (
                                "skill-source/",
                                "skills/",
                                "scripts/",
                                ".agents/",
                                "tests/",
                                ".venv/",
                            )
                        )
                        for name in names
                    )
                )

            with zipfile.ZipFile(wheel) as archive:
                names = set(archive.namelist())
                (info,) = [
                    name.removesuffix("METADATA")
                    for name in names
                    if name.endswith(".dist-info/METADATA")
                ]
                self.assertEqual(
                    archive.read(info + "extra_metadata/git-commit.txt")
                    .decode()
                    .strip(),
                    commit,
                )
                entry_points = configparser.ConfigParser()
                entry_points.read_string(
                    archive.read(info + "entry_points.txt").decode()
                )
                self.assertEqual(
                    dict(entry_points["console_scripts"]),
                    {"dev-agent-toolkit-tools": "dev_agent_toolkit_cli:main"},
                )
                self.assertNotIn(
                    "Requires-Dist: dev-agent-toolkit-",
                    archive.read(info + "METADATA").decode(),
                )
                expected = set(snapshot)
                for name, path in snapshot.items():
                    self.assertEqual(archive.read(name), path.read_bytes())
                for src in package.glob("*/src"):
                    for path in src.glob("dev_agent_toolkit_*/**/*"):
                        if path.suffix in {".py", ".json"}:
                            expected.add(path.relative_to(src).as_posix())
                self.assertEqual(
                    {name for name in names if not name.startswith(info)}, expected
                )
                self.assertTrue(
                    {"commit_draft.py", "skill_installation.py"}.isdisjoint(
                        Path(name).name for name in names
                    )
                )

            home = root / "isolated"
            home.mkdir()
            bin_dir = home / "venv/bin"
            run(
                "uv",
                "venv",
                "--offline",
                "--python",
                sys.executable,
                str(bin_dir.parent),
            )
            run(
                "uv",
                "pip",
                "install",
                "--offline",
                "--python",
                str(bin_dir / "python"),
                str(wheel),
            )
            server = StdioServerParameters(
                command=str(bin_dir / "dev-agent-toolkit-tools"),
                cwd=home,
                env={"HOME": str(home), "PYTHONPATH": "", "PYTHONNOUSERSITE": "1"},
            )
            asyncio.run(check_snapshot(self, server, source, set(snapshot.values())))

    def test_server_dependencies_cover_bundled_packages(self):
        package = ROOT / "packages"
        project = tomllib.loads((package / "cli" / "pyproject.toml").read_text())[
            "project"
        ]
        for path in (
            package / "server/pyproject.toml",
            package / "tools/pyproject.toml",
        ):
            member = tomllib.loads(path.read_text())["project"]
            self.assertNotIn("scripts", member)
            for requirement in member["dependencies"]:
                if not requirement.startswith("dev-agent-toolkit-"):
                    self.assertIn(requirement, project["dependencies"], member["name"])
