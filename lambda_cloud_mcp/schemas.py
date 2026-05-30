"""Pydantic v2 schemas for Lambda Cloud MCP server."""

from typing import Annotated

from pydantic import BaseModel, Field


class ListInstancesInput(BaseModel):
    """Input schema for list_instances tool."""

    model_config = {"extra": "forbid"}


class LaunchInstanceInput(BaseModel):
    """Input schema for launch_instance tool. Gated by LAMBDA_ALLOW_LAUNCH."""

    region_name: Annotated[str, Field(min_length=1, description="Region slug, e.g. 'us-tx-1', 'us-west-1'")]
    instance_type_name: Annotated[str, Field(min_length=1, description="Instance type slug, e.g. 'gpu_1x_h100_pcie', 'gpu_8x_h100_sxm5'")]
    ssh_key_names: Annotated[list[str], Field(min_length=1, description="Names of SSH keys previously registered with Lambda")]
    file_system_names: Annotated[list[str] | None, Field(default=None, description="Optional persistent file systems to attach")]
    quantity: Annotated[int | None, Field(default=None, ge=1, le=64, description="Number of instances to launch (default 1)")]
    name: Annotated[str | None, Field(default=None, max_length=64, description="Optional human-readable instance name")]

    model_config = {"extra": "forbid"}


class TerminateInstanceInput(BaseModel):
    """Input schema for terminate_instance tool. Gated by LAMBDA_ALLOW_TERMINATE."""

    instance_ids: Annotated[list[str], Field(min_length=1, description="One or more instance IDs to terminate")]

    model_config = {"extra": "forbid"}


class ListInstanceTypesInput(BaseModel):
    """Input schema for list_instance_types tool. No arguments."""

    model_config = {"extra": "forbid"}


class ListSshKeysInput(BaseModel):
    """Input schema for list_ssh_keys tool. No arguments."""

    model_config = {"extra": "forbid"}
