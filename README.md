# brev-mcp

MCP (Model Context Protocol) server for NVIDIA Brev GPU cloud. Manage GPU workspaces, instance types, and deployments through natural language with any MCP-compatible client.

> Fork of [brevdev/brev-mcp](https://github.com/brevdev/brev-mcp) with production improvements: workspace lifecycle management, connection pooling, auto token refresh, retry logic, SSE transport, and full test suite.

## Features

- **8 MCP tools** for complete workspace management
- **Multi-transport**: stdio (default) + SSE for remote connections
- **Auto token refresh** with file mtime monitoring
- **Retry with backoff** on transient failures (429, 5xx)
- **Connection pooling** via singleton httpx client
- **9 cloud providers**: AWS, GCP, Azure, Crusoe, Lambda Labs, FluidStack, Launchpad, Akash, GCP Alpha

## Tools

| Tool | Description |
|------|-------------|
| `get_instance_types` | List available GPU instance types for a cloud provider |
| `create_workspace` | Create a new workspace with specified instance type |
| `list_workspaces` | List all workspaces in the organization |
| `get_workspace` | Get detailed info about a specific workspace |
| `start_workspace` | Start a stopped workspace |
| `stop_workspace` | Stop a running workspace |
| `reset_workspace` | Reset/restart a workspace |
| `delete_workspace` | Permanently delete a workspace |

## Quick Start

### Prerequisites

- [Brev CLI](https://docs.nvidia.com/brev/getting-started/overview) installed and authenticated
- [uv](https://docs.astral.sh/uv/) package manager
- Python 3.10+

### Configuration

#### Claude Code

Add to your Claude Code MCP settings (`.claude/settings.json` or via `/config`):

```json
{
  "mcpServers": {
    "brev": {
      "command": "uv",
      "args": ["--directory", "/path/to/brev-mcp", "run", "brev-mcp"]
    }
  }
}
```

#### Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "brev": {
      "command": "uv",
      "args": ["--directory", "/path/to/brev-mcp", "run", "brev-mcp"]
    }
  }
}
```

#### SSE (Remote)

```bash
brev-mcp sse --host 0.0.0.0 --port 8080
```

Then connect your MCP client to `http://host:8080/sse`.

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `BREV_API_TOKEN` | API token (skips file-based auth) | - |
| `BREV_ORG_ID` | Organization ID (skips file-based lookup) | - |
| `BREV_API_URL` | API base URL | `https://brevapi.us-west-2-prod.control-plane.brev.dev/api` |
| `BREV_API_TIMEOUT` | Request timeout in seconds | `30` |

## Development

```bash
git clone https://github.com/overthelex/brev-mcp.git
cd brev-mcp
uv sync --extra dev
uv run pytest -v
uv run ruff check src/ tests/
```

## License

Apache-2.0. See [LICENSE](LICENSE).
