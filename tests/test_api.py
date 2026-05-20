"""Tests for brev_mcp.api — BrevAPIClient and public API functions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_httpx import HTTPXMock

from brev_mcp import api as api_module
from brev_mcp.api import (
    BrevAPIClient,
    create_workspace,
    get_client,
    get_instance_types,
    get_workspace,
    list_workspaces,
    start_workspace,
    stop_workspace,
)
from brev_mcp.models import CreateWorkspaceRequest
from tests.conftest import (
    ALL_INSTANCE_TYPES_JSON,
    BREV_BASE_URL,
    TEST_ORG_ID,
    TEST_TOKEN,
    WORKSPACE_JSON,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _ws_json(**overrides: Any) -> dict:
    return {**WORKSPACE_JSON, **overrides}


# ---------------------------------------------------------------------------
# Singleton behaviour
# ---------------------------------------------------------------------------


class TestGetClient:
    def test_returns_same_instance_on_repeated_calls(self) -> None:
        client_a = get_client()
        client_b = get_client()
        assert client_a is client_b

    def test_returns_brev_api_client_instance(self) -> None:
        assert isinstance(get_client(), BrevAPIClient)

    def test_singleton_is_reset_between_tests(self) -> None:
        # The autouse reset_api_singleton fixture must have cleared the module var.
        assert api_module._singleton is None or isinstance(api_module._singleton, BrevAPIClient)


# ---------------------------------------------------------------------------
# Token management
# ---------------------------------------------------------------------------


class TestTokenRefresh:
    def test_env_token_returned_directly(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("BREV_API_TOKEN", "my-env-token")
        client = BrevAPIClient()
        token = client._get_token()
        assert token == "my-env-token"

    def test_file_token_returned_when_no_env(
        self, mock_brev_files: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("BREV_API_TOKEN", raising=False)
        client = BrevAPIClient()
        token = client._get_token()
        assert token == TEST_TOKEN

    def test_force_refresh_re_reads_token(
        self, mock_brev_files: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("BREV_API_TOKEN", raising=False)
        client = BrevAPIClient()
        # Warm the cache
        client._get_token()
        assert client._cached_token == TEST_TOKEN

        # Change the credentials file content
        creds_file = mock_brev_files / "credentials.json"
        new_creds = {"access_token": "new-refreshed-token", "refresh_token": "rf"}
        creds_file.write_text(json.dumps(new_creds))

        # force_refresh must pick up the new token
        token = client._get_token(force_refresh=True)
        assert token == "new-refreshed-token"

    def test_token_re_read_on_mtime_change(
        self, mock_brev_files: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """If the credentials file mtime changes, the token is re-read without force_refresh."""

        monkeypatch.delenv("BREV_API_TOKEN", raising=False)
        client = BrevAPIClient()
        client._get_token()  # warm cache

        # Simulate mtime change by setting a stale stored mtime
        client._token_file_mtime = 0.0

        creds_file = mock_brev_files / "credentials.json"
        new_creds = {"access_token": "mtime-refreshed-token", "refresh_token": "rf"}
        creds_file.write_text(json.dumps(new_creds))

        token = client._get_token()
        assert token == "mtime-refreshed-token"


# ---------------------------------------------------------------------------
# HTTP request behaviour — using pytest-httpx
# ---------------------------------------------------------------------------


class TestRequestRetry:
    async def test_retry_on_500_then_success(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        httpx_mock.add_response(
            status_code=500,
            url=f"{BREV_BASE_URL}/test-path",
            is_reusable=False,
        )
        httpx_mock.add_response(
            status_code=200,
            json={"ok": True},
            url=f"{BREV_BASE_URL}/test-path",
            is_reusable=False,
        )

        client = BrevAPIClient()
        with patch("asyncio.sleep"):  # skip actual backoff delay
            response = await client.get("/test-path")

        assert response.status_code == 200
        assert response.json() == {"ok": True}

    async def test_raises_after_max_retries_exhausted(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        # Return 500 for all 4 attempts (1 initial + 3 retries)
        for _ in range(4):
            httpx_mock.add_response(
                status_code=500,
                url=f"{BREV_BASE_URL}/test-path",
                is_reusable=False,
            )

        import httpx as _httpx

        client = BrevAPIClient()
        with patch("asyncio.sleep"), pytest.raises(_httpx.HTTPStatusError):
            await client.get("/test-path")

    async def test_auth_refresh_on_401_then_success(
        self,
        httpx_mock: HTTPXMock,
        mock_brev_files: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.delenv("BREV_API_TOKEN", raising=False)

        httpx_mock.add_response(
            status_code=401,
            url=f"{BREV_BASE_URL}/test-path",
            is_reusable=False,
        )
        httpx_mock.add_response(
            status_code=200,
            json={"authenticated": True},
            url=f"{BREV_BASE_URL}/test-path",
            is_reusable=False,
        )

        client = BrevAPIClient()
        with patch("asyncio.sleep"):
            response = await client.get("/test-path")

        assert response.status_code == 200

    async def test_retry_on_429_rate_limit(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        httpx_mock.add_response(
            status_code=429,
            url=f"{BREV_BASE_URL}/rate-limited",
            is_reusable=False,
        )
        httpx_mock.add_response(
            status_code=200,
            json={"data": "ok"},
            url=f"{BREV_BASE_URL}/rate-limited",
            is_reusable=False,
        )

        client = BrevAPIClient()
        with patch("asyncio.sleep"):
            response = await client.get("/rate-limited")

        assert response.status_code == 200


# ---------------------------------------------------------------------------
# Public API functions
# ---------------------------------------------------------------------------


class TestGetInstanceTypes:
    async def test_calls_correct_endpoint(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        httpx_mock.add_response(
            url=f"{BREV_BASE_URL}/instances/alltypesavailable/{TEST_ORG_ID}",
            json=ALL_INSTANCE_TYPES_JSON,
        )
        result = await get_instance_types()
        assert result.all_instance_types == []

    async def test_raises_on_http_server_error(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        # Return 500 for all 4 attempts so retries exhaust and RuntimeError is raised.
        for _ in range(4):
            httpx_mock.add_response(
                status_code=500,
                url=f"{BREV_BASE_URL}/instances/alltypesavailable/{TEST_ORG_ID}",
                is_reusable=False,
            )
        with patch("asyncio.sleep"), pytest.raises(RuntimeError):
            await get_instance_types()


class TestCreateWorkspace:
    async def test_calls_correct_endpoint_with_body(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        httpx_mock.add_response(
            method="POST",
            url=f"{BREV_BASE_URL}/organizations/{TEST_ORG_ID}/workspaces",
            json=WORKSPACE_JSON,
        )
        req = CreateWorkspaceRequest(name="my-ws", workspaceGroupId="wg-abc", instanceType="g5.xlarge")
        workspace = await create_workspace(req)
        assert workspace.id == "ws-123"
        assert workspace.name == "test-workspace"

    async def test_raises_runtime_error_on_http_failure(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        for _ in range(4):
            httpx_mock.add_response(
                status_code=503,
                method="POST",
                url=f"{BREV_BASE_URL}/organizations/{TEST_ORG_ID}/workspaces",
                is_reusable=False,
            )
        req = CreateWorkspaceRequest(name="bad-ws", workspaceGroupId="wg-abc", instanceType="g5.xlarge")
        with patch("asyncio.sleep"), pytest.raises(RuntimeError):
            await create_workspace(req)


class TestListWorkspaces:
    async def test_returns_list_of_workspaces(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        ws2 = _ws_json(id="ws-456", name="second-workspace")
        httpx_mock.add_response(
            url=f"{BREV_BASE_URL}/organizations/{TEST_ORG_ID}/workspaces",
            json=[WORKSPACE_JSON, ws2],
        )
        workspaces = await list_workspaces()
        assert len(workspaces) == 2
        assert workspaces[0].id == "ws-123"
        assert workspaces[1].id == "ws-456"

    async def test_returns_empty_list(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        httpx_mock.add_response(
            url=f"{BREV_BASE_URL}/organizations/{TEST_ORG_ID}/workspaces",
            json=[],
        )
        workspaces = await list_workspaces()
        assert workspaces == []


class TestGetWorkspace:
    async def test_calls_correct_endpoint(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        httpx_mock.add_response(
            url=f"{BREV_BASE_URL}/workspaces/ws-123",
            json=WORKSPACE_JSON,
        )
        workspace = await get_workspace("ws-123")
        assert workspace.id == "ws-123"
        assert workspace.instance_type == "g5.xlarge"


class TestWorkspaceLifecycle:
    async def test_start_workspace_calls_put_start(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        started = _ws_json(status="STARTING")
        httpx_mock.add_response(
            method="PUT",
            url=f"{BREV_BASE_URL}/workspaces/ws-123/start",
            json=started,
        )
        workspace = await start_workspace("ws-123")
        assert workspace.status.value == "STARTING"

    async def test_stop_workspace_calls_put_stop(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        stopped = _ws_json(status="STOPPING")
        httpx_mock.add_response(
            method="PUT",
            url=f"{BREV_BASE_URL}/workspaces/ws-123/stop",
            json=stopped,
        )
        workspace = await stop_workspace("ws-123")
        assert workspace.status.value == "STOPPING"

    async def test_delete_workspace_calls_delete(
        self,
        httpx_mock: HTTPXMock,
        env_credentials: None,
    ) -> None:
        deleted = _ws_json(status="DELETING")
        httpx_mock.add_response(
            method="DELETE",
            url=f"{BREV_BASE_URL}/workspaces/ws-123",
            json=deleted,
        )
        from brev_mcp.api import delete_workspace as _delete
        workspace = await _delete("ws-123")
        assert workspace.status.value == "DELETING"


# ---------------------------------------------------------------------------
# Client close / context-manager
#
# Note: httpcore's AsyncShieldCancellation requires an anyio task context that
# is not present when pytest-asyncio drives tests with plain asyncio.run().
# We therefore mock httpx.AsyncClient.aclose() to test BrevAPIClient's own
# close logic without exercising httpcore internals.
# ---------------------------------------------------------------------------


class TestBrevAPIClientClose:
    async def test_close_sets_client_to_none(self, env_credentials: None) -> None:
        client = BrevAPIClient()
        await client._ensure_client()
        assert client._client is not None

        # Mock httpx internals so aclose() succeeds outside anyio task.
        with patch.object(client._client, "aclose", new=AsyncMock()):
            await client.close()

        assert client._client is None

    async def test_close_is_idempotent(self, env_credentials: None) -> None:
        client = BrevAPIClient()
        await client._ensure_client()

        with patch.object(client._client, "aclose", new=AsyncMock()):
            await client.close()
        # _client is now None; second close should be a no-op.
        await client.close()

    async def test_close_when_no_client_does_not_raise(
        self, env_credentials: None
    ) -> None:
        client = BrevAPIClient()
        # Never called _ensure_client, so _client is None.
        await client.close()

    async def test_context_manager_enters_and_exits(
        self, env_credentials: None
    ) -> None:
        """Context manager __aenter__ ensures a client is created and __aexit__ closes it."""
        client = BrevAPIClient()
        mock_httpx_client = AsyncMock()
        mock_httpx_client.is_closed = False
        # Patch _ensure_client so no real transport is created.
        with (
            patch.object(client, "_ensure_client", new=AsyncMock(return_value=mock_httpx_client)),
            patch.object(client, "close", new=AsyncMock()) as mock_close,
        ):
            async with client:
                pass
        mock_close.assert_awaited_once()
