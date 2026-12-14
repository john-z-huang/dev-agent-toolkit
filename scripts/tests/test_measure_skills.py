"""Exercise the measurement client against a paginated list, including cursor ""."""

import json
import unittest
from unittest.mock import patch

from scripts import measure_skills


class SkillPaginationTests(unittest.TestCase):
    def test_empty_cursor_is_a_page_token(self):
        first = {"skills": list(range(6)), "nextCursor": ""}
        last = {"skills": [6]}
        with patch.object(measure_skills, "cli", side_effect=[first, last]) as client:
            self.assertEqual(
                list(measure_skills.pages("server", "session-id")), [first, last]
            )
        self.assertEqual(
            [json.loads(call.args[-1]) for call in client.call_args_list],
            [{}, {"cursor": ""}],
        )
        for call in client.call_args_list:
            self.assertEqual(
                call.args[:5],
                ("request", "server", "skills/list", "--session", "session-id"),
            )
