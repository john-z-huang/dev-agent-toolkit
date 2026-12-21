"""Bind the public Python handlers directly, without an MCP server or transport."""

import asyncio
import inspect
from dataclasses import dataclass
from typing import get_type_hints

from mcp_server_register.registration import Tool
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    TypeAdapter,
    ValidationError,
    create_model,
)


class InputError(Exception):
    """Only fixed diagnostics may cross the command line error boundary."""


@dataclass(frozen=True)
class LocalTool:
    tool: Tool
    inputs: type[BaseModel]
    output: TypeAdapter[object]

    @classmethod
    def bind(cls, tool: Tool) -> "LocalTool":
        service = tool.service
        hints = get_type_hints(service, include_extras=True)
        parameters = inspect.signature(service).parameters
        fields = {
            name: (
                hints[name],
                Field(
                    default=... if param.default is param.empty else param.default,
                    description=tool.parameter_descriptions[name],
                ),
            )
            for name, param in parameters.items()
        }
        # ty 无法区分动态字段名与 create_model 的保留关键字。全部签名与发布的 Schema 逐项对测。
        inputs = create_model(  # ty: ignore[no-matching-overload]
            f"{service.__name__}Arguments",
            __config__=ConfigDict(extra="forbid", allow_inf_nan=False),
            **fields,
        )
        return cls(tool, inputs, TypeAdapter(hints["return"]))

    def schema(self) -> dict[str, object]:
        return {
            "name": self.tool.service.__name__,
            "description": self.tool.description,
            "inputSchema": self.inputs.model_json_schema(),
            "outputSchema": {"type": "object", **self.output.json_schema()},
        }

    async def call(self, arguments: dict[str, JsonValue]) -> bytes:
        try:
            inputs = self.inputs.model_validate(arguments)
        except ValidationError:
            raise InputError("invalid_arguments") from None
        # 只展开顶层字段，保留函数所需的嵌套模型与默认值。
        kwargs = {key: getattr(inputs, key) for key in self.inputs.model_fields}
        # 同步工具可能用 asyncio.run 校验提交快照，不能在 CLI 事件循环中直接执行。
        service = self.tool.service
        if inspect.iscoroutinefunction(service):
            result = service(**kwargs)
        else:
            result = await asyncio.to_thread(service, **kwargs)
        if inspect.isawaitable(result):
            result = await result
        validated = self.output.validate_python(result, by_alias=True, by_name=True)
        return self.output.dump_json(validated, by_alias=True)
