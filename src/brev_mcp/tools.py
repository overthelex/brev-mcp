import json

from mcp.types import TextContent, Tool

from . import api
from .instance_types import filter_instance_types, get_provider_instance_types
from .models import CloudProvider, ToolModel
from .workspace import create_provider_workspace


async def get_instance_types_tool(args: dict[str, str]) -> list[TextContent]:
    if "cloud_provider" not in args:
        raise ValueError("cloud_provider argument is required for get_instance_types tool")

    cloud_provider = CloudProvider(args["cloud_provider"])
    instance_types = await get_provider_instance_types(cloud_provider)
    return [
        TextContent(
            type="text",
            text=instance_types
        )
    ]

async def create_workspace_tool(args: dict[str, str]) -> list[TextContent]:
    if "name" not in args or "cloud_provider" not in args or "instance_type" not in args:
        raise ValueError("missing required arguments for create_workspace tool")

    cloud_provider = CloudProvider(args["cloud_provider"])
    workspace = await create_provider_workspace(args["name"], cloud_provider, args["instance_type"])
    return [
        TextContent(
            type="text",
            text=workspace
        )
    ]


async def list_workspaces_tool(args: dict[str, str]) -> list[TextContent]:
    workspaces = await api.list_workspaces()
    summary = [
        {
            "id": w.id,
            "name": w.name,
            "status": w.status.value,
            "instance_type": w.instance_type,
            "dns": w.dns,
        }
        for w in workspaces
    ]
    return [
        TextContent(
            type="text",
            text=json.dumps(summary, indent=2),
        )
    ]


async def get_workspace_tool(args: dict[str, str]) -> list[TextContent]:
    if "workspace_id" not in args:
        raise ValueError("workspace_id argument is required for get_workspace tool")

    workspace = await api.get_workspace(args["workspace_id"])
    return [
        TextContent(
            type="text",
            text=json.dumps(workspace.model_dump(by_alias=True), indent=2, default=str),
        )
    ]


async def start_workspace_tool(args: dict[str, str]) -> list[TextContent]:
    if "workspace_id" not in args:
        raise ValueError("workspace_id argument is required for start_workspace tool")

    workspace = await api.start_workspace(args["workspace_id"])
    return [
        TextContent(
            type="text",
            text=json.dumps(
                {"id": workspace.id, "name": workspace.name, "status": workspace.status.value},
                indent=2,
            ),
        )
    ]


async def stop_workspace_tool(args: dict[str, str]) -> list[TextContent]:
    if "workspace_id" not in args:
        raise ValueError("workspace_id argument is required for stop_workspace tool")

    workspace = await api.stop_workspace(args["workspace_id"])
    return [
        TextContent(
            type="text",
            text=json.dumps(
                {"id": workspace.id, "name": workspace.name, "status": workspace.status.value},
                indent=2,
            ),
        )
    ]


async def reset_workspace_tool(args: dict[str, str]) -> list[TextContent]:
    if "workspace_id" not in args:
        raise ValueError("workspace_id argument is required for reset_workspace tool")

    workspace = await api.reset_workspace(args["workspace_id"])
    return [
        TextContent(
            type="text",
            text=json.dumps(
                {"id": workspace.id, "name": workspace.name, "status": workspace.status.value},
                indent=2,
            ),
        )
    ]


async def delete_workspace_tool(args: dict[str, str]) -> list[TextContent]:
    if "workspace_id" not in args:
        raise ValueError("workspace_id argument is required for delete_workspace tool")

    workspace = await api.delete_workspace(args["workspace_id"])
    return [
        TextContent(
            type="text",
            text=json.dumps(
                {"id": workspace.id, "name": workspace.name, "status": workspace.status.value},
                indent=2,
            ),
        )
    ]


async def filter_instance_types_tool(args: dict[str, str]) -> list[TextContent]:
    """Filter instance types across all or specific providers."""
    all_types = await api.get_instance_types()
    filtered = filter_instance_types(all_types)

    results = []
    for provider, instances in filtered.items():
        # Apply provider filter if specified
        if "cloud_provider" in args and args["cloud_provider"] != provider.value:
            continue

        for inst in instances:
            # GPU name filter (e.g., "H100", "A100", "L40S")
            if "gpu_name" in args:
                gpu_match = False
                if inst.supported_gpus:
                    for gpu in inst.supported_gpus:
                        if gpu.name and args["gpu_name"].lower() in gpu.name.lower():
                            gpu_match = True
                            break
                if not gpu_match:
                    continue

            # Min GPU count filter
            if "min_gpu_count" in args:
                min_count = int(args["min_gpu_count"])
                has_enough = False
                if inst.supported_gpus:
                    for gpu in inst.supported_gpus:
                        if gpu.count and gpu.count >= min_count:
                            has_enough = True
                            break
                if not has_enough:
                    continue

            # Max price filter (USD/hr)
            if "max_price_usd" in args:
                max_price = float(args["max_price_usd"])
                if inst.default_price:
                    try:
                        price = float(inst.default_price)
                        if price > max_price:
                            continue
                    except ValueError:
                        pass

            results.append({
                "provider": provider.value,
                "type": inst.type,
                "gpus": [
                    {"name": g.name, "count": g.count, "memory": g.memory}
                    for g in (inst.supported_gpus or [])
                ],
                "vcpu": inst.vcpu,
                "memory": inst.memory,
                "price_usd": inst.default_price,
                "available": inst.is_available,
            })

    return [TextContent(type="text", text=json.dumps(results, indent=2))]


