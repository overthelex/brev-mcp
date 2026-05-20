import asyncio
import logging
import os
import time
from typing import Any

import httpx
from pydantic import ValidationError

from .cli import CREDENTIALS_FILEPATH, get_active_org_id, read_token_from_file
from .models import AllInstanceTypeObj, CreateWorkspaceRequest, Workspace

logger = logging.getLogger("brev-api")

_DEFAULT_BASE_URL = "https://brevapi.us-west-2-prod.control-plane.brev.dev/api"
_DEFAULT_TIMEOUT = 30.0
_TOKEN_MAX_AGE_SECONDS = 50 * 60  # 50 minutes
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
_AUTH_FAILURE_CODES = {401, 403}
_MAX_RETRIES = 3
_BACKOFF_BASE = 1.0  # 1s, 2s, 4s


class BrevAPIClient:
    """Singleton HTTP client for the Brev API with connection pooling,
    automatic token refresh, and retry with exponential backoff."""

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None
        self._base_url: str = os.getenv("BREV_API_URL", _DEFAULT_BASE_URL)
        self._timeout: float = float(os.getenv("BREV_API_TIMEOUT", str(_DEFAULT_TIMEOUT)))

        # Token cache
        self._cached_token: str | None = None
        self._token_read_time: float = 0.0
        self._token_file_mtime: float = 0.0
        self._use_env_token: bool = bool(os.getenv("BREV_API_TOKEN"))

    async def _ensure_client(self) -> httpx.AsyncClient:
        """Lazily initialize the httpx client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self._base_url,
                timeout=httpx.Timeout(self._timeout),
                headers={"Content-Type": "application/json"},
            )
        return self._client

    def _get_token(self, force_refresh: bool = False) -> str:
        """Get a valid access token, re-reading from file if stale.

        If BREV_API_TOKEN env var is set, it is used directly and refresh
        logic is skipped.  Otherwise the token is read from the credentials
        file and cached.  A re-read is triggered when:
          - force_refresh is True (e.g. after a 401)
          - the cached token is older than 50 minutes
          - the credentials file mtime has changed
        """
        # Env var override -- always authoritative, no refresh.
        if self._use_env_token:
            token = os.getenv("BREV_API_TOKEN", "")
            if token:
                return token
            # Env var was unset at runtime; fall through to file-based.
            self._use_env_token = False

        now = time.monotonic()
        cred_path = os.path.expanduser(CREDENTIALS_FILEPATH)

        needs_refresh = (
            force_refresh
            or self._cached_token is None
            or (now - self._token_read_time) > _TOKEN_MAX_AGE_SECONDS
        )

        # Also check file mtime -- the Brev CLI may have refreshed it.
        if not needs_refresh:
            try:
                current_mtime = os.path.getmtime(cred_path)
                if current_mtime != self._token_file_mtime:
                    needs_refresh = True
            except OSError:
                # File gone -- force refresh will raise inside read_token_from_file.
                needs_refresh = True

        if needs_refresh:
            self._cached_token = read_token_from_file()
            self._token_read_time = now
            try:
                self._token_file_mtime = os.path.getmtime(cred_path)
            except OSError:
                self._token_file_mtime = 0.0

        # Should never be None at this point, but satisfy the type checker.
        assert self._cached_token is not None
        return self._cached_token

    def _auth_headers(self, token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    async def request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Any = None,
    ) -> httpx.Response:
        """Execute an HTTP request with retry and token refresh logic.

        Retries on 429/5xx up to 3 times with exponential backoff (1s, 2s, 4s).
        On 401/403, re-reads the token from file once and retries.
        """
        client = await self._ensure_client()
        token = self._get_token()
        auth_retry_done = False

        for attempt in range(_MAX_RETRIES + 1):
            try:
                response = await client.request(
                    method,
                    path,
                    headers=self._auth_headers(token),
                    json=json,
                    params=params,
                )

                # Happy path
                if response.is_success:
                    return response

                status = response.status_code

                # Auth failure -- re-read token once, then retry.
                if status in _AUTH_FAILURE_CODES and not auth_retry_done:
                    logger.warning(
                        "Auth failure (%d) on %s %s -- refreshing token and retrying",
                        status, method, path,
                    )
                    token = self._get_token(force_refresh=True)
                    auth_retry_done = True
                    continue

                # Retryable server / rate-limit errors.
                if status in _RETRYABLE_STATUS_CODES and attempt < _MAX_RETRIES:
                    backoff = _BACKOFF_BASE * (2 ** attempt)  # 1, 2, 4
                    logger.warning(
                        "Retryable error %d on %s %s -- backing off %.1fs (attempt %d/%d)",
                        status, method, path, backoff, attempt + 1, _MAX_RETRIES,
                    )
                    await asyncio.sleep(backoff)
                    continue

                # Non-retryable or retries exhausted -- raise.
                response.raise_for_status()

            except httpx.TimeoutException:
                if attempt < _MAX_RETRIES:
                    backoff = _BACKOFF_BASE * (2 ** attempt)
                    logger.warning(
                        "Timeout on %s %s -- backing off %.1fs (attempt %d/%d)",
                        method, path, backoff, attempt + 1, _MAX_RETRIES,
                    )
                    await asyncio.sleep(backoff)
                    continue
                raise

        # Should not be reachable, but just in case.
        raise RuntimeError(f"Request failed after {_MAX_RETRIES + 1} attempts: {method} {path}")

    async def get(self, path: str, **kwargs: Any) -> httpx.Response:
        return await self.request("GET", path, **kwargs)

    async def post(self, path: str, **kwargs: Any) -> httpx.Response:
        return await self.request("POST", path, **kwargs)

    async def put(self, path: str, **kwargs: Any) -> httpx.Response:
        return await self.request("PUT", path, **kwargs)

    async def delete(self, path: str, **kwargs: Any) -> httpx.Response:
        return await self.request("DELETE", path, **kwargs)

    async def close(self) -> None:
        """Close the underlying httpx client and release connections."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> "BrevAPIClient":
        await self._ensure_client()
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.close()


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------
_singleton: BrevAPIClient | None = None


