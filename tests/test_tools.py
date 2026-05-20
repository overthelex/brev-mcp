"""Tests for brev_mcp.tools — tool registration and handler validation."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from brev_mcp.models import CloudProvider, Workspace
from brev_mcp.tools import tool_models
from tests.conftest import WORKSPACE_JSON

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

EXPECTED_TOOLS = {
    "get_instance_types",
    "create_workspace",
    "list_workspaces",
    "get_workspace",
    "start_workspace",
    "stop_workspace",
    "reset_workspace",
    "delete_workspace",
    "filter_instance_types",
}


def _make_workspace() -> Workspace:
    return Workspace.model_validate(WORKSPACE_JSON)


# ---------------------------------------------------------------------------
# Tool registration
# ---------------------------------------------------------------------------


class TestToolRegistration:
    def test_all_eight_tools_are_registered(self) -> None:
        assert set(tool_models.keys()) == EXPECTED_TOOLS

    def test_each_tool_model_has_tool_and_call_tool(self) -> None:
        for name, model in tool_models.items():
            assert model.tool is not None, f"{name}: missing tool"
            assert model.call_tool is not None, f"{name}: missing call_tool"
            assert callable(model.call_tool), f"{name}: call_tool is not callable"

    def test_tool_names_match_registry_keys(self) -> None:
        for key, model in tool_models.items():
            assert model.tool.name == key, f"Tool name mismatch for key '{key}'"

    def test_get_instance_types_requires_cloud_provider(self) -> None:
        schema = tool_models["get_instance_types"].tool.inputSchema
        assert "cloud_provider" in schema["required"]

    def test_create_workspace_requires_name_cloud_provider_instance_type(self) -> None:
        schema = tool_models["create_workspace"].tool.inputSchema
        required = schema["required"]
        assert "name" in required
        assert "cloud_provider" in required
        assert "instance_type" in required

    def test_get_workspace_requires_workspace_id(self) -> None:
        schema = tool_models["get_workspace"].tool.inputSchema
        assert "workspace_id" in schema["required"]

    def test_start_workspace_requires_workspace_id(self) -> None:
        schema = tool_models["start_workspace"].tool.inputSchema
        assert "workspace_id" in schema["required"]

    def test_stop_workspace_requires_workspace_id(self) -> None:
        schema = tool_models["stop_workspace"].tool.inputSchema
        assert "workspace_id" in schema["required"]

    def test_reset_workspace_requires_workspace_id(self) -> None:
        schema = tool_models["reset_workspace"].tool.inputSchema
        assert "workspace_id" in schema["required"]

    def test_delete_workspace_requires_workspace_id(self) -> None:
        schema = tool_models["delete_workspace"].tool.inputSchema
        assert "workspace_id" in schema["required"]

    def test_list_workspaces_has_no_required_fields(self) -> None:
        schema = tool_models["list_workspaces"].tool.inputSchema
        # No required fields — the key may be absent or empty
        assert schema.get("required", []) == []

    def test_cloud_provider_enum_values_in_get_instance_types_schema(self) -> None:
        schema = tool_models["get_instance_types"].tool.inputSchema
        enum_values = schema["properties"]["cloud_provider"]["enum"]
        for provider in CloudProvider:
            assert provider.value in enum_values

    def test_create_workspace_cloud_provider_enum_matches_cloud_provider(self) -> None:
        schema = tool_models["create_workspace"].tool.inputSchema
        enum_values = schema["properties"]["cloud_provider"]["enum"]
        for provider in CloudProvider:
            assert provider.value in enum_values


# ---------------------------------------------------------------------------
# Handler: missing required argument raises ValueError
# ---------------------------------------------------------------------------


class TestHandlerValidation:
    async def test_get_instance_types_missing_cloud_provider(self) -> None:
        handler = tool_models["get_instance_types"].call_tool
        with pytest.raises(ValueError, match="cloud_provider"):
            await handler({})

    async def test_get_instance_types_invalid_cloud_provider(self) -> None:
        handler = tool_models["get_instance_types"].call_tool
        with pytest.raises((ValueError, KeyError)):
            await handler({"cloud_provider": "unknown-provider"})

    async def test_create_workspace_missing_name(self) -> None:
        handler = tool_models["create_workspace"].call_tool
        with pytest.raises(ValueError, match="missing required arguments"):
            await handler({"cloud_provider": "aws", "instance_type": "g5.xlarge"})

    async def test_create_workspace_missing_cloud_provider(self) -> None:
        handler = tool_models["create_workspace"].call_tool
        with pytest.raises(ValueError, match="missing required arguments"):
            await handler({"name": "ws", "instance_type": "g5.xlarge"})

    async def test_create_workspace_missing_instance_type(self) -> None:
        handler = tool_models["create_workspace"].call_tool
        with pytest.raises(ValueError, match="missing required arguments"):
            await handler({"name": "ws", "cloud_provider": "aws"})

    async def test_get_workspace_missing_id(self) -> None:
        handler = tool_models["get_workspace"].call_tool
        with pytest.raises(ValueError, match="workspace_id"):
            await handler({})

    async def test_start_workspace_missing_id(self) -> None:
        handler = tool_models["start_workspace"].call_tool
        with pytest.raises(ValueError, match="workspace_id"):
            await handler({})

    async def test_stop_workspace_missing_id(self) -> None:
        handler = tool_models["stop_workspace"].call_tool
        with pytest.raises(ValueError, match="workspace_id"):
            await handler({})

    async def test_reset_workspace_missing_id(self) -> None:
        handler = tool_models["reset_workspace"].call_tool
        with pytest.raises(ValueError, match="workspace_id"):
            await handler({})

    async def test_delete_workspace_missing_id(self) -> None:
        handler = tool_models["delete_workspace"].call_tool
        with pytest.raises(ValueError, match="workspace_id"):
            await handler({})


# ---------------------------------------------------------------------------
# Handler: happy-path with mocked API layer
# ---------------------------------------------------------------------------


class TestHandlerHappyPath:
    async def test_list_workspaces_tool_returns_text_content(
        self, env_credentials: None
    ) -> None:
        ws = _make_workspace()
        with patch("brev_mcp.tools.api.list_workspaces", new=AsyncMock(return_value=[ws])):
            result = await tool_models["list_workspaces"].call_tool({})
        assert len(result) == 1
        assert result[0].type == "text"
        data = json.loads(result[0].text)
        assert isinstance(data, list)
        assert data[0]["id"] == "ws-123"

    async def test_get_workspace_tool_returns_json(
        self, env_credentials: None
    ) -> None:
        ws = _make_workspace()
        with patch("brev_mcp.tools.api.get_workspace", new=AsyncMock(return_value=ws)):
            result = await tool_models["get_workspace"].call_tool({"workspace_id": "ws-123"})
        assert result[0].type == "text"
        data = json.loads(result[0].text)
        assert data["id"] == "ws-123"

    async def test_start_workspace_tool_returns_status(
        self, env_credentials: None
    ) -> None:
        ws = _make_workspace()
        with patch("brev_mcp.tools.api.start_workspace", new=AsyncMock(return_value=ws)):
            result = await tool_models["start_workspace"].call_tool({"workspace_id": "ws-123"})
        assert result[0].type == "text"
        data = json.loads(result[0].text)
        assert data["id"] == "ws-123"
        assert "status" in data

    async def test_stop_workspace_tool_returns_status(
        self, env_credentials: None
    ) -> None:
        ws = _make_workspace()
        with patch("brev_mcp.tools.api.stop_workspace", new=AsyncMock(return_value=ws)):
            result = await tool_models["stop_workspace"].call_tool({"workspace_id": "ws-123"})
        assert result[0].type == "text"
        data = json.loads(result[0].text)
        assert data["id"] == "ws-123"

    async def test_delete_workspace_tool_returns_status(
        self, env_credentials: None
    ) -> None:
        ws = _make_workspace()
        with patch("brev_mcp.tools.api.delete_workspace", new=AsyncMock(return_value=ws)):
            result = await tool_models["delete_workspace"].call_tool({"workspace_id": "ws-123"})
        assert result[0].type == "text"
        data = json.loads(result[0].text)
        assert data["id"] == "ws-123"

    async def test_reset_workspace_tool_returns_status(
        self, env_credentials: None
    ) -> None:
        ws = _make_workspace()
        with patch("brev_mcp.tools.api.reset_workspace", new=AsyncMock(return_value=ws)):
            result = await tool_models["reset_workspace"].call_tool({"workspace_id": "ws-123"})
        assert result[0].type == "text"
        data = json.loads(result[0].text)
        assert data["id"] == "ws-123"
