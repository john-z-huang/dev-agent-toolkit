"""Build MCP tool signatures without changing the service's execution model."""

import inspect
from collections.abc import Mapping
from dataclasses import dataclass
from functools import wraps
from operator import getitem
from types import UnionType
from typing import (
    Annotated,
    Any,
    Protocol,
    TypeVar,
    Union,
    get_args,
    get_origin,
    get_type_hints,
)

from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, JsonValue, RootModel
from typing_extensions import is_typeddict

_T = TypeVar("_T")


class _ObjectResult(RootModel[_T]):
    """Keep a union of records at the wire root, without an SDK 'result' wrapper."""

    model_config = ConfigDict(json_schema_extra={"type": "object"})


def _check_type(annotation: Any, path: str, seen: set[Any]) -> None:
    origin = get_origin(annotation)
    if origin is Annotated:
        _check_type(get_args(annotation)[0], path, seen)
        return
    if annotation in (Any, object, dict, list, inspect.Signature.empty):
        raise TypeError(f"{path} requires an explicit type")
    if annotation in seen:
        return
    seen.add(annotation)
    if is_typeddict(annotation):
        fields = get_type_hints(annotation)
    elif isinstance(annotation, type) and issubclass(annotation, BaseModel):
        fields = {
            name: field.annotation for name, field in annotation.model_fields.items()
        }
    else:
        for arg in get_args(annotation):
            _check_type(arg, path, seen)
        return
    for name, field_type in fields.items():
        _check_type(field_type, f"{path}.{name}", seen)


def _output_type(annotation: Any, name: str) -> Any:
    _check_type(annotation, name, set())
    union = get_origin(annotation) in (Union, UnionType)
    for record in get_args(annotation) if union else (annotation,):
        if is_typeddict(record) and record.__required_keys__:
            continue
        if (
            isinstance(record, type)
            and issubclass(record, BaseModel)
            and any(field.is_required() for field in record.model_fields.values())
        ):
            continue
        raise TypeError(f"{name} must return a model with required business fields")
    return _ObjectResult.__class_getitem__(annotation) if union else annotation


class ToolHandler(Protocol):
    @property
    def __name__(self) -> str: ...

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...


@dataclass(frozen=True, kw_only=True)
class ToolSpec:
    """Discovery information supplied by the application for one handler."""

    description: str
    parameter_descriptions: Mapping[str, str]
    name: str | None = None
    annotations: ToolAnnotations | None = None
    meta: dict[str, JsonValue] | None = None


def register_tool(server: MCPServer, service: ToolHandler, spec: ToolSpec) -> None:
    """合并领域参数说明，并保留 MCP 对协程函数的识别和等待能力。"""
    service_name = spec.name or service.__name__
    descriptions = spec.parameter_descriptions
    signature = inspect.signature(service, follow_wrapped=False)
    type_hints = get_type_hints(service, include_extras=True)
    for key, parameter in signature.parameters.items():
        _check_type(
            type_hints.get(key, parameter.annotation), f"{service_name}.{key}", set()
        )
    output = _output_type(
        type_hints.get("return", signature.return_annotation), service_name
    )
    if set(descriptions) != set(signature.parameters):
        raise ValueError(
            f"MCP parameter descriptions do not match {service_name} signature"
        )
    # 参数类型在运行时解析，供 MCP 从 Annotated 中提取说明。
    parameters = [
        parameter.replace(
            annotation=getitem(
                Annotated,
                (
                    type_hints[parameter.name],
                    Field(description=descriptions[parameter.name]),
                ),
            )
        )
        for parameter in signature.parameters.values()
    ]

    # MCP 根据包装器本身判断执行方式；仅使用 wraps 的同步包装器不能替代协程。
    if inspect.iscoroutinefunction(service):

        @wraps(service)
        async def adapter(*args: Any, **kwargs: Any) -> Any:
            return await service(*args, **kwargs)
    else:

        @wraps(service)
        def adapter(*args: Any, **kwargs: Any) -> Any:
            return service(*args, **kwargs)

    adapter_signature = signature.replace(
        parameters=parameters,
        return_annotation=output,
    )
    setattr(adapter, "__signature__", adapter_signature)
    server.add_tool(
        adapter,
        name=service_name,
        structured_output=True,
        description=spec.description,
        annotations=spec.annotations,
        meta=spec.meta,
    )
