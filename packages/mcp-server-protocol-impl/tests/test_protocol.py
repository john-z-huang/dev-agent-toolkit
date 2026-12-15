import asyncio
import subprocess
import sys
from pathlib import Path
from typing import Any
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase

from mcp import Client, StdioServerParameters
from mcp.shared.exceptions import MCPError
from mcp_server_protocol_impl import (
    ServerPolicy,
    ToolSpec,
    create_mcp_server,
    register_tool,
    serialize_call_result,
    serialize_tool,
)
from pydantic import BaseModel


class LookupResult(BaseModel):
    ok: bool
    error_code: str


class ProtocolTests(IsolatedAsyncioTestCase):
    def test_untyped_contracts_are_rejected_before_registration(self):
        def untyped_input(value: dict) -> LookupResult:
            raise AssertionError

        def untyped_output(value: int) -> dict[str, str]:
            raise AssertionError

        class Nested(BaseModel):
            records: list[dict[str, Any]]

        def untyped_nested_field(value: int) -> Nested:
            raise AssertionError

        server = create_mcp_server("test")
        for service in (untyped_input, untyped_output, untyped_nested_field):
            with self.subTest(service=service.__name__), self.assertRaises(TypeError):
                register_tool(
                    server,
                    service,
                    ToolSpec(
                        description="Lookup",
                        parameter_descriptions={"value": "Lookup key"},
                    ),
                )

    async def test_missing_objects_are_protocol_errors(self):
        for mode, resource_code in (("auto", -32602), ("legacy", -32002)):
            async with Client(
                create_mcp_server("test"), mode=mode, cache=None
            ) as client:
                with self.subTest(mode=mode):
                    for method, name, code in (
                        (client.call_tool, "missing", -32602),
                        (client.get_prompt, "missing", -32602),
                        (client.read_resource, "memory://test/missing", resource_code),
                    ):
                        with (
                            self.subTest(method=method.__name__),
                            self.assertRaises(MCPError) as error,
                        ):
                            await method(name)
                        self.assertEqual(error.exception.code, code)

    async def test_async_tool_discovery_and_failure_paths(self):
        async def lookup(item: int) -> LookupResult:
            return LookupResult(ok=False, error_code="not_found")

        server = create_mcp_server(
            "catalog",
            policy=ServerPolicy(exact_arguments={"find": frozenset({"item"})}),
        )
        register_tool(
            server,
            lookup,
            ToolSpec(
                name="find",
                description="Find item",
                parameter_descriptions={"item": "Item ID"},
                meta={"source": "example"},
            ),
        )
        async with Client(server) as client:
            (tool,) = (await client.list_tools()).tools
            schema = serialize_tool(tool)
            self.assertEqual(schema["_meta"]["source"], "example")
            self.assertEqual(
                schema["inputSchema"]["properties"]["item"]["description"], "Item ID"
            )
            self.assertFalse(schema["inputSchema"]["additionalProperties"])
            self.assertEqual(
                set(schema["outputSchema"]["required"]), {"ok", "error_code"}
            )
            data = serialize_call_result(await client.call_tool("find", {"item": 42}))
            self.assertFalse(data["isError"])
            self.assertEqual(data["content"], [])
            self.assertEqual(
                data["structuredContent"], {"ok": False, "error_code": "not_found"}
            )
            for invalid in (
                {"item": "private-value"},
                {"item": 42, "extra": "private-value"},
            ):
                result = await client.call_tool("find", invalid)
                self.assertTrue(result.is_error)
                self.assertNotIn("private-value", str(result.content))

    async def test_standalone_wheel_over_stdio(self):
        member = Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as temp:
            home = Path(temp)
            python = home / "env/bin/python"

            def uv(*args):
                subprocess.run(["uv", *args], cwd=home, check=True, timeout=90)

            uv(
                "build",
                "--wheel",
                "--offline",
                "--no-build-isolation",
                "--python",
                sys.executable,
                "--out-dir",
                home,
                member,
            )
            (wheel,) = home.glob("mcp_server_protocol_impl-*.whl")
            uv("venv", "--offline", "--python", sys.executable, python.parents[1])
            uv("pip", "install", "--offline", "--python", python, wheel)
            params = StdioServerParameters(
                command=str(python),
                args=["-I", str(member / "tests/sample_server.py")],
                cwd=home,
            )
            async with asyncio.timeout(20), Client(params) as client:
                self.assertEqual(client.server_info.name, "example")
                (tool,) = (await client.list_tools()).tools
                self.assertEqual(tool.name, "greet")
                self.assertEqual(
                    tool.output_schema["properties"]["message"]["type"], "string"
                )
                result = await client.call_tool("greet", {"name": "Ada"})
                self.assertFalse(result.is_error, result.content)
                self.assertEqual(result.structured_content, {"message": "Hello, Ada"})
                self.assertEqual(result.content, [])
                (resource,) = (await client.list_resources()).resources
                self.assertEqual(resource.uri, "memory://example/guide")
                (block,) = (await client.read_resource(resource.uri)).contents
                self.assertEqual(block.text, "Welcome")
