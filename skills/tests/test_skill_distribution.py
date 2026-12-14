from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[2]


class SkillDistributionTests(unittest.TestCase):
    def assert_skill_links(self, source: Path, shipped: dict[str, bytes]) -> None:
        """核对安装快照中的相对链接。"""
        for name, data in shipped.items():
            if not name.endswith(".md"):
                continue
            for link in re.findall(r"\]\(([^)]+)\)", data.decode()):
                url = urlsplit(link)
                if url.scheme or not url.path:
                    continue
                linked = (source / name).parent / unquote(url.path)
                self.assertTrue(linked.resolve().is_relative_to(source), (name, link))
                self.assertTrue(linked.exists(), (name, link))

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

    def test_skill_script_installs_and_updates_from_checkout(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            project = root / "checkout with spaces"
            source = project / "skills" / "dev-agent-toolkit"
            shutil.copytree(ROOT / "skills" / "dev-agent-toolkit", source)
            (project / "packages" / "cli").mkdir(parents=True)
            shutil.copy2(
                ROOT / "packages" / "cli" / "pyproject.toml",
                project / "packages" / "cli",
            )
            scripts = project / "scripts"
            scripts.mkdir()
            for name in ("skills.sh", "skill_installation.py"):
                shutil.copy2(ROOT / "scripts" / name, scripts)
            target = root / "skill home" / "dev-agent-toolkit"

            def run(action, *options, expected=0):
                result = subprocess.run(
                    [
                        "/bin/bash",
                        str(scripts / "skills.sh"),
                        action,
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
                p.relative_to(source).as_posix(): p.read_bytes()
                for p in source.rglob("*.md")
            }
            for script in (
                "scripts/github_draft.py",
                "scripts/validate_github_draft.py",
            ):
                expected_files[script] = (source / script).read_bytes()
            self.assertEqual(shipped, expected_files)
            self.assertIn("hooks/index.md", shipped)
            self.assertIn("hooks/recovery.md", shipped)
            self.assertIn("references/git-hooks.md", shipped)
            # 宿主兼容规则必须随 Skill 安装，不依赖仓库根 AGENTS.md。
            skill_text = shipped["SKILL.md"].decode()
            self.assertIn("## 宿主审批兼容", skill_text)
            self.assertIn("写入审批以当前宿主的权限和配置为准", skill_text)
            self.assertIn("## 项目 MCP 调用", skill_text)
            self.assertIn("mcp-client-cli", skill_text)
            self.assertNotIn("hooks/install-codex-mcp.md", shipped)
            self.assertNotIn("hooks/install-pi-mcp.md", shipped)
            self.assertIn(
                "### 本地 MCP Client 环境传递与排查",
                shipped["references/openai-workflow-tools.md"].decode(),
            )
            self.assertIn(
                "## 宿主适用范围",
                shipped["references/session-facts.md"].decode(),
            )
            self.assertIn("无需安装或模拟其他宿主的机制", skill_text)
            self.assertNotIn("AGENTS.md", shipped)
            self.assertIn(
                "../SKILL.md#宿主审批兼容",
                shipped["references/mcp-tools.md"].decode(),
            )
            self.assertFalse(any(name.startswith("workflows/") for name in shipped))
            metadata = yaml.safe_load(shipped["SKILL.md"].decode().split("---", 2)[1])
            self.assertEqual(metadata["name"], "dev-agent-toolkit")
            self.assertTrue(metadata["description"].strip())
            self.assertEqual(
                manifest["files"],
                {
                    name: hashlib.sha256(data).hexdigest()
                    for name, data in shipped.items()
                },
            )
            self.assert_skill_links(source, shipped)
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
