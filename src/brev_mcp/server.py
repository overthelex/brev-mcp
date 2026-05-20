import argparse
import logging
from collections.abc import Sequence
from typing import Any

import mcp.server.stdio
from mcp.server import NotificationOptions, Server
from mcp.server.models import InitializationOptions
from mcp.types import EmbeddedResource, ImageContent, Resource, TextContent, Tool
from pydantic import AnyUrl

from .instance_types import get_instance_types
from .models import CloudProvider
from .tools import tool_models

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("brev-server")

app = Server("brev_mcp")


def _get_init_options() -> InitializationOptions:
    return InitializationOptions(
        server_name="brev_mcp",
        server_version="0.1.0",
        capabilities=app.get_capabilities(
            notification_options=NotificationOptions(),
            experimental_capabilities={},
        ),
    )


@app.list_resources()
async def list_resources() -> list[Resource]:
    """List available Brev resources."""
    return [
        Resource(
            uri=AnyUrl(f"brev://instance-types/{provider.value}"),
            name=f"{provider.value} Instance Types",
            mimeType="application/json",
            description=f"Available virtual machine instance types for Brev provider {provider.value}",
        )
        for provider in CloudProvider
    ]

@app.read_resource()
async def read_resource(uri: AnyUrl) -> str:
    """Read resource content."""
    if str(uri).startswith("brev://instance-types/"):
        provider = CloudProvider(str(uri).split("/")[-1])
    else:
        raise ValueError(f"Unknown resource: {uri}")


    instance_types = await get_instance_types(provider)  # type: ignore[arg-count]
    return instance_types

@app.list_tools()
async def list_tools() -> list[Tool]:
    """List available brev tools."""
    return [tool_model.tool for _, tool_model in tool_models.items()]

@app.call_tool()
async def call_tool(tool_name: str, arguments: Any) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
    """Handle brev tool calls"""
    if tool_name not in tool_models:
        raise ValueError(f"Unknown tool: {tool_name}")

    if not isinstance(arguments, dict):
        raise ValueError(f"Invalid {tool_name} arguments")

    return await tool_models[tool_name].call_tool(arguments)




async def run_stdio():
    """Run the server using stdin/stdout streams (default)."""
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, _get_init_options())


async def run_sse(host: str, port: int):
    """Run the server using SSE transport over HTTP."""
    try:
        import uvicorn
        from mcp.server.sse import SseServerTransport
        from starlette.applications import Starlette
        from starlette.responses import JSONResponse
        from starlette.routing import Mount, Route
    except ImportError as exc:
        logger.error(
            "SSE transport requires extra dependencies. "
            "Install them with: pip install 'brev-mcp[sse]' "
            "or: pip install uvicorn starlette"
        )
        raise SystemExit(1) from exc

    sse_transport = SseServerTransport("/messages/")

    async def handle_sse(request):
        async with sse_transport.connect_sse(
            request.scope, request.receive, request._send
        ) as streams:
            await app.run(streams[0], streams[1], _get_init_options())

    async def handle_health(request):
        return JSONResponse({
            "status": "ok",
            "server": "brev_mcp",
            "transport": "sse",
            "tools": len(tool_models),
        })

    starlette_app = Starlette(
        debug=False,
        routes=[
            Route("/health", endpoint=handle_health, methods=["GET"]),
            Route("/sse", endpoint=handle_sse),
            Mount("/messages/", app=sse_transport.handle_post_message),
        ],
    )

    logger.info(f"Starting SSE server on {host}:{port}")
    logger.info(f"  SSE endpoint:    http://{host}:{port}/sse")
    logger.info(f"  Messages:        http://{host}:{port}/messages/")
    logger.info(f"  Health check:    http://{host}:{port}/health")

    config = uvicorn.Config(starlette_app, host=host, port=port)
    server = uvicorn.Server(config)
    await server.serve()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="brev-mcp",
        description="Brev MCP server -- NVIDIA GPU cloud management via MCP",
    )
    subparsers = parser.add_subparsers(dest="transport", help="Transport mode")

    # stdio (default)
    subparsers.add_parser("stdio", help="Run with stdio transport (default)")

    # sse
    sse_parser = subparsers.add_parser("sse", help="Run with SSE transport over HTTP")
    sse_parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="Host to bind to (default: 0.0.0.0)",
    )
    sse_parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Port to listen on (default: 8080)",
    )

    return parser


async def main():
    """CLI entry point: parse args and launch the chosen transport."""
    parser = build_parser()
    args = parser.parse_args()

    transport = args.transport or "stdio"

    if transport == "stdio":
        await run_stdio()
    elif transport == "sse":
        await run_sse(args.host, args.port)
    else:
        parser.print_help()
        raise SystemExit(1)
