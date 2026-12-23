"""Refresh the generated common parts of the independently usable Skills."""

from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skills"
CONTRACT_HEADING = "## 适用条件\n"


def split_contract(text: str) -> tuple[str, str]:
    """按独占一行的公共标题分开手写说明和公共指令。"""
    introduction, heading, body = text.partition(f"\n{CONTRACT_HEADING}")
    return introduction, heading.removeprefix("\n") + body


def generated_files(root: Path = ROOT) -> Iterator[tuple[Path, bytes]]:
    shared = root / "_shared"
    contract = (shared / "contract.md").read_text(encoding="utf-8")
    if not contract.startswith(CONTRACT_HEADING):
        raise ValueError(
            f"Expected {CONTRACT_HEADING.strip()} in {shared / 'contract.md'}"
        )
    hooks = {
        path.name: path.read_bytes() for path in sorted((shared / "hooks").glob("*.md"))
    }
    for entry in sorted(root.glob("*/SKILL.md")):
        introduction, _ = split_contract(entry.read_text(encoding="utf-8"))
        yield entry, f"{introduction.rstrip()}\n\n{contract}".encode()
        for name, data in hooks.items():
            yield entry.parent / "hooks" / name, data


if __name__ == "__main__":
    for path, data in generated_files():
        path.write_bytes(data)
