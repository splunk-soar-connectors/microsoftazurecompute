# Copyright (c) 2026 Splunk Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
from soar_sdk.abstract import SOARClient
from soar_sdk.action_results import ActionOutput, OutputField, PermissiveActionOutput
from soar_sdk.params import Param, Params

from ..action_errors import preserve_failure_params
from ..app import Asset, app
from ..command_output import CommandResponseOutput
from ..consts import DEFAULT_RUN_COMMAND_WAIT_SECONDS, VM_RUN_COMMAND_ENDPOINT
from ..helper import (
    AsyncOperationError,
    failed_table_result,
    make_async_request,
    normalize_command_results,
    parse_command_list,
    validate_arm_path_value,
)


class RunCommandParams(Params):
    resource_group_name: str = Param(
        description="The name of the resource group",
        primary=True,
        cef_types=["vm management resource group"],
    )
    vm_name: str = Param(
        description="The name of the virtual machine",
        primary=True,
        cef_types=["vm management virtual machine"],
    )
    command_id: str = Param(
        description="The command to run against the VM",
        primary=True,
        cef_types=["vm management command id"],
    )
    script: str | None = Param(
        description="The script to be executed. When this value is given, the given script will override the default script of the command"
    )
    script_parameters: str | None = Param(description="The run command parameters")
    subscription_id: str | None = Param(
        description="Subscription ID to overwrite asset configuration value"
    )
    wait_timeout_seconds: int = Param(
        required=False,
        default=DEFAULT_RUN_COMMAND_WAIT_SECONDS,
        description="Polling window in seconds after Azure accepts the command. Must be greater than zero",
    )


class RunCommandOutput(PermissiveActionOutput):
    operation_url: str | None = OutputField(cef_types=["url"])
    operation_status: str | None = OutputField()
    resource_group_name: str = OutputField(column_name="Resource Group Name")
    vm_name: str = OutputField(column_name="VM Name")
    command_id: str = OutputField(column_name="Command ID")
    script: str = OutputField(column_name="Script")
    script_parameters: str = OutputField(column_name="Parameters")
    results_url: str | None = OutputField(
        column_name="Results URL",
        cef_types=["vm management results url"],
        example_values=[
            "https://management.azure.com/subscriptions/<subscription_id>/providers/Microsoft.Compute/locations/<location>/operations/<operation_id>monitor=true&api-version=2017-03-30"
        ],
    )
    results: CommandResponseOutput = OutputField()


class RunCommandSummary(ActionOutput):
    status: str = OutputField(example_values=["Successfully executed command"])


@app.action(
    description="Run a command on the virtual machine",
    action_type="generic",
    read_only=False,
    verbose="Run a command or a script in an Azure Windows or Linux VM. Refer to <a href='https://learn.microsoft.com/en-us/rest/api/compute/virtual-machines/run-command?tabs=HTTP' target='_blank'>API Docs</a> for more information.",
    summary_type=RunCommandSummary,
    render_as="table",
    output_class=RunCommandOutput,
)
@preserve_failure_params
def run_command(
    params: RunCommandParams, soar: SOARClient, asset: Asset
) -> RunCommandOutput:
    if params.wait_timeout_seconds <= 0:
        raise ValueError("wait_timeout_seconds must be greater than zero")
    group = validate_arm_path_value(params.resource_group_name, "resource_group_name")
    vm_name = validate_arm_path_value(params.vm_name, "vm_name")
    script = parse_command_list(params.script, "script", allow_plain_text=True)
    script_parameters = parse_command_list(
        params.script_parameters, "script_parameters", allow_plain_text=False
    )
    body = {
        "commandId": params.command_id,
        "script": script,
        "parameters": script_parameters,
    }
    endpoint = VM_RUN_COMMAND_ENDPOINT.format(resourceGroupName=group, vmName=vm_name)
    try:
        response, results_url = make_async_request(
            asset,
            endpoint,
            subscription_id=params.subscription_id,
            json_body=body,
            timeout_seconds=params.wait_timeout_seconds,
        )
    except AsyncOperationError as exc:
        return failed_table_result(
            str(exc),
            params.model_dump(by_alias=True),
            RunCommandOutput(
                operation_url=exc.operation_url,
                operation_status=exc.operation_status,
                results_url=exc.results_url,
                results=exc.response,
                resource_group_name=params.resource_group_name,
                vm_name=params.vm_name,
                command_id=params.command_id,
                script=params.script or "",
                script_parameters=params.script_parameters or "",
            ),
            RunCommandSummary(status=str(exc)),
        )
    data = normalize_command_results(response, results_url)
    soar.set_summary(RunCommandSummary(status="Successfully executed command"))
    soar.set_message("Status: Successfully executed command")
    data.update(
        resource_group_name=params.resource_group_name,
        vm_name=params.vm_name,
        command_id=params.command_id,
        script=params.script or "",
        script_parameters=params.script_parameters or "",
    )
    return RunCommandOutput(**data)
