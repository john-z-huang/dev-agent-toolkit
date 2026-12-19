"""Discover offline tests for the workspace, repository scripts and Skill."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_tests(loader, suite, pattern):
    for module in (
        "packages/dev-toolkits-cli",
        "packages/mcp-server-protocol-impl",
        "packages/mcp-server-register",
        "packages/mcp-server-tools",
        "scripts",
        "skills",
    ):
        suite.addTests(
            loader.discover(
                str(ROOT / module / "tests"),
                pattern=pattern or "test*.py",
                top_level_dir=str(ROOT),
            )
        )
    return suite


if __name__ == "__main__":
    unittest.main()
