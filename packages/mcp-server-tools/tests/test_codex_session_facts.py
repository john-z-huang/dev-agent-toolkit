from __future__ import annotations

import unittest

from .codex_session_fixtures import source
from mcp_server_tools.memory.codex_session_facts import CodexSessionSource


class SessionSourceTests(unittest.TestCase):
    A = "00000000-0000-4000-8000-000000000001"
    B = "00000000-0000-4000-8000-000000000002"

    def test_source_link_validation_and_id_consistency(self) -> None:
        bad_links = [
            f"codex://user@threads/{self.A}",
            f"codex://threads/{self.A}?x=1",
            f"codex://threads/{self.A}#part",
            f"codex://threads/{self.A}/extra",
            f"codex://threads/{self.A}/",
            f" codex://threads/{self.A}",
            f"codex://threads/{self.A} ",
            f"codex://threads/{self.A}\n",
            f"codex://threads/{self.A}\t",
            "codex://threads/not-a-uuid",
            f"https://threads/{self.A}",
        ]
        for link in bad_links:
            with self.subTest(link=link), self.assertRaises(ValueError):
                CodexSessionSource(source_link=link)
        with self.assertRaisesRegex(ValueError, "不一致"):
            CodexSessionSource(
                source_link=f"codex://threads/{self.A}", thread_id=self.B
            )
        with self.assertRaisesRegex(ValueError, "标准 UUID"):
            CodexSessionSource(source_link=f"codex://threads/{self.A}", thread_id="bad")

    def test_timestamps_require_timezone_and_ended_not_before_created(self) -> None:
        for bad in (
            "2026-01-01T00:00:00",
            "NaN",
            "2026-13-01T00:00:00Z",
            "2026-01-01T00:00:00.1234567Z",
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                source(self.A, created_at=bad)
        with self.assertRaisesRegex(ValueError, "不能早于"):
            source(
                self.A,
                created_at="2026-01-02T00:00:00Z",
                ended_at="2026-01-01T23:59:59Z",
            )

    def test_source_normalizes_timezone_and_rejects_unknown_time_fields(self) -> None:
        item = source(self.A, created_at="2025-12-31T16:00:00-08:00")
        self.assertEqual(item.created_at, "2026-01-01T00:00:00Z")
        self.assertEqual(item.thread_id, self.A)
        with self.assertRaises(ValueError):
            CodexSessionSource(
                source_link=f"codex://threads/{self.A}",
                created_at="2026-01-01T00:00:00Z",
                updated_at="2027-01-01T00:00:00Z",
            )


if __name__ == "__main__":
    unittest.main()
