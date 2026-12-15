from unittest import TestCase
from unittest.mock import patch

from mcp_server_register import skill_files
from mcp_server_register.skills import load_skills


class SkillSelectionTests(TestCase):
    def test_duplicate_roots_are_rejected(self):
        with (
            patch.object(skill_files, "SKILL_NAMES", ("local-mcp-tools",) * 2),
            self.assertRaisesRegex(ValueError, "duplicate"),
        ):
            load_skills()
