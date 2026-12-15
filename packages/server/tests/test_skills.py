from unittest import TestCase
from unittest.mock import patch

from dev_agent_toolkit_server import skill_files
from dev_agent_toolkit_server.skills import load_skills


class SkillSelectionTests(TestCase):
    def test_duplicate_roots_are_rejected(self):
        with (
            patch.object(skill_files, "SKILL_NAMES", ("local-mcp-tools",) * 2),
            self.assertRaisesRegex(ValueError, "duplicate"),
        ):
            load_skills()
