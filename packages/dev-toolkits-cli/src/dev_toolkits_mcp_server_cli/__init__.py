"""Command-line entry point for the stdio server."""

from argparse import ArgumentParser
from importlib.metadata import version

from mcp_server_tools import SERVER_COMMAND, UV_TOOL_NAME


def main(argv: list[str] | None = None) -> None:
    parser = ArgumentParser(
        prog=SERVER_COMMAND,
        description="通过标准输入输出启动 MCP Server。",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version(UV_TOOL_NAME)}"
    )
    parser.parse_args(argv)

    # Help, version and invalid arguments do not initialize any tools.
    from mcp_server_register import run_server

    run_server()
