"""Local single-call and line-oriented CLI for the shared tool catalog."""

import argparse
import asyncio
import json
import sys
from importlib.metadata import version
from typing import BinaryIO, NoReturn

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

from mcp_server_tools import UV_TOOL_NAME
from .dispatch import InputError, LocalTool
from mcp_server_register.registration import tool_catalog

PROGRAM = "dev-toolkits-cli"


class SessionCall(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    tool: str
    arguments: dict[str, JsonValue] = Field(default_factory=dict)


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse 的默认错误可能包含用户传入的敏感原文。
        raise InputError("invalid_options")


class Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            raise InputError("duplicate_option")
        setattr(namespace, self.dest, values)


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = Parser(
        prog=PROGRAM,
        description="按名称直接运行本地工具，标准输出为 JSON。联网和写入以工具说明为准。",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version(UV_TOOL_NAME)}"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="列出所有工具名")
    schema = commands.add_parser("schema", help="查看工具原文及输入输出 Schema")
    schema.add_argument("tool")
    call = commands.add_parser("call", help="执行一次工具调用", allow_abbrev=False)
    call.add_argument("tool")
    call.add_argument(
        "--json",
        action=Once,
        metavar="OBJECT",
        help="顶层 JSON 参数对象，- 表示从标准输入读取",
    )
    call.add_argument(
        "--arg",
        action="append",
        default=[],
        metavar="KEY=TEXT",
        help="添加文本参数，可重复，嵌套字段用点分隔",
    )
    pipe = call.add_mutually_exclusive_group()
    pipe.add_argument(
        "--stdin",
        action=Once,
        metavar="KEY",
        help="把标准输入原文填入指定字段，保留换行",
    )
    pipe.add_argument(
        "--stdin-json",
        action=Once,
        metavar="KEY",
        help="把标准输入解析为一个 JSON 值填入指定字段",
    )
    commands.add_parser(
        "session",
        help="在同一进程内逐行调用，供多轮草稿使用",
        description='每行输入一个 {"tool":"工具名","arguments":{}}，每次输出一行业务结果。EOF 结束。',
    )
    return parser.parse_args(argv)


def _unique(pairs: list[tuple[str, JsonValue]]) -> dict[str, JsonValue]:
    result: dict[str, JsonValue] = {}
    for key, value in pairs:
        if key in result:
            raise InputError("duplicate_argument")
        result[key] = value
    return result


def _invalid_constant(value: str) -> NoReturn:
    raise InputError("invalid_json")


def _decode(text: str) -> JsonValue:
    try:
        return json.loads(
            text, object_pairs_hook=_unique, parse_constant=_invalid_constant
        )
    except (ValueError, RecursionError):
        raise InputError("invalid_json") from None


def _put(arguments: dict[str, JsonValue], path: str, value: JsonValue) -> None:
    *parents, key = path.split(".")
    if not key or not all(parents):
        raise InputError("invalid_field")
    for parent in parents:
        child = arguments.setdefault(parent, {})
        if not isinstance(child, dict):
            raise InputError("conflicting_arguments")
        arguments = child
    if key in arguments:
        raise InputError("duplicate_argument")
    arguments[key] = value


def _arguments(options: argparse.Namespace, stream: BinaryIO) -> dict[str, JsonValue]:
    arguments: dict[str, JsonValue] = {}
    if options.json is not None:
        source = options.json
        if source == "-":
            if options.stdin is not None or options.stdin_json is not None:
                raise InputError("multiple_stdin")
            source = stream.read().decode("utf-8")
        data = _decode(source)
        if not isinstance(data, dict):
            raise InputError("expected_object")
        arguments = data
    for item in options.arg:
        key, sep, text = item.partition("=")
        if not sep:
            raise InputError("invalid_field")
        _put(arguments, key, text)
    if options.stdin is not None:
        _put(arguments, options.stdin, stream.read().decode("utf-8"))
    if options.stdin_json is not None:
        _put(arguments, options.stdin_json, _decode(stream.read().decode("utf-8")))
    return arguments


async def _run(options: argparse.Namespace, stream: BinaryIO, output: BinaryIO) -> None:
    catalog = tool_catalog()
    bound: dict[str, LocalTool] = {}

    def lookup(name: str) -> LocalTool:
        if name not in catalog:
            raise InputError("unknown_tool")
        if name not in bound:
            bound[name] = LocalTool.bind(catalog[name])
        return bound[name]

    if options.command == "session":
        for line in stream:
            try:
                call = SessionCall.model_validate(_decode(line.decode("utf-8")))
            except ValidationError:
                raise InputError("invalid_session_call") from None
            result = await lookup(call.tool).call(call.arguments)
            output.write(result + b"\n")
            output.flush()
        return
    if options.command == "call":
        result = await lookup(options.tool).call(_arguments(options, stream))
    else:
        data = (
            list(catalog)
            if options.command == "list"
            else lookup(options.tool).schema()
        )
        result = json.dumps(data, ensure_ascii=False).encode("utf-8")
    output.write(result + b"\n")


def main(argv: list[str] | None = None) -> int:
    try:
        asyncio.run(_run(_parse(argv), sys.stdin.buffer, sys.stdout.buffer))
        return 0
    except (InputError, UnicodeDecodeError) as error:
        code = str(error) if isinstance(error, InputError) else "invalid_utf8"
        print(json.dumps({"error": code}), file=sys.stderr)
        return 2
    except Exception:
        # 工具或序列化异常可能含有输入、路径、服务地址或凭据。
        print('{"error": "tool_error"}', file=sys.stderr)
        return 1
