"""Command-line entry point for the stdio server."""

from argparse import ArgumentParser
from importlib.metadata import version

PROGRAM = "dev-agent-toolkit-tools"


def main(argv: list[str] | None = None) -> None:
    parser = ArgumentParser(
        prog=PROGRAM,
        description="通过标准输入输出启动 MCP Server。",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version(PROGRAM)}"
    )
    parser.parse_args(argv)

    # Help, version and invalid arguments do not initialize any tools.
    from dev_agent_toolkit_server import create_server

    create_server().run(transport="stdio")
