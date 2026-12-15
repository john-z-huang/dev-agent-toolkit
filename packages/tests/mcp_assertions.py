from unittest import IsolatedAsyncioTestCase


def tool_json(result) -> dict:
    assert not result.is_error, result.content
    assert result.content == []
    assert isinstance(result.structured_content, dict)
    return result.structured_content


class MCPTestCase(IsolatedAsyncioTestCase):
    def assert_described_properties(self, schema: dict, tool_name: str) -> None:
        for property_schema in schema.get("properties", {}).values():
            self.assertTrue(
                property_schema.get("description"), (tool_name, property_schema)
            )
        for value in schema.values():
            if isinstance(value, dict):
                self.assert_described_properties(value, tool_name)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        self.assert_described_properties(item, tool_name)
