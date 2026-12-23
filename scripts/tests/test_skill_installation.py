from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "skill_installation.py"
spec = importlib.util.spec_from_file_location("skill_installation", SCRIPT)
assert spec and spec.loader
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)


def bundle(version="1", text=b"# Test Skill\n"):
    payload = {"SKILL.md": text, "references/guide.md": b"guide\n"}
    manifest = {
        "schema": 1,
        "owner": service.OWNER,
        "skill": service.SKILL,
        "version": version,
        "files": {
            name: hashlib.sha256(data).hexdigest() for name, data in payload.items()
        },
    }
    return manifest, payload


class SkillInstallationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.target = self.root / "skills" / service.SKILL
        self.bundle_patch = patch.object(
            service, "_checkout_bundle", return_value=bundle()
        )
        self.bundle_patch.start()
        self.addCleanup(self.bundle_patch.stop)

    def manage(self, action, **kwargs):
        return service.manage_skill(action, str(self.target), **kwargs)

    def test_lifecycle_explicit_update_and_idempotency(self):
        self.assertEqual(self.manage("show")["status"], "not_installed")
        self.assertEqual(self.manage("install")["status"], "installed")
        old = (self.target / "SKILL.md").read_bytes()
        with self.assertRaises(service.SkillError):
            self.manage("install")
        self.assertEqual(self.manage("update")["status"], "unchanged")
        with patch.object(
            service, "_checkout_bundle", return_value=bundle("2", b"new")
        ):
            self.assertEqual(self.manage("show")["installed_version"], "1")
            self.assertEqual((self.target / "SKILL.md").read_bytes(), old)
            self.manage("update", dry_run=True)
            self.assertEqual((self.target / "SKILL.md").read_bytes(), old)
            self.assertEqual(self.manage("update")["status"], "updated")
            self.assertEqual(self.manage("show")["installed_version"], "2")

    def test_preview_has_no_side_effects(self):
        self.manage("install", dry_run=True)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_legacy_owner_migrates_on_update_only(self):
        self.manage("install")
        marker = self.target / service.MARKER
        manifest = json.loads(marker.read_bytes())
        self.assertEqual(manifest["owner"], "dev-toolkits")
        for owner in ("dev-agent-toolkit-tools", "dev-toolkits-cli"):
            with self.subTest(owner=owner):
                manifest["owner"] = owner
                marker.write_bytes(service._manifest_bytes(manifest))
                self.assertEqual(self.manage("show")["status"], "installed")
                self.manage("update", dry_run=True)
                self.assertEqual(json.loads(marker.read_bytes()), manifest)
                self.assertEqual(self.manage("update")["status"], "updated")
                self.assertEqual(
                    json.loads(marker.read_bytes())["owner"], "dev-toolkits"
                )
                self.assertEqual(self.manage("update")["status"], "unchanged")

    def test_checkout_install_and_update_use_current_source(self):
        checkout = self.root / "checkout"
        project = checkout / "packages" / "dev-toolkits"
        source = checkout / "skills" / service.SKILL
        project.mkdir(parents=True)
        source.mkdir(parents=True)
        (project / "pyproject.toml").write_text('[project]\nversion = "2.3.4"\n')
        document = source / "SKILL.md"
        document.write_bytes(b"---\nname: local-mcp-tools\n---\n# Checkout skill\n")

        self.bundle_patch.stop()
        preview = self.manage("install", source_root=checkout, dry_run=True)
        self.assertEqual(preview["package_version"], "2.3.4")
        self.assertFalse(self.target.exists())
        self.manage("install", source_root=checkout)
        self.assertEqual((self.target / "SKILL.md").read_bytes(), document.read_bytes())

        document.write_bytes(
            b"---\nname: local-mcp-tools\n---\n# Updated checkout skill\n"
        )
        self.assertEqual(
            self.manage("update", source_root=checkout)["status"], "updated"
        )
        self.assertEqual((self.target / "SKILL.md").read_bytes(), document.read_bytes())
        self.assertEqual(
            self.manage("update", source_root=checkout)["status"], "unchanged"
        )
        document.write_bytes(
            b"---\nname: local-mcp-tools\n---\n# Checkout skill\n\n[broken](missing.md)\n"
        )
        with self.assertRaisesRegex(service.SkillError, "内部链接"):
            self.manage("update", source_root=checkout)
        self.assertEqual(
            (self.target / "SKILL.md").read_bytes(),
            b"---\nname: local-mcp-tools\n---\n# Updated checkout skill\n",
        )

    def test_batch_reuses_preflight_sources_only_within_one_call(self):
        self.bundle_patch.stop()
        with (
            patch.object(Path, "home", return_value=self.root),
            patch.object(
                service, "_checkout_bundle", wraps=service._checkout_bundle
            ) as load,
        ):
            for count, action in enumerate(("install", "update"), start=1):
                service.manage_selection(
                    action, None, name=None, all_skills=True, dry_run=False
                )
                self.assertEqual(load.call_count, count * len(service.SKILL_NAMES))

    def test_all_replaces_monolithic_installation_with_independent_skills(self):
        self.bundle_patch.stop()
        with patch.object(Path, "home", return_value=self.root):
            base = self.root / ".agents/skills"
            root = base / "dev-agent-toolkit"
            root.mkdir(parents=True)
            manifest, payload = bundle()
            manifest["skill"] = "dev-agent-toolkit"
            service._write_skill_stage(root, payload, manifest)
            (root / "SKILL.md").write_text("edited old instructions")
            before = service._snapshot(root)

            def all_skills(action, preview=False):
                return service.manage_selection(
                    action, None, name=None, all_skills=True, dry_run=preview
                )["skills"]

            preview = all_skills("install", True)
            self.assertCountEqual(
                [item["skill"] for item in preview], service.SKILL_NAMES
            )
            self.assertEqual(preview[0]["replace_directory"], str(root))
            self.assertEqual(service._snapshot(root), before)
            self.assertEqual(list(base.iterdir()), [root])
            with (
                patch.object(
                    service, "_publish", side_effect=service.SkillError("failed")
                ),
                self.assertRaises(service.SkillError),
            ):
                all_skills("install")
            self.assertEqual(service._snapshot(root), before)
            self.assertTrue(
                all(item["status"] == "installed" for item in all_skills("install"))
            )
            self.assertEqual({p for p in base.iterdir() if p.is_dir()}, {root})
            self.assertEqual(
                {p.name for p in root.iterdir()}, {"SKILL.md", *service.SKILL_NAMES}
            )
            self.assertEqual(
                [item["target"] for item in all_skills("show")],
                [item["target"] for item in preview],
            )
            navigation = (root / "SKILL.md").read_text()
            self.assertIn("name: dev-agent-toolkit", navigation)
            for name in service.SKILL_NAMES:
                self.assertIn(f"({name}/SKILL.md)", navigation)
                child = root / name
                self.assertEqual(
                    (child / "SKILL.md").read_bytes(),
                    (service.ROOT / "skills" / name / "SKILL.md").read_bytes(),
                )
                self.assertTrue((child / "hooks/completion.md").is_file())
            self.assertTrue(
                all(item["status"] == "unchanged" for item in all_skills("update"))
            )

    def test_unmanaged_monolith_is_replaced_only_at_the_default_location(self):
        with patch.object(Path, "home", return_value=self.root):
            root = self.root / ".agents/skills/dev-agent-toolkit"
            root.mkdir(parents=True)
            entry = root / "SKILL.md"
            entry.write_text("---\nname: other-skill\n---\n")
            with self.assertRaises(service.SkillError):
                service.manage_skill("install")
            entry.write_text("---\nname: dev-agent-toolkit\n---\n# Old toolkit\n")
            (root / "old.md").write_text("old resource")
            with self.assertRaises(service.SkillError):
                service.manage_skill("install", str(root))
            self.assertTrue((root / "old.md").exists())
            service.manage_skill("install")
            self.assertEqual(
                {p.name for p in root.iterdir()}, {"SKILL.md", service.SKILL}
            )

    def test_single_install_extends_navigation_without_touching_siblings(self):
        self.bundle_patch.stop()
        with patch.object(Path, "home", return_value=self.root):
            root = self.root / ".agents/skills/dev-agent-toolkit"
            service.manage_skill("install")
            name = "git-repository-workflows"
            self.assertNotIn(name, (root / "SKILL.md").read_text())
            sibling = root / service.SKILL / "SKILL.md"
            sibling.write_text("local edit")
            result = service.manage_skill("install", name=name)
            self.assertEqual(result["target"], str(root / name))
            self.assertIn(f"({name}/SKILL.md)", (root / "SKILL.md").read_text())
            self.assertIn(
                f"({service.SKILL}/SKILL.md)", (root / "SKILL.md").read_text()
            )
            with self.assertRaisesRegex(service.SkillError, "其他 Skill"):
                service.manage_skill("update", str(root / name))
            self.assertEqual(
                service.manage_skill("update", name=name)["status"], "unchanged"
            )
            self.assertEqual(sibling.read_text(), "local edit")

    def test_default_selection_and_explicit_single_target(self):
        self.bundle_patch.stop()
        with patch.object(Path, "home", return_value=self.root):

            def select(action, target=None, name=None, preview=False):
                return service.manage_selection(
                    action, target, name=name, all_skills=False, dry_run=preview
                )

            preview = select("install", preview=True)
            self.assertEqual(
                [item["skill"] for item in preview["skills"]], list(service.SKILL_NAMES)
            )
            self.assertFalse((self.root / ".agents").exists())
            for action in ("install", "show", "update"):
                items = select(action)["skills"]
                self.assertEqual(
                    [item["skill"] for item in items], list(service.SKILL_NAMES)
                )
            self.assertEqual(
                select("show", name="code-lint-format")["skill"], "code-lint-format"
            )
            self.assertEqual(
                select("install", str(self.target))["skill"], service.SKILL
            )

    def test_partial_install_never_overwrites_or_fills_missing_by_default(self):
        self.bundle_patch.stop()
        with patch.object(Path, "home", return_value=self.root):
            root = self.root / ".agents/skills/dev-agent-toolkit"
            service.manage_selection(
                "install", None, name=service.SKILL, all_skills=False, dry_run=False
            )
            before = service._snapshot(root)
            for action in ("install", "update"):
                with self.assertRaisesRegex(service.SkillError, "show --all"):
                    service.manage_selection(
                        action, None, name=None, all_skills=False, dry_run=False
                    )
                self.assertEqual(before, service._snapshot(root))

    def test_all_preflights_every_target_before_install(self):
        self.bundle_patch.stop()
        with patch.object(Path, "home", return_value=self.root):
            base = self.root / ".agents/skills/dev-agent-toolkit"
            unmanaged = base / service.SKILL_NAMES[-1]
            unmanaged.mkdir(parents=True)
            for target in (None, str(base)):
                with self.assertRaises(service.SkillError):
                    service.manage_selection(
                        "install", target, name=None, all_skills=True, dry_run=False
                    )
            self.assertEqual(list(base.iterdir()), [unmanaged])

    def test_existing_unknown_empty_and_nonempty_directories_are_preserved(self):
        self.target.mkdir(parents=True)
        with self.assertRaises(service.SkillError):
            self.manage("install")
        (self.target / "SKILL.md").write_text("old development version")
        for action in ("install", "update", "show"):
            with self.subTest(action=action):
                with self.assertRaises(service.SkillError):
                    self.manage(action)
                self.assertEqual(
                    (self.target / "SKILL.md").read_text(), "old development version"
                )

    def test_default_install_and_update_use_skill_name_as_directory(self):
        expected = self.root / ".agents/skills/dev-agent-toolkit" / service.SKILL
        with patch.object(Path, "home", return_value=self.root):
            result = service.manage_skill("install", dry_run=True)
            self.assertEqual(result["target"], str(expected))
            self.assertFalse(expected.parent.exists())
            service.manage_skill("install")
            self.assertEqual(service.manage_skill("show")["target"], str(expected))
            with patch.object(
                service, "_checkout_bundle", return_value=bundle("2", b"new snapshot")
            ):
                service.manage_skill("update")
            self.assertEqual((expected / "SKILL.md").read_bytes(), b"new snapshot")

    def test_git_checkout_target_and_ancestor_are_refused(self):
        self.target.mkdir(parents=True)
        (self.target / ".git").mkdir()
        with self.assertRaises(service.SkillError):
            self.manage("update")
        (self.root / ".git").write_text("gitdir: elsewhere")
        with self.assertRaises(service.SkillError):
            service.manage_skill("install", str(self.root / "new"))

    def test_traversal_and_symlink_target_and_ancestor_are_refused(self):
        self.target.parent.mkdir()
        self.target.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(service.SkillError):
            self.manage("install")
        link = self.root / "link"
        link.symlink_to(self.target.parent, target_is_directory=True)
        with self.assertRaises(service.SkillError):
            service.manage_skill("install", str(link / "new"))
        with self.assertRaises(service.SkillError):
            service.manage_skill("install", str(self.root / "missing" / ".." / "new"))

    def test_modified_extra_missing_and_special_contents_block_update(self):
        changes = (
            "modified",
            "missing",
            "extra",
            "empty_dir",
            "symlink",
            "hardlink",
            "fifo",
        )
        for index, change in enumerate(changes):
            with self.subTest(change=change):
                target = self.root / str(index)
                service.manage_skill("install", str(target))
                guide = target / "references" / "guide.md"
                if change == "modified":
                    guide.write_text("user edit")
                elif change == "missing":
                    guide.unlink()
                elif change == "extra":
                    (target / "extra").write_text("user file")
                elif change == "empty_dir":
                    (target / "empty").mkdir()
                elif change == "symlink":
                    guide.unlink()
                    guide.symlink_to(self.root / "external")
                elif change == "hardlink":
                    os.link(guide, self.root / "external")
                elif change == "fifo":
                    os.mkfifo(target / "pipe")
                with self.assertRaises(service.SkillError):
                    service.manage_skill("update", str(target))
                self.assertTrue(target.exists())

    def test_failure_before_atomic_publish_keeps_old_installation(self):
        self.manage("install")
        before = service._snapshot(self.target)
        with (
            patch.object(service, "_checkout_bundle", return_value=bundle("2", b"new")),
            patch.object(
                service, "_publish", side_effect=service.SkillError("simulated failure")
            ),
            self.assertRaises(service.SkillError),
        ):
            self.manage("update")
        self.assertEqual(service._snapshot(self.target), before)

    def test_racing_first_install_does_not_replace_newly_created_target(self):
        publish = service._publish

        def competing_install(source, target, *, exchange):
            target.mkdir()
            (target / "user-file").write_text("preserve concurrent content")
            publish(source, target, exchange=exchange)

        with (
            patch.object(service, "_publish", side_effect=competing_install),
            self.assertRaises(service.SkillError),
        ):
            self.manage("install")
        self.assertEqual(
            (self.target / "user-file").read_text(), "preserve concurrent content"
        )
        self.assertFalse((self.target / "SKILL.md").exists())

    def test_interrupt_after_swap_leaves_complete_new_target(self):
        self.manage("install")
        publish = service._publish

        def interrupted(*args, **kwargs):
            publish(*args, **kwargs)
            raise KeyboardInterrupt

        with (
            patch.object(service, "_checkout_bundle", return_value=bundle("2", b"new")),
            patch.object(service, "_publish", side_effect=interrupted),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.manage("update")
        self.assertEqual(self.manage("show")["installed_version"], "2")
        self.assertEqual((self.target / "SKILL.md").read_bytes(), b"new")

    def test_external_edit_before_swap_is_rejected_and_preserved(self):
        self.manage("install")
        installed = service._installed

        def edit_when_staged(path):
            result = installed(path)
            if path != self.target:
                (self.target / "SKILL.md").write_text("external edit")
            return result

        with (
            patch.object(service, "_checkout_bundle", return_value=bundle("2", b"new")),
            patch.object(service, "_installed", side_effect=edit_when_staged),
            self.assertRaises(service.SkillError),
        ):
            self.manage("update")
        self.assertEqual((self.target / "SKILL.md").read_text(), "external edit")

    def test_external_special_file_during_swap_is_preserved_and_rolled_back(self):
        self.manage("install")
        publish = service._publish

        def edit_before_swap(source, target, *, exchange):
            if not (target / "pipe").exists():
                os.mkfifo(target / "pipe")
            publish(source, target, exchange=exchange)

        with (
            patch.object(service, "_checkout_bundle", return_value=bundle("2", b"new")),
            patch.object(service, "_publish", side_effect=edit_before_swap),
            self.assertRaises(service.SkillError),
        ):
            self.manage("update")
        self.assertTrue((self.target / "pipe").exists())
        self.assertEqual(
            (self.target / "SKILL.md").read_bytes(), bundle()[1]["SKILL.md"]
        )

    def test_cooperating_process_lock_blocks_a_second_writer(self):
        self.target.parent.mkdir()
        with (
            service._lock(self.target),
            self.assertRaisesRegex(service.SkillError, "另一个"),
        ):
            self.manage("install")
        self.assertFalse(self.target.exists())

    def test_unknown_platform_has_no_writes(self):
        with (
            patch.object(service.sys, "platform", "win32"),
            self.assertRaises(service.SkillError),
        ):
            self.manage("install")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_untrusted_manifest_paths_and_schema_are_refused(self):
        original, _ = bundle()
        for name in (
            "../escape.md",
            "/absolute.md",
            "a/../../escape.md",
            "a\\b.md",
            "./test.md",
            ".git/config.md",
            "a\x00.md",
        ):
            data = {**original, "files": {**original["files"], name: "a" * 64}}
            with self.subTest(name=name), self.assertRaises(service.SkillError):
                service._manifest(json.dumps(data).encode())
        with self.assertRaises(service.SkillError):
            service._manifest(b"not json")
        with self.assertRaises(service.SkillError):
            service._manifest(b"\xff")
        with self.assertRaises(service.SkillError):
            service.manage_skill("install", "bad\x00path")


if __name__ == "__main__":
    unittest.main()
