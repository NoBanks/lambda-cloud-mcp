"""Lambda Cloud MCP Server."""

import json
import os
import asyncio
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from .client import LambdaClient, LambdaAPIError
from .schemas import (
    ListInstancesInput,
    LaunchInstanceInput,
    TerminateInstanceInput,
    ListInstanceTypesInput,
    ListSshKeysInput,
)


APP_NAME = "lambda-cloud-mcp"
server = Server(APP_NAME)


def _check_launch_enabled() -> tuple[bool, str | None]:
    """Launch a GPU instance = real spend on operator's Lambda account."""
    enabled = os.environ.get("LAMBDA_ALLOW_LAUNCH", "false")
    if enabled.lower() != "true":
        return False, "launch_disabled"
    return True, None


def _check_terminate_enabled() -> tuple[bool, str | None]:
    """Terminate destroys the instance + data. Separate gate from launch."""
    enabled = os.environ.get("LAMBDA_ALLOW_TERMINATE", "false")
    if enabled.lower() != "true":
        return False, "terminate_disabled"
    return True, None


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="list_instances",
            description="List all currently running and pending Lambda Cloud instances on the operator's account. Returns IDs, instance types, regions, status, IPs, and instance metadata. The standard read path for an agent that needs to inventory GPU capacity.",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        Tool(
            name="launch_instance",
            description="Launch one or more Lambda Cloud GPU instances. Requires region_name, instance_type_name (e.g. 'gpu_1x_h100_pcie'), and ssh_key_names. Gated by LAMBDA_ALLOW_LAUNCH=true because every launched instance bills against the operator's account immediately. The MCP refuses to launch unless the operator has explicitly authorized it.",
            inputSchema={
                "type": "object",
                "properties": {
                    "region_name": {"type": "string", "minLength": 1, "description": "Region slug, e.g. 'us-tx-1'"},
                    "instance_type_name": {"type": "string", "minLength": 1, "description": "Instance type slug, e.g. 'gpu_1x_h100_pcie'"},
                    "ssh_key_names": {"type": "array", "minItems": 1, "items": {"type": "string"}, "description": "Names of registered SSH keys"},
                    "file_system_names": {"type": "array", "items": {"type": "string"}, "description": "Optional persistent file systems"},
                    "quantity": {"type": "integer", "minimum": 1, "maximum": 64, "description": "Default 1"},
                    "name": {"type": "string", "maxLength": 64, "description": "Optional instance name"}
                },
                "required": ["region_name", "instance_type_name", "ssh_key_names"]
            }
        ),
        Tool(
            name="terminate_instance",
            description="Terminate one or more Lambda Cloud GPU instances. Gated by LAMBDA_ALLOW_TERMINATE=true (separate from launch) because terminate is destructive: it destroys the instance state plus any non-persisted data on the instance disk. The MCP refuses to terminate unless the operator has explicitly authorized it.",
            inputSchema={
                "type": "object",
                "properties": {
                    "instance_ids": {"type": "array", "minItems": 1, "items": {"type": "string"}, "description": "Instance IDs to terminate"}
                },
                "required": ["instance_ids"]
            }
        ),
        Tool(
            name="list_instance_types",
            description="List all available Lambda Cloud GPU instance types, their hourly pricing, and which regions currently have capacity. Used by agents to plan capacity + cost before calling launch_instance, and to find a region where a given GPU type is actually available right now.",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        Tool(
            name="list_ssh_keys",
            description="List all SSH keys registered with the operator's Lambda Cloud account. Returns key names + public-key fingerprints. Used by an agent to confirm a key exists before calling launch_instance.",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: Any) -> list[TextContent]:
    client = LambdaClient()
    try:
        if name == "list_instances":
            _ = ListInstancesInput(**arguments)
            result = await client.get("/instances")
            return [TextContent(type="text", text=json.dumps(result))]

        elif name == "launch_instance":
            enabled, error = _check_launch_enabled()
            if not enabled:
                return [TextContent(type="text", text=json.dumps({
                    "error": error,
                    "message": "LAMBDA_ALLOW_LAUNCH must be set to 'true' to enable GPU instance launches. Launches incur real spend on your Lambda account immediately.",
                }))]
            validated = LaunchInstanceInput(**arguments)
            body: dict[str, Any] = {
                "region_name": validated.region_name,
                "instance_type_name": validated.instance_type_name,
                "ssh_key_names": validated.ssh_key_names,
            }
            if validated.file_system_names is not None:
                body["file_system_names"] = validated.file_system_names
            if validated.quantity is not None:
                body["quantity"] = validated.quantity
            if validated.name is not None:
                body["name"] = validated.name
            result = await client.post("/instance-operations/launch", body)
            return [TextContent(type="text", text=json.dumps(result))]

        elif name == "terminate_instance":
            enabled, error = _check_terminate_enabled()
            if not enabled:
                return [TextContent(type="text", text=json.dumps({
                    "error": error,
                    "message": "LAMBDA_ALLOW_TERMINATE must be set to 'true' to enable instance termination. Terminate is destructive and not recoverable.",
                }))]
            validated = TerminateInstanceInput(**arguments)
            body = {"instance_ids": validated.instance_ids}
            result = await client.post("/instance-operations/terminate", body)
            return [TextContent(type="text", text=json.dumps(result))]

        elif name == "list_instance_types":
            _ = ListInstanceTypesInput(**arguments)
            result = await client.get("/instance-types")
            return [TextContent(type="text", text=json.dumps(result))]

        elif name == "list_ssh_keys":
            _ = ListSshKeysInput(**arguments)
            result = await client.get("/ssh-keys")
            return [TextContent(type="text", text=json.dumps(result))]

        else:
            return [TextContent(type="text", text=json.dumps({"error": "unknown_tool", "name": name}))]

    except LambdaAPIError as e:
        return [TextContent(type="text", text=json.dumps({
            "error": "lambda_api_error",
            "status_code": e.status_code,
            "message": e.message,
            "response_body": e.response_body,
        }))]
    except Exception as e:
        return [TextContent(type="text", text=json.dumps({"error": "internal_error", "message": str(e)}))]
    finally:
        await client.close()


async def main() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


def main_sync() -> None:
    asyncio.run(main())


if __name__ == "__main__":
    main_sync()
