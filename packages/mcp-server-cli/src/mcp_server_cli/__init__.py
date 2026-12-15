"""Command-line entry point for the stdio server."""

from argparse import ArgumentParser
from importlib.metadata import version

PROGRAM = "dev-agent-toolkit-tools"
DISTRIBUTION = "mcp-server-cli"


def main(argv: list[str] | None = None) -> None:
    parser = ArgumentParser(
        prog=PROGRAM,
        description="通过标准输入输出启动 MCP Server。",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version(DISTRIBUTION)}"
    )
    parser.parse_args(argv)

    # Help, version and invalid arguments do not initialize any tools.
    from mcp_server_register import run_server

    run_server()
