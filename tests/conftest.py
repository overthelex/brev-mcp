"""Shared fixtures for the brev-mcp test suite."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import Generator
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Base API URL used by BrevAPIClient (default, can be overridden)
# ---------------------------------------------------------------------------
BREV_BASE_URL = "https://brevapi.us-west-2-prod.control-plane.brev.dev/api"
TEST_ORG_ID = "org-test-123"
TEST_TOKEN = "test-access-token"


# ---------------------------------------------------------------------------
# Minimal valid Workspace JSON that satisfies every required Pydantic field
# ---------------------------------------------------------------------------
WORKSPACE_JSON = {
    "id": "ws-123",
    "workspaceGroupId": "wg-456",
    "organizationId": TEST_ORG_ID,
    "name": "test-workspace",
    "description": "A test workspace",
    "createdByUserId": "user-abc",
    "workspaceClassId": "class-gpu",
    "workspaceTemplate": {},
    "status": "RUNNING",
    "statusMessage": "",
    "healthStatus": "HEALTHY",
    "lastOnlineAt": "2024-01-01T00:00:00Z",
    "createdAt": "2024-01-01T00:00:00Z",
    "updatedAt": "2024-01-01T00:00:00Z",
    "version": "v1",
    "sshPort": 22,
    "sshUser": "ubuntu",
    "sshProxyHostname": "proxy.brev.dev",
    "hostSshPort": 22,
    "hostSshUser": "ubuntu",
    "hostSshProxyHostname": "host-proxy.brev.dev",
    "onContainer": False,
    "isStoppable": True,
    "startupScript": "",
    "startupScriptPath": "",
    "initBranch": "main",
    "dotBrevPath": ".brev",
    "networkId": "net-123",
    "ideConfig": {},
    "instanceType": "g5.xlarge",
    "diskStorage": "50GB",
    "image": "ubuntu-20.04",
    "region": "us-west-2",
    "exposedPorts": [],
    "spot": False,
    "workspaceCapabilities": [],
    "workspaceImageUri": "ami-123",
    "verbBuildStatus": "COMPLETED",
    "healthCheck": None,
    "lastStartStatus": "STARTED",
    "lastStartStatusMessage": "",
    "workspaceVersion": "v1",
    "vmOnlyMode": False,
}

ALL_INSTANCE_TYPES_JSON = {
    "allInstanceTypes": [],
    "workspaceGroupErrors": [],
}


# ---------------------------------------------------------------------------
# Credentials / org file fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def brev_credentials_dir(tmp_path: Path) -> Path:
    """Return a temp ~/.brev directory with credentials and active_org files."""
    brev_dir = tmp_path / ".brev"
    brev_dir.mkdir()

    credentials = {
        "access_token": TEST_TOKEN,
        "refresh_token": "test-refresh-token",
    }
    (brev_dir / "credentials.json").write_text(json.dumps(credentials))

    active_org = {
        "id": TEST_ORG_ID,
        "name": "Test Org",
        "userNetworkId": "net-test",
    }
    (brev_dir / "active_org.json").write_text(json.dumps(active_org))

    return brev_dir


@pytest.fixture()
def mock_brev_files(brev_credentials_dir: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Patch CREDENTIALS_FILEPATH and ACTIVEORG_FILEPATH to point at temp files."""
    creds_path = str(brev_credentials_dir / "credentials.json")
    org_path = str(brev_credentials_dir / "active_org.json")

    monkeypatch.setattr("brev_mcp.cli.CREDENTIALS_FILEPATH", creds_path)
    monkeypatch.setattr("brev_mcp.api.CREDENTIALS_FILEPATH", creds_path)

    # Patch os.path.expanduser to return the temp paths as-is (they are already absolute)
    original_expanduser = os.path.expanduser

    def patched_expanduser(path: str) -> str:
        if path == "~/.brev/credentials.json":
            return creds_path
        if path == "~/.brev/active_org.json":
            return org_path
        return original_expanduser(path)

    monkeypatch.setattr("os.path.expanduser", patched_expanduser)
    monkeypatch.setattr("brev_mcp.cli.os.path.expanduser", patched_expanduser)

    return brev_credentials_dir


@pytest.fixture()
def env_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set BREV_API_TOKEN and BREV_ORG_ID environment variables."""
    monkeypatch.setenv("BREV_API_TOKEN", TEST_TOKEN)
    monkeypatch.setenv("BREV_ORG_ID", TEST_ORG_ID)


# ---------------------------------------------------------------------------
# API singleton reset — runs automatically for every test
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def reset_api_singleton() -> Generator[None, None, None]:
    """Reset the BrevAPIClient module-level singleton before and after each test."""
    from brev_mcp import api

    api._singleton = None
    yield
    if api._singleton is not None:
        try:
            loop = asyncio.get_event_loop()
            if not loop.is_closed() and not loop.is_running():
                loop.run_until_complete(api._singleton.close())
        except Exception:
            pass
        api._singleton = None
