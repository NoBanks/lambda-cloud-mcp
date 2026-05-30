"""Smoke tests for lambda-cloud-mcp."""

import os
from unittest.mock import patch

import pytest

from lambda_cloud_mcp.schemas import (
    LaunchInstanceInput,
    ListInstanceTypesInput,
    ListInstancesInput,
    ListSshKeysInput,
    TerminateInstanceInput,
)
from lambda_cloud_mcp.server import (
    _check_launch_enabled,
    _check_terminate_enabled,
    list_tools,
)


@pytest.mark.asyncio
async def test_list_tools_registers_five_tools():
    tools = await list_tools()
    names = {t.name for t in tools}
    assert names == {
        "list_instances",
        "launch_instance",
        "terminate_instance",
        "list_instance_types",
        "list_ssh_keys",
    }


def test_list_instances_no_args():
    inp = ListInstancesInput()
    assert inp is not None


def test_launch_instance_validates():
    inp = LaunchInstanceInput(
        region_name="us-tx-1",
        instance_type_name="gpu_1x_h100_pcie",
        ssh_key_names=["training"],
    )
    assert inp.region_name == "us-tx-1"
    assert inp.ssh_key_names == ["training"]
    assert inp.quantity is None


def test_launch_instance_with_full_options():
    inp = LaunchInstanceInput(
        region_name="us-west-1",
        instance_type_name="gpu_8x_h100_sxm5",
        ssh_key_names=["training", "backup"],
        file_system_names=["shared-fs"],
        quantity=4,
        name="loss-curve-experiment-A",
    )
    assert inp.quantity == 4
    assert inp.file_system_names == ["shared-fs"]


def test_launch_instance_rejects_empty_ssh_keys():
    with pytest.raises(Exception):
        LaunchInstanceInput(
            region_name="us-tx-1",
            instance_type_name="gpu_1x_h100_pcie",
            ssh_key_names=[],
        )


def test_launch_instance_rejects_oversize_quantity():
    with pytest.raises(Exception):
        LaunchInstanceInput(
            region_name="us-tx-1",
            instance_type_name="gpu_1x_h100_pcie",
            ssh_key_names=["x"],
            quantity=100,
        )


def test_launch_instance_rejects_long_name():
    with pytest.raises(Exception):
        LaunchInstanceInput(
            region_name="us-tx-1",
            instance_type_name="gpu_1x_h100_pcie",
            ssh_key_names=["x"],
            name="x" * 100,
        )


def test_terminate_instance_validates():
    inp = TerminateInstanceInput(instance_ids=["i-abc123", "i-def456"])
    assert len(inp.instance_ids) == 2


def test_terminate_instance_rejects_empty():
    with pytest.raises(Exception):
        TerminateInstanceInput(instance_ids=[])


def test_list_instance_types_no_args():
    inp = ListInstanceTypesInput()
    assert inp is not None


def test_list_ssh_keys_no_args():
    inp = ListSshKeysInput()
    assert inp is not None


def test_launch_gate_disabled_by_default():
    with patch.dict(os.environ, {}, clear=False):
        os.environ.pop("LAMBDA_ALLOW_LAUNCH", None)
        enabled, err = _check_launch_enabled()
        assert enabled is False
        assert err == "launch_disabled"


def test_launch_gate_can_be_enabled():
    with patch.dict(os.environ, {"LAMBDA_ALLOW_LAUNCH": "true"}, clear=False):
        enabled, err = _check_launch_enabled()
        assert enabled is True
        assert err is None


def test_terminate_gate_disabled_by_default():
    with patch.dict(os.environ, {}, clear=False):
        os.environ.pop("LAMBDA_ALLOW_TERMINATE", None)
        enabled, err = _check_terminate_enabled()
        assert enabled is False
        assert err == "terminate_disabled"


def test_terminate_gate_can_be_enabled():
    with patch.dict(os.environ, {"LAMBDA_ALLOW_TERMINATE": "true"}, clear=False):
        enabled, err = _check_terminate_enabled()
        assert enabled is True
        assert err is None


def test_gates_are_independent():
    """An operator can enable launch but not terminate (or vice versa)."""
    with patch.dict(
        os.environ,
        {"LAMBDA_ALLOW_LAUNCH": "true", "LAMBDA_ALLOW_TERMINATE": "false"},
        clear=False,
    ):
        launch_ok, _ = _check_launch_enabled()
        terminate_ok, _ = _check_terminate_enabled()
        assert launch_ok is True
        assert terminate_ok is False


def test_client_requires_api_key():
    from lambda_cloud_mcp.client import LambdaClient

    with patch.dict(os.environ, {}, clear=True):
        with pytest.raises(ValueError, match="LAMBDA_CLOUD_API_KEY"):
            LambdaClient()