def get_client() -> BrevAPIClient:
    """Return the module-level singleton BrevAPIClient, creating it on first call."""
    global _singleton
    if _singleton is None:
        _singleton = BrevAPIClient()
    return _singleton


# ---------------------------------------------------------------------------
# Public API functions (used by instance_types.py and workspace.py)
# ---------------------------------------------------------------------------

async def get_instance_types() -> AllInstanceTypeObj:
    """Fetch all available instance types from the Brev API."""
    client = get_client()
    org_id = get_active_org_id()
    try:
        response = await client.get(f"/instances/alltypesavailable/{org_id}")
        data = response.json()
        return AllInstanceTypeObj.model_validate(data)
    except ValidationError as e:
        raise RuntimeError(f"Failed to validate instance types: {str(e)}") from e
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Failed to get instance types: {str(e)}") from e


async def create_workspace(request: CreateWorkspaceRequest) -> Workspace:
    """Create a new workspace via the Brev API."""
    client = get_client()
    org_id = get_active_org_id()
    try:
        response = await client.post(
            f"/organizations/{org_id}/workspaces",
            json=request.model_dump(by_alias=True),
        )
        data = response.json()
        return Workspace.model_validate(data)
    except ValidationError as e:
        raise RuntimeError(f"Failed to validate workspace: {str(e)}") from e
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Failed to create workspace: {str(e)}") from e


async def list_workspaces() -> list[Workspace]:
    """List all workspaces for the active organization."""
    client = get_client()
    org_id = get_active_org_id()
    try:
        response = await client.get(f"/organizations/{org_id}/workspaces")
        data = response.json()
        return [Workspace.model_validate(w) for w in data]
    except ValidationError as e:
        raise RuntimeError(f"Failed to validate workspaces: {str(e)}") from e
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Failed to list workspaces: {str(e)}") from e


async def get_workspace(workspace_id: str) -> Workspace:
    """Get a single workspace by ID."""
    client = get_client()
    try:
        response = await client.get(f"/workspaces/{workspace_id}")
        return Workspace.model_validate(response.json())
    except ValidationError as e:
        raise RuntimeError(f"Failed to validate workspace: {str(e)}") from e
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Failed to get workspace: {str(e)}") from e


async def start_workspace(workspace_id: str) -> Workspace:
    """Start a stopped workspace."""
    client = get_client()
    try:
        response = await client.put(f"/workspaces/{workspace_id}/start")
        return Workspace.model_validate(response.json())
    except ValidationError as e:
        raise RuntimeError(f"Failed to validate workspace: {str(e)}") from e
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Failed to start workspace: {str(e)}") from e


async def stop_workspace(workspace_id: str) -> Workspace:
    """Stop a running workspace."""
    client = get_client()
    try:
        response = await client.put(f"/workspaces/{workspace_id}/stop")
        return Workspace.model_validate(response.json())
    except ValidationError as e:
        raise RuntimeError(f"Failed to validate workspace: {str(e)}") from e
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Failed to stop workspace: {str(e)}") from e


async def reset_workspace(workspace_id: str) -> Workspace:
    """Reset a workspace."""
    client = get_client()
    try:
        response = await client.put(f"/workspaces/{workspace_id}/reset")
        return Workspace.model_validate(response.json())
    except ValidationError as e:
        raise RuntimeError(f"Failed to validate workspace: {str(e)}") from e
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Failed to reset workspace: {str(e)}") from e


async def delete_workspace(workspace_id: str) -> Workspace:
    """Delete a workspace."""
    client = get_client()
    try:
        response = await client.delete(f"/workspaces/{workspace_id}")
        return Workspace.model_validate(response.json())
    except ValidationError as e:
        raise RuntimeError(f"Failed to validate workspace: {str(e)}") from e
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Failed to delete workspace: {str(e)}") from e
