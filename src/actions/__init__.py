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
from soar_sdk.app import App

from ..views import SubscriptionSummary
from . import (
    add_application_security_group,
    add_network_security_group,
    check_address_availability,
    create_tag,
    deallocate_vm,
    delete_vm,
    generalize_vm,
    generate_token,
    get_results,
    get_system_info,
    list_resource_groups,
    list_security_groups,
    list_snapshots,
    list_subnets,
    list_tags,
    list_virtual_networks,
    list_vms,
    make_request,
    redeploy_vm,
    run_command,
    snapshot_vm,
    start_vm,
    stop_vm,
)


def register_actions(app: App) -> None:
    """Register Azure Compute actions and their SOAR metadata."""
    app.register_action(
        action=add_application_security_group.add_application_security_group,
        description="Add an application security groups in a resource group",
        action_type="generic",
        read_only=False,
        name="add application group",
        summary_type=add_application_security_group.AddApplicationSecurityGroupSummary,
        render_as="table",
    )
    # Attach the raw SOAR callback after registration so the SDK's
    # view parser does not flatten results or drop empty sections.
    app.register_action(
        action=add_network_security_group.add_network_security_group,
        description="Add a network security group in a resource group",
        action_type="generic",
        read_only=False,
        verbose="The 'security_rules' parameter accept JSON format value. For non-JSON values, the parameter values will be ignored. Refer to <a href='https://docs.microsoft.com/en-us/rest/api/virtualnetwork/networksecuritygroups/createorupdate' target='_blank'>API Docs</a> for more information on adding a network security group.",
        name="add network group",
        summary_type=add_network_security_group.AddNetworkSecurityGroupSummary,
        render_as="custom",
    ).meta.view_handler = add_network_security_group.display_add_network_security_group
    app.register_action(
        action=check_address_availability.check_address_availability,
        description="Check if a private IP address is available for use",
        action_type="investigate",
        read_only=True,
        name="get ip availability",
        summary_type=check_address_availability.GetIpAvailabilitySummary,
        render_as="table",
    )
    app.register_action(
        action=create_tag.create_tag,
        description="Create or update a tag",
        action_type="generic",
        read_only=False,
        summary_type=create_tag.CreateTagSummary,
        render_as="table",
        output_class=create_tag.CreateTagOutput,
    )
    app.register_action(
        action=deallocate_vm.deallocate_vm,
        description="Shut down the virtual machine and release the compute resources. You are not billed for the compute resource that this virtual machine uses",
        action_type="contain",
        read_only=False,
        summary_type=deallocate_vm.DeallocateVmSummary,
        render_as="table",
        output_class=deallocate_vm.DeallocateVmOutput,
    )
    app.register_action(
        action=delete_vm.delete_vm,
        description="Delete a VM",
        action_type="contain",
        read_only=False,
        summary_type=delete_vm.DeleteVmSummary,
        render_as="table",
        output_class=delete_vm.DeleteVmOutput,
    )
    app.register_action(
        action=generalize_vm.generalize_vm,
        description="Set the state of the virtual machine to be generalized",
        action_type="generic",
        read_only=False,
        summary_type=generalize_vm.GeneralizeVmSummary,
        render_as="table",
        output_class=generalize_vm.GeneralizeVmOutput,
    )
    app.register_action(
        action=generate_token.generate_token,
        description="Generates a token",
        action_type="generic",
        read_only=False,
        render_as="table",
        output_class=generate_token.GenerateTokenOutput,
        verbose="This action generated a new token whenever any action fails because of an invalid or expired token.",
    )
    app.register_action(
        action=get_results.get_results,
        description="Fetch the results of a previously executed run_command action",
        action_type="investigate",
        verbose="Commands in Azure can take up to 90 minutes to execute. This allows you to retrieve results of previously executed actions. Refer to <a href='https://docs.microsoft.com/en-us/azure/virtual-machines/windows/run-command' target='_blank'>API Docs</a> for more information.",
        summary_type=get_results.GetResultsSummary,
        read_only=True,
        render_as="table",
        output_class=get_results.GetResultsOutput,
    )
    app.register_action(
        action=get_system_info.get_system_info,
        description="Get information about a VM",
        action_type="investigate",
        read_only=True,
        summary_type=SubscriptionSummary,
        render_as="custom",
    ).meta.view_handler = get_system_info.display_get_system_info
    app.register_action(
        action=list_resource_groups.list_resource_groups,
        description="Get the list of resource groups for the subscription",
        action_type="investigate",
        read_only=True,
        summary_type=list_resource_groups.ListResourceGroupsSummary,
        render_as="table",
    )
    app.register_action(
        action=list_security_groups.list_security_groups,
        description="Get the list of all security groups in a resource group",
        action_type="investigate",
        read_only=True,
        verbose="API limitation: Network Security Group (classic) is not part of the response.",
        summary_type=list_security_groups.ListSecurityGroupsSummary,
        render_as="table",
    )
    app.register_action(
        action=list_snapshots.list_snapshots,
        description="Get the list of snapshots under the subscription",
        action_type="investigate",
        read_only=True,
        summary_type=list_snapshots.ListSnapshotsSummary,
        render_as="table",
    )
    app.register_action(
        action=list_subnets.list_subnets,
        description="Get the list of subnets",
        action_type="investigate",
        read_only=True,
        summary_type=list_subnets.ListSubnetsSummary,
        render_as="table",
    )
    app.register_action(
        action=list_tags.list_tags,
        description="Get the names and values of all resource tags that are defined in the subscription",
        action_type="investigate",
        read_only=True,
        summary_type=list_tags.ListTagsSummary,
        render_as="custom",
    ).meta.view_handler = list_tags.display_list_tags
    app.register_action(
        action=list_virtual_networks.list_virtual_networks,
        description="Get the list of virtual networks",
        action_type="investigate",
        read_only=True,
        summary_type=list_virtual_networks.ListVirtualNetworksSummary,
        render_as="custom",
    ).meta.view_handler = list_virtual_networks.display_list_virtual_networks
    app.register_action(
        action=list_vms.list_vms,
        description="Get the list of registered VMs",
        action_type="investigate",
        read_only=True,
        summary_type=list_vms.ListVmsSummary,
        render_as="custom",
    ).meta.view_handler = list_vms.display_list_vms
    app.make_request()(make_request.make_request)
    app.register_action(
        action=redeploy_vm.redeploy_vm,
        description="Redeploy a virtual machine",
        action_type="generic",
        read_only=False,
        summary_type=redeploy_vm.RedeployVmSummary,
        render_as="table",
        output_class=redeploy_vm.RedeployVmOutput,
    )
    app.register_action(
        action=run_command.run_command,
        description="Run a command on the virtual machine",
        action_type="generic",
        read_only=False,
        verbose="Run a command or a script in an Azure Windows or Linux VM. Refer to <a href='https://learn.microsoft.com/en-us/rest/api/compute/virtual-machines/run-command?tabs=HTTP' target='_blank'>API Docs</a> for more information.",
        summary_type=run_command.RunCommandSummary,
        render_as="table",
        output_class=run_command.RunCommandOutput,
    )
    app.register_action(
        action=snapshot_vm.snapshot_vm,
        description="Take a snapshot of the VM",
        action_type="generic",
        read_only=False,
        verbose="While creating a snapshot using the COPY option, 'source_resource_id' parameter is required and while using the IMPORT option, 'source_uri' parameter is required. For the 'source_uri' parameter, the uri value should be valid page blob uri path. For more information refer to <a href='https://docs.microsoft.com/en-us/rest/api/compute/snapshots/create-or-update' target='_blank'>API Docs</a>.",
        summary_type=snapshot_vm.SnapshotVmSummary,
        render_as="table",
    )
    app.register_action(
        action=start_vm.start_vm,
        description="Start a stopped or suspended VM",
        verbose="By default returns after Azure accepts the request. Enable wait_for_completion to confirm the Azure operation finishes, within wait_timeout_seconds (default 300). This does not check SSH/RDP or application readiness. A failed wait retains operation_url and operation_status; the VM may still start, so inspect the operation before retrying.",
        action_type="correct",
        read_only=False,
        summary_type=start_vm.StartVmSummary,
        render_as="table",
        output_class=start_vm.StartVmOutput,
    )
    app.register_action(
        action=stop_vm.stop_vm,
        description="Stop a VM",
        action_type="contain",
        read_only=False,
        summary_type=stop_vm.StopVmSummary,
        render_as="table",
        output_class=stop_vm.StopVmOutput,
    )
