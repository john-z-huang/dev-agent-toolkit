from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from runpy import run_path
from urllib.parse import unquote, urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[2]
SELECTOR = Path("packages/mcp-server-register/src/mcp_server_register/skill_files.py")
CATALOG = run_path(str(ROOT / SELECTOR))["skill_files"](ROOT / "skills")


class SkillDistributionTests(unittest.TestCase):
    def test_only_reviewed_scripts_are_distributed_to_their_own_skill(self):
        select = run_path(str(ROOT / SELECTOR))["skill_files"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in CATALOG:
                directory = root / name
                (directory / "scripts").mkdir(parents=True)
                (directory / "SKILL.md").touch()
                (directory / "scripts/commit-review.sh").touch()
                (directory / "scripts/commit-review_compatible.sh").touch()
                (directory / "scripts/unknown.sh").touch()
            for name, files in select(root).items():
                self.assertNotIn("scripts/unknown.sh", files)
                self.assertEqual(
                    "scripts/commit-review_compatible.sh" in files,
                    name == "git-repository-workflows",
                )
                self.assertEqual(
                    "scripts/commit-review.sh" in files,
                    name == "git-repository-workflows",
                )

    def assert_skill_links(self, source: Path, shipped: dict[str, bytes]) -> None:
        """核对安装快照中的相对链接。"""
        for name, data in shipped.items():
            if not name.endswith(".md"):
                continue
            for link in re.findall(r"\]\(([^)]+)\)", data.decode()):
                url = urlsplit(link)
                if url.scheme:
                    continue
                linked = (
                    (source / name).parent / unquote(url.path)
                    if url.path
                    else source / name
                )
                self.assertTrue(linked.resolve().is_relative_to(source), (name, link))
                relative = linked.resolve().relative_to(source).as_posix()
                self.assertIn(relative, shipped, (name, link))
                if url.fragment:
                    headings = re.findall(
                        r"^#+ +(.+)$", shipped[relative].decode(), re.MULTILINE
                    )
                    slugs = {
                        re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-")
                        for heading in headings
                    }
                    self.assertIn(unquote(url.fragment), slugs, (name, link))

    def assert_no_agents_links(self, documents: dict[str, bytes]) -> None:
        """交付内容不得链接或引用只用于仓库开发的 .agents/ 文档。"""
        for name, data in documents.items():
            if not name.endswith(".md"):
                continue
            text = data.decode()
            for match in re.finditer(r"\.agents/", text):
                # ~/.agents/skills 与 $HOME/.agents/skills 是用户的 Skill 安装目标。
                prefix = text[max(0, match.start() - 6) : match.start()]
                if prefix.endswith(("~/", "$HOME/")):
                    continue
                context = text[max(0, match.start() - 20) : match.end() + 20]
                self.fail(f"{name} 引用了仓库 .agents/: {context!r}")

    def assert_no_global_manager(self, names: list[str]) -> None:
        for name in names:
            self.assertNotIn(
                Path(name).name,
                {
                    "global-instructions-source.md",
                    "codex-global.md",
                    "global_agents.py",
                    "install-global-agents.md",
                },
                name,
            )

    def test_sync_replaces_only_the_shared_section(self):
        from scripts.sync_skill_contracts import generated_files, split_contract

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = root / "example/SKILL.md"
            entry.parent.mkdir()
            source = root / "_shared/contract.md"
            source.parent.mkdir()
            intro = "# 示例\n\n## 适用条件说明\n\n保留手写内容。"
            entry.write_text(intro)
            for body in ("初版", "修订", "修订"):
                contract = f"## 适用条件\n\n{body}\n"
                source.write_text(contract)
                data = dict(generated_files(root))[entry]
                self.assertEqual(data.decode(), f"{intro}\n\n{contract}")
                self.assertEqual(
                    split_contract(data.decode()), (intro + "\n", contract)
                )
                entry.write_bytes(data)
            source.write_text("## 未知标题\n")
            with self.assertRaises(ValueError):
                list(generated_files(root))

    def test_shell_runtime_skill_only_distributes_entry_and_hooks(self):
        self.assertEqual(
            set(CATALOG["shell-commands-and-runtimes"]),
            {
                "SKILL.md",
                "hooks/environment.md",
                "hooks/recovery.md",
                "hooks/completion.md",
            },
        )

    def test_lint_format_references_are_separate_from_runtime(self):
        files = CATALOG["code-lint-format"]
        for path, commands in {
            "references/python.md": (
                "ruff format --check",
                "ruff check --no-fix",
                "ty check",
            ),
            "references/node.md": ("prettier --write", "eslint .", "tsc --noEmit"),
        }.items():
            self.assertIn(f"({path})", files["SKILL.md"].read_text())
            for command in commands:
                self.assertIn(command, files[path].read_text())
        for path in CATALOG["shell-commands-and-runtimes"].values():
            self.assertNotRegex(
                path.read_text(), r"格式化|静态检查|Ruff|Prettier|ESLint"
            )

    def test_shared_hook_identifiers_match_distributed_content(self):
        for name, files in CATALOG.items():
            entry = files["SKILL.md"].read_text()
            for hook in ("completion.md", "recovery.md"):
                data = files[f"hooks/{hook}"].read_bytes()
                digest = hashlib.sha256(data).hexdigest()[:16]
                self.assertIn(f"`{hook}={digest}`", entry, name)

    def test_common_contracts_and_independent_hooks(self):
        generate = run_path(str(ROOT / "scripts/sync_skill_contracts.py"))[
            "generated_files"
        ]
        for path, expected in generate():
            self.assertEqual(path.read_bytes(), expected, path)
        domains = {
            "local-cli-tools": ["hooks/local-cli.md"],
            "local-mcp-tools": [
                "hooks/install-skill.md",
                "hooks/install-tooling.md",
                "hooks/updated-local-mcp.md",
            ],
            "git-repository-workflows": ["hooks/git-commit.md", "hooks/worktree.md"],
            "github-issues-and-pull-requests": ["hooks/github-delivery.md"],
            "code-analysis-and-editing": [
                "hooks/code-understanding.md",
                "hooks/project-change.md",
            ],
            "project-versioning": ["hooks/project-version.md"],
            "shell-commands-and-runtimes": ["hooks/environment.md"],
            "code-lint-format": ["hooks/lint-format.md"],
            "api-input-review-and-content-generation": ["hooks/external-api.md"],
            "session-history": ["hooks/session-facts.md"],
        }
        self.assertEqual(CATALOG.keys(), domains.keys())
        for skill, hooks in domains.items():
            entry = CATALOG[skill]["SKILL.md"].read_text()
            self.assertEqual(entry.count("\n## 适用条件\n"), 1, skill)
            self.assertNotIn("<!--", entry, skill)
            self.assertIn("所有适用 Hook", entry)
            self.assertIn("只重查受影响条件", entry)
            self.assertIn("条件缺失、拒绝、审核失败", entry)
            self.assertIn("不得换工具绕过", entry)
            for hook in [*hooks, "hooks/recovery.md", "hooks/completion.md"]:
                self.assertIn(f"({hook})", entry, skill)
                text = CATALOG[skill][hook].read_text()
                for condition in ("进入", "执行", "离开", "重新进入"):
                    self.assertIn(f"## {condition}条件", text, hook)
        self.assertLessEqual(
            CATALOG["local-mcp-tools"]["SKILL.md"].stat().st_size, 4096
        )

    def test_local_cli_references_cover_every_method_verbatim(self):
        from mcp_server_register.registration import tool_catalog
        from scripts.sync_cli_skill import generated_files

        files = CATALOG["local-cli-tools"]
        entry = files["SKILL.md"].read_text()
        sections = {}
        for path, expected in generated_files():
            relative = f"references/{path.name}"
            self.assertIn(f"({relative})", entry)
            self.assertEqual(files[relative].read_bytes(), expected, path)
            self.assertNotIn(b"<!--", expected, path)
            for section in expected.decode().split("\n## ")[1:]:
                name, body = section.split("\n", 1)
                self.assertNotIn(name, sections)
                sections[name] = body
        tools = tool_catalog()
        self.assertEqual(sections.keys(), tools.keys())
        for name, tool in tools.items():
            self.assertIn(tool.description, sections[name])
            for text in tool.parameter_descriptions.values():
                self.assertIn(text, sections[name])

    def test_skill_script_installs_and_updates_from_checkout(self):
        for skill in CATALOG:
            with self.subTest(skill=skill):
                self.check_single_install(skill)

    def check_single_install(self, skill):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            project = root / "checkout with spaces"
            source = project / "skills" / skill
            shutil.copytree(
                ROOT / "skills" / skill,
                source,
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            (project / SELECTOR).parent.mkdir(parents=True)
            shutil.copy2(ROOT / SELECTOR, project / SELECTOR)
            (project / "packages" / "dev-toolkits").mkdir(parents=True)
            shutil.copy2(
                ROOT / "packages" / "dev-toolkits" / "pyproject.toml",
                project / "packages" / "dev-toolkits",
            )
            scripts = project / "scripts"
            scripts.mkdir()
            for name in ("skills.sh", "skills_compatible.sh", "skill_installation.py"):
                shutil.copy2(ROOT / "scripts" / name, scripts)
            target = root / "skill home" / skill

            def run(action, *options, expected=0):
                result = subprocess.run(
                    [
                        "/bin/bash",
                        str(scripts / "skills.sh"),
                        action,
                        "--name",
                        skill,
                        "--target",
                        str(target),
                        *options,
                    ],
                    cwd=root,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(
                    result.returncode, expected, result.stdout + result.stderr
                )
                return json.loads(result.stderr if expected else result.stdout)

            run("install", "--dry-run")
            self.assertFalse(target.parent.exists())
            run("install")
            show = run("show")
            self.assertEqual(show["target"], str(target))
            self.assertEqual(show["installed_version"], show["package_version"])
            run("install", expected=1)
            marker = ".dev-agent-toolkit-skill.json"
            manifest = json.loads((target / marker).read_text())
            shipped = {
                p.relative_to(target).as_posix(): p.read_bytes()
                for p in target.rglob("*")
                if p.is_file() and p.name != marker
            }
            self.assert_no_global_manager(list(shipped))
            expected_files = {
                name: path.read_bytes() for name, path in CATALOG[skill].items()
            }
            self.assertEqual(shipped, expected_files)
            if skill == "github-issues-and-pull-requests":
                self.assertTrue(
                    {
                        "scripts/github_draft.py",
                        "scripts/validate_github_draft.py",
                        "assets/pr.md",
                        "assets/issue.md",
                    }
                    <= shipped.keys()
                )
            elif skill == "git-repository-workflows":
                self.assertEqual(
                    {p for p in shipped if p.startswith(("scripts/", "assets/"))},
                    {"scripts/commit-review.sh", "scripts/commit-review_compatible.sh"},
                )
            else:
                self.assertFalse(
                    any(path.startswith(("scripts/", "assets/")) for path in shipped)
                )
            # 宿主兼容规则必须随 Skill 安装，不依赖仓库根 AGENTS.md。
            skill_text = shipped["SKILL.md"].decode()
            self.assertIn("## 宿主审批兼容", skill_text)
            self.assertIn("写入审批以当前宿主的权限和配置为准", skill_text)
            self.assertIn("## 项目 MCP 调用", skill_text)
            self.assertIn("mcp-client-cli", skill_text)
            self.assertIn("无需安装或模拟其他宿主的机制", skill_text)
            self.assertNotIn("AGENTS.md", shipped)
            self.assertFalse(any(name.startswith("workflows/") for name in shipped))
            metadata = yaml.safe_load(shipped["SKILL.md"].decode().split("---", 2)[1])
            self.assertEqual(metadata["name"], skill)
            self.assertTrue(metadata["description"].strip())
            self.assertEqual(
                manifest["files"],
                {
                    name: hashlib.sha256(data).hexdigest()
                    for name, data in shipped.items()
                },
            )
            self.assert_skill_links(target, shipped)
            self.assert_no_agents_links(shipped)
            before = shipped["SKILL.md"]
            (source / "SKILL.md").write_bytes(before + b"\nUpdated snapshot.\n")
            run("update", "--dry-run")
            self.assertEqual((target / "SKILL.md").read_bytes(), before)
            self.assertEqual(run("update")["status"], "updated")
            self.assertEqual(
                (target / "SKILL.md").read_bytes(), (source / "SKILL.md").read_bytes()
            )
            self.assertEqual(run("update")["status"], "unchanged")
            (target / "user-notes.md").write_text("keep this")
            run("update", expected=1)
            self.assertEqual((target / "user-notes.md").read_text(), "keep this")
