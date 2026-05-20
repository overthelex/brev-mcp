"""Tests for brev_mcp.cli — credential and org ID resolution."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from brev_mcp.cli import get_access_token, get_active_org_id, read_token_from_file
from tests.conftest import TEST_ORG_ID, TEST_TOKEN

# ---------------------------------------------------------------------------
# get_access_token
# ---------------------------------------------------------------------------


class TestGetAccessToken:
    def test_returns_env_var_when_set(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("BREV_API_TOKEN", "env-token-value")
        assert get_access_token() == "env-token-value"

    def test_reads_from_file_when_no_env_var(
        self, mock_brev_files: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("BREV_API_TOKEN", raising=False)
        token = get_access_token()
        assert token == TEST_TOKEN

    def test_raises_runtime_error_when_no_file_and_no_env(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("BREV_API_TOKEN", raising=False)
        # Point expanduser at a path that does not exist
        monkeypatch.setattr(
            "brev_mcp.cli.os.path.expanduser",
            lambda p: str(tmp_path / "nonexistent.json") if "credentials" in p else p,
        )
        with pytest.raises(RuntimeError, match="credentials file"):
            get_access_token()

    def test_env_var_takes_precedence_over_file(
        self, mock_brev_files: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("BREV_API_TOKEN", "override-token")
        # Even if a valid credentials file exists, the env var wins
        assert get_access_token() == "override-token"


# ---------------------------------------------------------------------------
# read_token_from_file
# ---------------------------------------------------------------------------


class TestReadTokenFromFile:
    def test_reads_token_from_credentials_file(self, mock_brev_files: Path) -> None:
        token = read_token_from_file()
        assert token == TEST_TOKEN

    def test_raises_when_file_missing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "brev_mcp.cli.os.path.expanduser",
            lambda p: str(tmp_path / "no-such-file.json") if "credentials" in p else p,
        )
        with pytest.raises(RuntimeError, match="credentials file"):
            read_token_from_file()

    def test_raises_when_file_has_wrong_schema(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        bad_creds = tmp_path / "credentials.json"
        bad_creds.write_text(json.dumps({"wrong_key": "value"}))
        monkeypatch.setattr(
            "brev_mcp.cli.os.path.expanduser",
            lambda p: str(bad_creds) if "credentials" in p else p,
        )
        # Pydantic validation error surfaces as ValidationError
        with pytest.raises(ValidationError):
            read_token_from_file()


# ---------------------------------------------------------------------------
# get_active_org_id
# ---------------------------------------------------------------------------


class TestGetActiveOrgId:
    def test_returns_env_var_when_set(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("BREV_ORG_ID", "env-org-id")
        assert get_active_org_id() == "env-org-id"

    def test_reads_from_file_when_no_env_var(
        self, mock_brev_files: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("BREV_ORG_ID", raising=False)
        org_id = get_active_org_id()
        assert org_id == TEST_ORG_ID

    def test_raises_when_file_missing_and_no_env(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("BREV_ORG_ID", raising=False)
        monkeypatch.setattr(
            "brev_mcp.cli.os.path.expanduser",
            lambda p: str(tmp_path / "no-active-org.json") if "active_org" in p else p,
        )
        with pytest.raises(RuntimeError, match="active org file"):
            get_active_org_id()

    def test_env_var_takes_precedence_over_file(
        self, mock_brev_files: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("BREV_ORG_ID", "override-org")
        assert get_active_org_id() == "override-org"
