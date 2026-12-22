"""Rebuild and run the standalone server wheel outside the checkout."""

import asyncio
import configparser
import json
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

from .test_skills_stdio import SOURCE, check_snapshot

ROOT = Path(__file__).resolve().parents[3]
PACKAGES = {
    "dev-toolkits": "dev_toolkits_cli",
    "mcp-server-register": "mcp_server_register",
    "mcp-server-tools": "mcp_server_tools",
    "mcp-server-protocol-impl": "mcp_server_protocol_impl",
}


class MCPDistributionTests(unittest.TestCase):
    def test_workspace_versions_match_release_and_lock(self):
        package = ROOT / "packages"
        versions = {
            name: tomllib.loads((package / name / "pyproject.toml").read_text())[
                "project"
            ]["version"]
            for name in PACKAGES
        }
        release = versions["dev-toolkits"]
        self.assertEqual(versions, dict.fromkeys(PACKAGES, release))
        lock = tomllib.loads((package / "uv.lock").read_text())
        locked = {
            entry["name"]: entry["version"]
            for entry in lock["package"]
            if entry["name"] in PACKAGES
        }
        self.assertEqual(locked, versions)

    def test_cli_options_do_not_start_stdio(self):
        project = tomllib.loads(
            (ROOT / "packages/dev-toolkits/pyproject.toml").read_text()
        )["project"]
        for argument, code, expected in (
            ("--help", 0, "--version"),
            ("--version", 0, f"dev-toolkits-mcp-server-cli {project['version']}"),
            ("skills", 2, "skills"),
        ):
            with self.subTest(argument=argument):
                result = subprocess.run(
                    [sys.executable, "-m", "dev_toolkits_mcp_server_cli", argument],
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
                "mcp_server_register/_skills/"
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
            version = tomllib.loads(
                (package / "dev-toolkits/pyproject.toml").read_text()
            )["project"]["version"]
            self.assertEqual(sdist.name, f"dev_toolkits-{version}.tar.gz")
            self.assertEqual(wheel.name, f"dev_toolkits-{version}-py3-none-any.whl")
            with tarfile.open(sdist) as archive:
                names = {name.partition("/")[2] for name in archive.getnames()}
                self.assertIn("git-commit.txt", names)
                for module in (*PACKAGES.values(), "dev_toolkits_mcp_server_cli"):
                    self.assertIn(f"src/{module}/__init__.py", names)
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
                    {
                        "dev-toolkits-cli": "dev_toolkits_cli:main",
                        "dev-toolkits-mcp-server-cli": "dev_toolkits_mcp_server_cli:main",
                    },
                )
                metadata = archive.read(info + "METADATA").decode()
                self.assertIn("Name: dev-toolkits\n", metadata)
                for member in PACKAGES:
                    self.assertNotIn(f"Requires-Dist: {member}", metadata)
                expected = set(snapshot)
                for name, path in snapshot.items():
                    self.assertEqual(archive.read(name), path.read_bytes())
                for member, module in (
                    *PACKAGES.items(),
                    ("dev-toolkits", "dev_toolkits_mcp_server_cli"),
                ):
                    src = package / member / "src"
                    for path in (src / module).rglob("*"):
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
                command=str(bin_dir / "dev-toolkits-mcp-server-cli"),
                cwd=home,
                env={"HOME": str(home), "PYTHONPATH": "", "PYTHONNOUSERSITE": "1"},
            )
            local = str(bin_dir / "dev-toolkits-cli")
            self.assertEqual(len(json.loads(run(local, "list"))), 45)
            info = json.loads(run(local, "call", "get_mcp_server_build_info"))
            self.assertEqual(info["git_commit"], commit)
            self.assertEqual(info["server_version"], version)
            self.assertEqual(run(local, "--version"), f"dev-toolkits-cli {version}")
            self.assertEqual(
                run(server.command, "--version"),
                f"dev-toolkits-mcp-server-cli {version}",
            )
            asyncio.run(check_snapshot(self, server, source, set(snapshot.values())))

    def test_server_dependencies_cover_bundled_packages(self):
        package = ROOT / "packages"
        projects = {
            name: tomllib.loads((package / name / "pyproject.toml").read_text())[
                "project"
            ]
            for name in PACKAGES
        }
        for member, config in projects.items():
            self.assertEqual(config["name"], member)
        project = projects.pop("dev-toolkits")
        internal = {member["name"] for member in projects.values()}
        for name, member in projects.items():
            self.assertNotIn("scripts", member)
            if name in {"mcp-server-register", "mcp-server-tools"}:
                self.assertIn("mcp-server-protocol-impl", member["dependencies"])
            else:
                self.assertTrue(internal.isdisjoint(member["dependencies"]))
            for requirement in member["dependencies"]:
                if requirement not in internal:
                    self.assertIn(requirement, project["dependencies"], member["name"])