tool_models = {
    "get_instance_types": ToolModel(
        tool=Tool(
            name="get_instance_types",
            description="Get available instances types for a cloud provider",
            inputSchema={
                "type": "object",
                "properties": {
                    "cloud_provider": {
                        "description": "The cloud provider to get instance types for",
                        "enum": [provider.value for provider in CloudProvider]
                    }
                },
                "required": ["cloud_provider"]
            }
        ),
        call_tool=get_instance_types_tool
    ),
    "create_workspace": ToolModel(
        tool=Tool(
            name="create_workspace",
            description="Create a workspace from an instance type and cloud provider",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {
                        "description": "The name of the workspace",
                        "type": "string",
                    },
                    "cloud_provider": {
                        "description": "The cloud provider for the workspace",
                        "enum": [provider.value for provider in CloudProvider]
                    },
                    "instance_type": {
                        "description": "The instance type of the workspace",
                        "type": "string",
                    }
                },
                "required": ["name", "cloud_provider", "instance_type"]
            }
        ),
        call_tool=create_workspace_tool
    ),
    "list_workspaces": ToolModel(
        tool=Tool(
            name="list_workspaces",
            description=(
                "List all workspaces in the current organization. "
                "Returns a summary with id, name, status, instance type, and DNS."
            ),
            inputSchema={
                "type": "object",
                "properties": {},
            }
        ),
        call_tool=list_workspaces_tool
    ),
    "get_workspace": ToolModel(
        tool=Tool(
            name="get_workspace",
            description="Get detailed information about a specific workspace by its ID.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_id": {
                        "description": "The ID of the workspace to retrieve",
                        "type": "string",
                    }
                },
                "required": ["workspace_id"]
            }
        ),
        call_tool=get_workspace_tool
    ),
    "start_workspace": ToolModel(
        tool=Tool(
            name="start_workspace",
            description="Start a stopped workspace. Returns the workspace status after the operation.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_id": {
                        "description": "The ID of the workspace to start",
                        "type": "string",
                    }
                },
                "required": ["workspace_id"]
            }
        ),
        call_tool=start_workspace_tool
    ),
    "stop_workspace": ToolModel(
        tool=Tool(
            name="stop_workspace",
            description="Stop a running workspace. Returns the workspace status after the operation.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_id": {
                        "description": "The ID of the workspace to stop",
                        "type": "string",
                    }
                },
                "required": ["workspace_id"]
            }
        ),
        call_tool=stop_workspace_tool
    ),
    "reset_workspace": ToolModel(
        tool=Tool(
            name="reset_workspace",
            description=(
                "Reset a workspace. This will restart the workspace environment. "
                "Returns the workspace status after the operation."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_id": {
                        "description": "The ID of the workspace to reset",
                        "type": "string",
                    }
                },
                "required": ["workspace_id"]
            }
        ),
        call_tool=reset_workspace_tool
    ),
    "delete_workspace": ToolModel(
        tool=Tool(
            name="delete_workspace",
            description=(
                "Delete a workspace permanently. This action cannot be undone. "
                "Returns the workspace status after the operation."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_id": {
                        "description": "The ID of the workspace to delete",
                        "type": "string",
                    }
                },
                "required": ["workspace_id"]
            }
        ),
        call_tool=delete_workspace_tool
    ),
    "filter_instance_types": ToolModel(
        tool=Tool(
            name="filter_instance_types",
            description=(
                "Filter GPU instance types by GPU name (e.g. H100, A100), "
                "minimum GPU count, max price, and cloud provider. "
                "Returns matching instances across all providers if none specified."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "gpu_name": {
                        "description": "GPU name to filter by (e.g. H100, A100, L40S). Case-insensitive.",
                        "type": "string",
                    },
                    "min_gpu_count": {
                        "description": "Minimum number of GPUs required",
                        "type": "integer",
                    },
                    "max_price_usd": {
                        "description": "Maximum price in USD per hour",
                        "type": "number",
                    },
                    "cloud_provider": {
                        "description": "Filter to a specific cloud provider",
                        "enum": [provider.value for provider in CloudProvider],
                    },
                },
            },
        ),
        call_tool=filter_instance_types_tool,
    ),
}
