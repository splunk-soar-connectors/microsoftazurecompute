# Microsoft Azure Compute

Publisher: Splunk <br>
Connector Version: 2.3.4 <br>
Product Vendor: Microsoft <br>
Product Name: Azure Compute <br>
Minimum Product Version: 7.0.0

This app implements virtualization actions for Microsoft Azure Virtual Machines

### Optional start VM completion wait

`start vm` preserves its existing submission behavior and success message when `wait_for_completion` is false or omitted. Set it to true to wait for Azure's start operation to finish. `wait_timeout_seconds` defaults to 300, must be greater than zero when waiting is enabled, and is ignored when waiting is disabled. Polling respects positive `Retry-After` seconds with a three-second fallback and caps HTTP timeouts to the remaining polling budget. Network/transport overhead can add elapsed time. The existing Azure API version is unchanged.

With waiting enabled, success means Azure reported terminal `Succeeded` (or completed the start synchronously). It does not establish guest OS, SSH/RDP, or application readiness. Returned data includes `operation_status` and the safe `operation_url` when Azure provides one, alongside VM identity and Azure response fields. Existing successful summary/message paths remain available.

Azure failure/cancellation returns a failed action result with its error details. Timeout, missing tracking headers or a polling error returns failure with completion marked unconfirmed. Failed results retain original parameters, VM identity, last known operation state and available safe tracking URL; the explanation is in the action message and summary status. Inspect Azure or the operation URL before deciding to retry: the original start may still finish. Timeout does not cancel the operation, and polling never resubmits the accepted start request. `get results` is intended for guest commands, not VM-start operation URLs. Other lifecycle and resource-creation actions keep their existing behavior.

### Run command asynchronous outcomes

After Azure accepts a command, `run command` polls for up to 60 seconds by default. Set `wait_timeout_seconds` to a positive whole number of seconds to change the polling window. The action stops polling when Azure reports a terminal state. It uses a positive `Retry-After` value in seconds or polls every three seconds when Azure provides no valid interval. Each polling request uses the remaining budget, up to 30 seconds. Network and authentication overhead can add to elapsed time. Azure can continue running the command after a timeout.

`Succeeded`: retrieve the results and retain the existing successful result fields and summary. `Failed` or `Canceled`: return a failed action result with Azure's error details. Polling timeout or status-retrieval error: return a failed result stating that completion is not confirmed. The command may still be running or may already have completed. Result-retrieval error after `Succeeded`: return failure stating that execution succeeded but its results could not be returned. This does not imply execution failed or was rolled back.

These failed results retain the original input parameters, the last known Azure response under `action_result.data.*.results`, and the available safe tracking URLs/state: `action_result.data.*.operation_url`, `action_result.data.*.results_url`, and `action_result.data.*.operation_status`. The failure explanation is also in the action message and `action_result.summary.status`. A failed result can therefore contain data; check `action_result.status` rather than data presence.

The accepted command is never resubmitted automatically. Use `get results` with the returned `results_url` (and the same subscription override, if used) to retrieve the outcome later rather than rerunning the command. If Azure supplied only an operation-status URL, retain it for inspection; it is not necessarily a command-results endpoint. Missing/unsafe tracking URLs cause a controlled failure after submission; unsafe URLs are never requested or exposed as recovery destinations.

`get results` reports HTTP 202 as a successful lookup with `action_result.data.*.operation_status` set to `Pending`. Use that field to check the same results URL again later. The Azure response body is available under `action_result.data.*.results`. For HTTP 200 operation responses, check `results.status` in that body for the Azure command outcome.

### Authentication upgrade

Existing delegated OAuth tokens are migrated automatically from legacy state into SDK auth state on the first action. Encrypted legacy tokens are decrypted with the asset ID before SDK storage encrypts the migrated state. Existing SDK OAuth tokens take precedence. Migrated tokens are refreshed before use because legacy relative expiry values cannot establish their current validity. If the legacy refresh token is missing, expired, revoked, or unreadable, run test connectivity to authorize the asset again. When reauthorizing, update the Microsoft Entra app registration's Web redirect URI to the SOAR webhook callback URL for this app's `oauth_callback` route. The callback URL is generated by SOAR for the app and asset; the legacy `/result` redirect is no longer used. Client credentials assets obtain fresh tokens using their configured credentials.

### Action result compatibility

The SDK conversion changes some action result payloads. Check `action_result.status` to determine whether an action succeeded; a nonempty `action_result.data` does not imply success. Summary status and progress messages remain available. Synthetic success `status` fields have been removed from data rows.

`create_tag`: For name-only creation, the Azure response remains in `action_result.data`, with `tagName` and `tagValue` added to the row. For creation with a value, the response moves from legacy `action_result.extra_data` to `action_result.data`, also with `tagName` and `tagValue`. When the connector creates a missing tag name and the value retry succeeds, the value row includes the Azure tag-name response under `action_result.data.*.created_tag_name`. If the connector creates the name but the value retry fails, the action fails and the data row retains the created name response, tag identity, and `failed_stage: "create_tag_value"`. The API error is available in the action result message. `start_vm`, `stop_vm`, `deallocate_vm`, `generalize_vm`, and `redeploy_vm`: Successful results include the Azure response fields plus `resource_group_name` and `vm_name`. If Azure returns an empty body, the row still contains the VM identifiers. Failed results may also include a row containing the input VM identifiers; inspect `action_result.status` and the message for outcome. `delete_vm`: Legacy success returned no data. The SDK result includes a row with `resource_group_name` and `vm_name`. `generate_token`: Legacy success returned no data. The SDK result contains an empty output row. The seven collection actions follow Azure nextLink URLs and count all returned pages. If a later page cannot be retrieved, the action fails while retaining rows collected from earlier pages; the count reflects the rows retained. Custom views display the subscription for each action result and keep its rows together. Several actions add input values to output rows for table or view context. These are not Azure response fields: `list_subnets` adds `resource_group_name` and `virtual_network_name`; `list_security_groups` adds `resource_group_name` and `group_type`; `run_command` adds `resource_group_name`, `vm_name`, and `command_id`. Consumers that depend on exact data-row shapes or key sets should account for these additions.

### Command and virtual-network output schemas

Breaking change for `run_command` and `get_results` playbooks using bare-list command responses: `results` is now always an object. A bare status list is wrapped under `results.properties.output`; Azure operation objects remain intact, including their status, times, errors and vendor fields. Messages stay strings exactly as returned by Azure, including JSON text; consumers needing structured message content must parse the string themselves.

Old bare-list payload: `{"results": [{"message": {"answer": 42}}]}`. New payload: `{"results": {"properties": {"output": [{"message": "{\"answer\": 42}"}]}}}`. Replace `action_result.data.*.results.*.message` with `action_result.data.*.results.properties.output.*.message` for bare lists and the documented 2017-03-30 operation response. The newer `value` response shape is preserved and modeled at `action_result.data.*.results.value.*.message`. `displayStatus` belongs on each status entry, not the top-level action output. The `results_url` field keeps its existing path.

`list_virtual_networks` now declares address prefixes as a list. Runtime network data is unchanged; use `action_result.data.*.properties.addressSpace.addressPrefixes.*` for individual prefixes.

Evidence: Microsoft [Run Command 2017-03-30 response example](https://learn.microsoft.com/ar-sa/rest/api/compute/virtual-machines/run-command?view=rest-compute-2017-03-30), [newer value response example](https://learn.microsoft.com/en-us/rest/api/compute/virtual-machines/run-command?view=rest-compute-2025-04-01), and [virtual network API response types](https://learn.microsoft.com/en-us/rest/api/virtualnetwork/virtual-networks/get). The [2018-11-01 resource contract](https://learn.microsoft.com/en-us/azure/templates/microsoft.network/2018-11-01/virtualnetworks) also specifies addressPrefixes as string[].

### Resource tags in action outputs

Resource tags accept arbitrary user-defined keys. Empty, null and omitted tags retain their original payload shapes. Existing playbook paths such as `action_result.data.*.tags.environment` work when that key is present; generated output metadata does not enumerate individual tag names.

### Configuration variables

This table lists the configuration variables required to operate Microsoft Azure Compute. These variables are specified when configuring a Azure Compute asset in Splunk SOAR.

VARIABLE | REQUIRED | TYPE | DESCRIPTION
-------- | -------- | ---- | -----------
**subscription_id** | required | string | Subscription ID |
**tenant_id** | required | string | Tenant ID |
**client_id** | required | string | Application (client) ID assigned to your Azure Compute app |
**client_secret** | required | password | Client Secret |
**admin_access** | required | boolean | Admin Access Required |
**admin_consent** | required | boolean | Admin consent already provided |

### Supported Actions

[test connectivity](#action-test-connectivity) - test connectivity <br>
[add application group](#action-add-application-group) - Add an application security groups in a resource group <br>
[add network group](#action-add-network-group) - Add a network security group in a resource group <br>
[get ip availability](#action-get-ip-availability) - Check if a private IP address is available for use <br>
[create tag](#action-create-tag) - Create or update a tag <br>
[deallocate vm](#action-deallocate-vm) - Shut down the virtual machine and release the compute resources. You are not billed for the compute resource that this virtual machine uses <br>
[delete vm](#action-delete-vm) - Delete a VM <br>
[generalize vm](#action-generalize-vm) - Set the state of the virtual machine to be generalized <br>
[generate token](#action-generate-token) - Generates a token <br>
[get results](#action-get-results) - Fetch the results of a previously executed run_command action <br>
[get system info](#action-get-system-info) - Get information about a VM <br>
[list resource groups](#action-list-resource-groups) - Get the list of resource groups for the subscription <br>
[list security groups](#action-list-security-groups) - Get the list of all security groups in a resource group <br>
[list snapshots](#action-list-snapshots) - Get the list of snapshots under the subscription <br>
[list subnets](#action-list-subnets) - Get the list of subnets <br>
[list tags](#action-list-tags) - Get the names and values of all resource tags that are defined in the subscription <br>
[list virtual networks](#action-list-virtual-networks) - Get the list of virtual networks <br>
[list vms](#action-list-vms) - Get the list of registered VMs <br>
[make request](#action-make-request) - Make an authenticated request to Azure Resource Manager. <br>
[redeploy vm](#action-redeploy-vm) - Redeploy a virtual machine <br>
[run command](#action-run-command) - Run a command on the virtual machine <br>
[snapshot vm](#action-snapshot-vm) - Take a snapshot of the VM <br>
[start vm](#action-start-vm) - Start a stopped or suspended VM <br>
[stop vm](#action-stop-vm) - Stop a VM

## action: 'test connectivity'

test connectivity

Type: **test** <br>
Read only: **True**

Basic test for app.

#### Action Parameters

No parameters are required for this action

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'add application group'

Add an application security groups in a resource group

Type: **generic** <br>
Read only: **False**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**group_name** | required | Name of security group to add | string | `vm management group name` |
**location** | required | Resource location | string | |
**tags** | optional | String object of resource tags. It should be in JSON format | string | |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.group_name | string | `vm management group name` | |
action_result.parameter.location | string | | |
action_result.parameter.tags | string | | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.name | string | `vm management group name` | example_name |
action_result.data.\*.location | string | | westus |
action_result.data.\*.etag | string | | W/"b6eab29d-32f4-48d2-80e1-06f8dfb3616a" |
action_result.data.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Network/applicationSecurityGroups/test_group |
action_result.data.\*.properties.provisioningState | string | | Succeeded |
action_result.data.\*.type | string | | Microsoft.Network/applicationSecurityGroups |
action_result.summary.subscription_id | string | | |
action_result.summary.status | string | | |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'add network group'

Add a network security group in a resource group

Type: **generic** <br>
Read only: **False**

The 'security_rules' parameter accept JSON format value. For non-JSON values, the parameter values will be ignored. Refer to <a href='https://docs.microsoft.com/en-us/rest/api/virtualnetwork/networksecuritygroups/createorupdate' target='_blank'>API Docs</a> for more information on adding a network security group.

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**group_name** | required | Name of security group to add | string | `vm management group name` |
**location** | required | Resource location | string | |
**tags** | optional | String object of resource tags | string | |
**default_security_rules** | optional | Comma separated list of default security rules for the network security group | string | |
**provisioning_state** | optional | The provisioning state of the public IP resource | string | |
**resource_guid** | optional | The resource GUID property of the network security group resource | string | |
**security_rules** | optional | Comma separated list of security rules of the network security group | string | |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.group_name | string | `vm management group name` | |
action_result.parameter.location | string | | |
action_result.parameter.tags | string | | |
action_result.parameter.default_security_rules | string | | |
action_result.parameter.provisioning_state | string | | |
action_result.parameter.resource_guid | string | | |
action_result.parameter.security_rules | string | | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.etag | string | | W/"12b43767-ecc7-4ed4-af5f-0c13b78dae0e" W/"d62d2fcf-970a-4955-b996-d586ea2f8a3c" |
action_result.data.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Network/networkSecurityGroups/netwGroup1 |
action_result.data.\*.location | string | | westus2 |
action_result.data.\*.name | string | | netwGroup1 |
action_result.data.\*.properties.defaultSecurityRules.\*.etag | string | | W/"12b43767-ecc7-4ed4-af5f-0c13b78dae0e" W/"d62d2fcf-970a-4955-b996-d586ea2f8a3c" |
action_result.data.\*.properties.defaultSecurityRules.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Network/networkSecurityGroups/netwGroup1/defaultSecurityRules/AllowVnetInBound |
action_result.data.\*.properties.defaultSecurityRules.\*.name | string | | AllowVnetInBound |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.access | string | | Allow |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.description | string | | Allow inbound traffic from all VMs in VNET |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.destinationAddressPrefix | string | | VirtualNetwork |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.destinationPortRange | string | | * |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.direction | string | | Inbound |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.priority | numeric | | 65000 |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.protocol | string | | * |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.provisioningState | string | | Succeeded Updating |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.sourceAddressPrefix | string | | VirtualNetwork |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.sourcePortRange | string | | * |
action_result.data.\*.properties.defaultSecurityRules.\*.type | string | | Microsoft.Network/networkSecurityGroups/defaultSecurityRules |
action_result.data.\*.properties.provisioningState | string | | Succeeded Updating |
action_result.data.\*.properties.resourceGuid | string | | 0214f54b-2274-470c-b87a-85578d05b942 |
action_result.data.\*.type | string | | Microsoft.Network/networkSecurityGroups |
action_result.summary.subscription_id | string | | |
action_result.summary.status | string | | |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'get ip availability'

Check if a private IP address is available for use

Type: **investigate** <br>
Read only: **True**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**virtual_network_name** | required | The name of the virtual network | string | `vm management virtual network` |
**ip_address** | required | The private IP address to be verified | string | `ip` `ipv6` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.virtual_network_name | string | `vm management virtual network` | |
action_result.parameter.ip_address | string | `ip` `ipv6` | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.availableAddress | string | `ip` `ipv6` | 10.1.0.4 |
action_result.summary.num_ips_available | numeric | | |
action_result.summary.available | boolean | | True False |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'create tag'

Create or update a tag

Type: **generic** <br>
Read only: **False**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**tag_name** | required | The name of the tag | string | `vm management tag name` |
**tag_value** | optional | The value of the tag to create or update | string | |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.tag_name | string | `vm management tag name` | |
action_result.parameter.tag_value | string | | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.tagName | string | | QA1 |
action_result.data.\*.tagValue | string | | QA |
action_result.data.\*.count.type | string | | Total |
action_result.data.\*.count.value | numeric | | 0 |
action_result.data.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/tagNames/QA1 |
action_result.data.\*.created_tag_name.id | string | | |
action_result.data.\*.created_tag_name.tagName | string | | |
action_result.data.\*.created_tag_name.count.type | string | | Total |
action_result.data.\*.created_tag_name.count.value | numeric | | 0 |
action_result.summary.status | string | | Successfully created tag |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'deallocate vm'

Shut down the virtual machine and release the compute resources. You are not billed for the compute resource that this virtual machine uses

Type: **contain** <br>
Read only: **False**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**vm_name** | required | The name of the virtual machine | string | `vm management virtual machine` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.vm_name | string | `vm management virtual machine` | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.resource_group_name | string | | |
action_result.data.\*.vm_name | string | | |
action_result.summary.status | string | | Successfully deallocated VM |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'delete vm'

Delete a VM

Type: **contain** <br>
Read only: **False**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**vm_name** | required | The name of the virtual machine | string | `vm management virtual machine` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.vm_name | string | `vm management virtual machine` | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.resource_group_name | string | | |
action_result.data.\*.vm_name | string | | |
action_result.summary.status | string | | Successfully deleted the vm |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'generalize vm'

Set the state of the virtual machine to be generalized

Type: **generic** <br>
Read only: **False**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**vm_name** | required | The name of the virtual machine | string | `vm management virtual machine` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.vm_name | string | `vm management virtual machine` | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.resource_group_name | string | | |
action_result.data.\*.vm_name | string | | |
action_result.summary.status | string | | Successfully generalized the vm |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'generate token'

Generates a token

Type: **generic** <br>
Read only: **False**

This action generated a new token whenever any action fails because of an invalid or expired token.

#### Action Parameters

No parameters are required for this action

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'get results'

Fetch the results of a previously executed run_command action

Type: **investigate** <br>
Read only: **True**

Commands in Azure can take up to 90 minutes to execute. This allows you to retrieve results of previously executed actions. Refer to <a href='https://docs.microsoft.com/en-us/azure/virtual-machines/windows/run-command' target='_blank'>API Docs</a> for more information.

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**results_url** | required | URL to fetch result of run command | string | `vm management results url` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.results_url | string | `vm management results url` | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.results_url | string | `vm management results url` | https://management.azure.com/subscriptions/\<subscription_id>/providers/Microsoft.Compute/locations/<location>/operations/\<operation_id>monitor=true&api-version=2017-03-30 |
action_result.data.\*.operation_status | string | | Pending |
action_result.data.\*.results.startTime | string | | |
action_result.data.\*.results.endTime | string | | |
action_result.data.\*.results.status | string | | |
action_result.data.\*.results.name | string | | |
action_result.data.\*.results.properties.output.\*.code | string | | |
action_result.data.\*.results.properties.output.\*.level | string | | |
action_result.data.\*.results.properties.output.\*.displayStatus | string | | |
action_result.data.\*.results.properties.output.\*.message | string | | |
action_result.data.\*.results.error.code | string | | |
action_result.data.\*.results.error.message | string | | |
action_result.data.\*.results.error.target | string | | |
action_result.data.\*.results.error.details.\*.code | string | | |
action_result.data.\*.results.error.details.\*.message | string | | |
action_result.data.\*.results.error.details.\*.target | string | | |
action_result.data.\*.results.error.innererror.errordetail | string | | |
action_result.data.\*.results.error.innererror.exceptiontype | string | | |
action_result.data.\*.results.value.\*.code | string | | |
action_result.data.\*.results.value.\*.level | string | | |
action_result.data.\*.results.value.\*.displayStatus | string | | |
action_result.data.\*.results.value.\*.message | string | | |
action_result.summary.status | string | | Successfully fetched result Azure command results are pending |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'get system info'

Get information about a VM

Type: **investigate** <br>
Read only: **True**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**vm_name** | required | The name of the virtual machine | string | `vm management virtual machine` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.vm_name | string | `vm management virtual machine` | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Compute/virtualMachines/testVM |
action_result.data.\*.location | string | | westus |
action_result.data.\*.name | string | `vm management virtual machine` | testVM |
action_result.data.\*.properties.diagnosticsProfile.bootDiagnostics.enabled | boolean | | True False |
action_result.data.\*.properties.diagnosticsProfile.bootDiagnostics.storageUri | string | `url` | https://myresourcegroup1diag311.blob.core.windows.net/ |
action_result.data.\*.properties.hardwareProfile.vmSize | string | | Standard_B1s |
action_result.data.\*.properties.networkProfile.networkInterfaces.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Network/networkInterfaces/testvm133 |
action_result.data.\*.properties.osProfile.adminUsername | string | `user name` | test |
action_result.data.\*.properties.osProfile.allowExtensionOperations | boolean | | True False |
action_result.data.\*.properties.osProfile.computerName | string | `vm management virtual machine` | testVM |
action_result.data.\*.properties.osProfile.linuxConfiguration.disablePasswordAuthentication | boolean | | True False |
action_result.data.\*.properties.osProfile.linuxConfiguration.provisionVMAgent | boolean | | True False |
action_result.data.\*.properties.osProfile.windowsConfiguration.enableAutomaticUpdates | boolean | | True False |
action_result.data.\*.properties.osProfile.windowsConfiguration.provisionVMAgent | boolean | | True False |
action_result.data.\*.properties.provisioningState | string | | Updating |
action_result.data.\*.properties.storageProfile.imageReference.offer | string | | UbuntuServer |
action_result.data.\*.properties.storageProfile.imageReference.publisher | string | | Canonical |
action_result.data.\*.properties.storageProfile.imageReference.sku | string | | 18.04-LTS |
action_result.data.\*.properties.storageProfile.imageReference.version | string | | latest |
action_result.data.\*.properties.storageProfile.osDisk.caching | string | | ReadWrite |
action_result.data.\*.properties.storageProfile.osDisk.createOption | string | | FromImage |
action_result.data.\*.properties.storageProfile.osDisk.diskSizeGB | numeric | | 30 |
action_result.data.\*.properties.storageProfile.osDisk.managedDisk.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Compute/disks/testVM_OsDisk_1_1c75b0f4f5df46ba88997aac183d8ad6 |
action_result.data.\*.properties.storageProfile.osDisk.managedDisk.storageAccountType | string | | Premium_LRS |
action_result.data.\*.properties.storageProfile.osDisk.name | string | | testVM_OsDisk_1_1c75b0f4f5df46ba88997aac183d8ad6 |
action_result.data.\*.properties.storageProfile.osDisk.osType | string | | Linux |
action_result.data.\*.properties.storageProfile.osDisk.vhd.uri | string | | https://testdisks466.blob.core.windows.net/vhds/unmanagedVM20190125164741.vhd |
action_result.data.\*.properties.vmId | string | | 58a871bc-1cbb-4a86-8603-a73527071c74 |
action_result.data.\*.resources.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myresourcegroup1/providers/Microsoft.Compute/virtualMachines/virtualMachine1/extensions/OmsAgentForLinux |
action_result.data.\*.resources.\*.location | string | | eastus |
action_result.data.\*.resources.\*.name | string | | OmsAgentForLinux |
action_result.data.\*.resources.\*.properties.autoUpgradeMinorVersion | boolean | | True False |
action_result.data.\*.resources.\*.properties.provisioningState | string | | Updating |
action_result.data.\*.resources.\*.properties.publisher | string | | Microsoft.EnterpriseCloud.Monitoring |
action_result.data.\*.resources.\*.properties.settings.azureResourceId | string | | |
action_result.data.\*.resources.\*.properties.settings.stopOnMultipleConnections | string | | true |
action_result.data.\*.resources.\*.properties.settings.workspaceId | string | | 4a6116d3-9349-40bb-8b06-ac937da327b6 |
action_result.data.\*.resources.\*.properties.type | string | | OmsAgentForLinux |
action_result.data.\*.resources.\*.properties.typeHandlerVersion | string | | 1.4 |
action_result.data.\*.resources.\*.type | string | | Microsoft.Compute/virtualMachines/extensions |
action_result.data.\*.type | string | | Microsoft.Compute/virtualMachines |
action_result.summary.subscription_id | string | | |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'list resource groups'

Get the list of resource groups for the subscription

Type: **investigate** <br>
Read only: **True**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.name | string | `vm management resource group` | DefaultResourceGroup-EUS |
action_result.data.\*.location | string | | eastus |
action_result.data.\*.properties.provisioningState | string | | Succeeded |
action_result.data.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/DefaultResourceGroup-EUS |
action_result.summary.num_resource_groups | numeric | | 4 |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'list security groups'

Get the list of all security groups in a resource group

Type: **investigate** <br>
Read only: **True**

API limitation: Network Security Group (classic) is not part of the response.

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**group_type** | required | Type of security group to query | string | |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.group_type | string | | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.resource_group_name | string | | |
action_result.data.\*.name | string | `vm management group name` | appSGtest |
action_result.data.\*.group_type | string | | |
action_result.data.\*.location | string | | westus |
action_result.data.\*.properties.defaultSecurityRules.\*.etag | string | | W/"d086e328-28dc-4534-8f54-1373c8d4f255" |
action_result.data.\*.properties.defaultSecurityRules.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/test/providers/Microsoft.Network/networkSecurityGroups/aaaaa-nsg/defaultSecurityRules/AllowVnetInBound |
action_result.data.\*.properties.defaultSecurityRules.\*.name | string | | AllowVnetInBound |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.access | string | | Allow |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.description | string | | Allow inbound traffic from all VMs in VNET |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.destinationAddressPrefix | string | | VirtualNetwork |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.destinationPortRange | string | | * |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.direction | string | | Inbound |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.priority | numeric | | 65000 |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.protocol | string | | * |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.provisioningState | string | | Succeeded |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.sourceAddressPrefix | string | | VirtualNetwork |
action_result.data.\*.properties.defaultSecurityRules.\*.properties.sourcePortRange | string | | * |
action_result.data.\*.properties.defaultSecurityRules.\*.type | string | | Microsoft.Network/networkSecurityGroups/defaultSecurityRules |
action_result.data.\*.properties.networkInterfaces.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/test/providers/Microsoft.Network/networkInterfaces/aaaaa382 |
action_result.data.\*.properties.provisioningState | string | | Succeeded |
action_result.data.\*.properties.resourceGuid | string | | 93cab2f8-f56e-44f1-b804-886405bd362a |
action_result.data.\*.properties.securityRules.\*.etag | string | | W/"1c2086b4-b285-41f2-8ce0-9898a57f60ad" |
action_result.data.\*.properties.securityRules.\*.id | string | | /subscriptions/4c357906-2c22-4d91-98aa-180d9a85a370/resourceGroups/Test_Group/providers/Microsoft.Network/networkSecurityGroups/test.vm-3-nsg/securityRules/SSH |
action_result.data.\*.properties.securityRules.\*.name | string | | SSH |
action_result.data.\*.properties.securityRules.\*.properties.access | string | | Allow |
action_result.data.\*.properties.securityRules.\*.properties.destinationAddressPrefix | string | | * |
action_result.data.\*.properties.securityRules.\*.properties.destinationPortRange | string | | 22 |
action_result.data.\*.properties.securityRules.\*.properties.direction | string | | Inbound |
action_result.data.\*.properties.securityRules.\*.properties.priority | numeric | | 300 |
action_result.data.\*.properties.securityRules.\*.properties.protocol | string | | TCP |
action_result.data.\*.properties.securityRules.\*.properties.sourceAddressPrefix | string | | * |
action_result.data.\*.properties.securityRules.\*.properties.sourcePortRange | string | | * |
action_result.data.\*.properties.securityRules.\*.type | string | | Microsoft.Network/networkSecurityGroups/securityRules |
action_result.data.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Network/applicationSecurityGroups/appSGtest |
action_result.data.\*.etag | string | | W/"bc870279-4d7a-4ced-a4b1-0311c27b5111" |
action_result.data.\*.type | string | | Microsoft.Network/applicationSecurityGroups |
action_result.summary.num_security_groups | numeric | | 4 |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'list snapshots'

Get the list of snapshots under the subscription

Type: **investigate** <br>
Read only: **True**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | optional | The name of the resource group | string | `vm management resource group` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.name | string | `vm management tag name` | mySnapshot1 |
action_result.data.\*.location | string | | westus |
action_result.data.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Compute/snapshots/mySnapshot1 |
action_result.data.\*.properties.creationData.createOption | string | | Copy |
action_result.data.\*.properties.creationData.sourceResourceId | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/MYRESOURCEGROUP1/providers/Microsoft.Compute/disks/testVM_OsDisk_1_1c75b0f4f5df46ba88997aac183d8ad6 |
action_result.data.\*.properties.creationData.sourceUri | string | | https://testdisks466.blob.core.windows.net/vhds/unmanagedVM20190125164741.vhd |
action_result.data.\*.properties.diskSizeGB | numeric | | 30 |
action_result.data.\*.properties.diskState | string | | Unattached |
action_result.data.\*.properties.osType | string | | Linux |
action_result.data.\*.properties.provisioningState | string | | Succeeded |
action_result.data.\*.properties.timeCreated | string | | 2019-01-17T20:55:06.9032116+00:00 |
action_result.data.\*.sku.name | string | | Standard_LRS |
action_result.data.\*.sku.tier | string | | Standard |
action_result.data.\*.type | string | | Microsoft.Compute/snapshots |
action_result.summary.subscription_id | string | | |
action_result.summary.num_snapshots | numeric | | |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'list subnets'

Get the list of subnets

Type: **investigate** <br>
Read only: **True**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**virtual_network_name** | required | The name of the virtual network | string | `vm management virtual network` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.virtual_network_name | string | `vm management virtual network` | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.resource_group_name | string | | |
action_result.data.\*.virtual_network_name | string | | |
action_result.data.\*.name | string | | default |
action_result.data.\*.etag | string | | W/"2290fbd6-434f-410c-a80a-3e66f030cdb2" |
action_result.data.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Network/virtualNetworks/myNetworkInterface1/subnets/default |
action_result.data.\*.properties.addressPrefix | string | | 10.1.0.0/24 |
action_result.data.\*.properties.ipConfigurations.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/test/providers/Microsoft.Network/networkInterfaces/unmanagedvm260/ipConfigurations/ipconfig1 |
action_result.data.\*.properties.provisioningState | string | | Succeeded |
action_result.data.\*.type | string | | Microsoft.Network/virtualNetworks/subnets |
action_result.summary.num_subnets | numeric | | 4 |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'list tags'

Get the names and values of all resource tags that are defined in the subscription

Type: **investigate** <br>
Read only: **True**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.count.type | string | | Total |
action_result.data.\*.count.value | numeric | | 22 |
action_result.data.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/tagNames/author |
action_result.data.\*.tagName | string | `vm management tag name` | author |
action_result.data.\*.values.\*.count.type | string | | Total |
action_result.data.\*.values.\*.count.value | numeric | | 22 |
action_result.data.\*.values.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/tagNames/author/tagValues/appdev |
action_result.data.\*.values.\*.tagValue | string | | appdev |
action_result.summary.subscription_id | string | | |
action_result.summary.num_tags | numeric | | |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'list virtual networks'

Get the list of virtual networks

Type: **investigate** <br>
Read only: **True**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | optional | The name of the resource group | string | `vm management resource group` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.etag | string | | W/"afd6a89a-57fd-4eb4-bcbf-49ee9d377fc5" |
action_result.data.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Network/virtualNetworks/myNetworkInterface1 |
action_result.data.\*.location | string | | westus |
action_result.data.\*.name | string | `vm management virtual network` | myNetworkInterface1 |
action_result.data.\*.properties.addressSpace.addressPrefixes.\* | string | | 10.0.0.0/24 |
action_result.data.\*.properties.enableDdosProtection | boolean | | True False |
action_result.data.\*.properties.enableVmProtection | boolean | | True False |
action_result.data.\*.properties.provisioningState | string | | Succeeded |
action_result.data.\*.properties.resourceGuid | string | | 1b6e07c0-a869-4a24-abfe-e93390cd0095 |
action_result.data.\*.properties.subnets.\*.etag | string | | W/"afd6a89a-57fd-4eb4-bcbf-49ee9d377fc5" |
action_result.data.\*.properties.subnets.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Network/virtualNetworks/myNetworkInterface1/subnets/default |
action_result.data.\*.properties.subnets.\*.name | string | | default |
action_result.data.\*.properties.subnets.\*.properties.addressPrefix | string | | 10.1.0.0/24 |
action_result.data.\*.properties.subnets.\*.properties.ipConfigurations.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Network/networkInterfaces/testvm133/ipConfigurations/ipconfig1 |
action_result.data.\*.properties.subnets.\*.properties.provisioningState | string | | Succeeded |
action_result.data.\*.properties.subnets.\*.type | string | | Microsoft.Network/virtualNetworks/subnets |
action_result.data.\*.type | string | | Microsoft.Network/virtualNetworks |
action_result.summary.subscription_id | string | | |
action_result.summary.num_virtual_networks | numeric | | |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'list vms'

Get the list of registered VMs

Type: **investigate** <br>
Read only: **True**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | optional | Name of the resource group | string | `vm management resource group` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/MYRESOURCEGROUP1/providers/Microsoft.Compute/virtualMachines/virtualMachine1 |
action_result.data.\*.location | string | | eastus |
action_result.data.\*.name | string | `vm management virtual machine` | virtualMachine1 |
action_result.data.\*.properties.diagnosticsProfile.bootDiagnostics.enabled | boolean | | True False |
action_result.data.\*.properties.diagnosticsProfile.bootDiagnostics.storageUri | string | `url` | https://myresourcegroup1diag406.blob.core.windows.net/ |
action_result.data.\*.properties.hardwareProfile.vmSize | string | | Standard_B1s |
action_result.data.\*.properties.networkProfile.networkInterfaces.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Network/networkInterfaces/virtualmachine1259 |
action_result.data.\*.properties.osProfile.adminUsername | string | `user name` | test-user |
action_result.data.\*.properties.osProfile.allowExtensionOperations | boolean | | True False |
action_result.data.\*.properties.osProfile.computerName | string | `vm management virtual machine` | virtualMachine1 |
action_result.data.\*.properties.osProfile.linuxConfiguration.disablePasswordAuthentication | boolean | | True False |
action_result.data.\*.properties.osProfile.linuxConfiguration.provisionVMAgent | boolean | | True False |
action_result.data.\*.properties.osProfile.linuxConfiguration.ssh.publicKeys.\*.keyData | string | | ssh-rsa sample_rsa_AAAbWxYa/Cw
I3pXrnLZbh2obel1riER4uqamt1mbM+maPPxCCyBDyDIy31
KTDYhRJ7j2vNbaa5Oyt6H8Zasypmpzth2jEwKDDi62EkQTyrNsm/CFkycMuflVZx
eVxXjIFG2ix0ENkSg1VXbAb6Nz0r+zBFXkOppdpSe/j+oqKihw7KjFLe0YtIwxiN
Fu0MHCBBvdSBmFtzrhkk3g7bnMqbD8JQdzKgkNW4xM9
ZRjXtwdsn7XOVcNsJ2K0e4u5xJfb6RmBQAh3IplVXX
GOMl3d9S/AWmL2FLO/j9250ntbi2BsU+g0G6E
cpC9JxMu5laUd/Cee2EhG+27U51nzE4O/eaVQwNAEKdYRYP9rocOisx
peqy6TbUwnrrir/4y8woNYso+R4k= generated-by-azure |
action_result.data.\*.properties.osProfile.linuxConfiguration.ssh.publicKeys.\*.path | string | | /home/azureuser/.ssh/authorized_keys |
action_result.data.\*.properties.osProfile.windowsConfiguration.enableAutomaticUpdates | boolean | | True False |
action_result.data.\*.properties.osProfile.windowsConfiguration.provisionVMAgent | boolean | | True False |
action_result.data.\*.properties.provisioningState | string | | Succeeded |
action_result.data.\*.properties.storageProfile.imageReference.offer | string | | UbuntuServer |
action_result.data.\*.properties.storageProfile.imageReference.publisher | string | | Canonical |
action_result.data.\*.properties.storageProfile.imageReference.sku | string | | 18.04-LTS |
action_result.data.\*.properties.storageProfile.imageReference.version | string | | latest |
action_result.data.\*.properties.storageProfile.osDisk.caching | string | | ReadWrite |
action_result.data.\*.properties.storageProfile.osDisk.createOption | string | | FromImage |
action_result.data.\*.properties.storageProfile.osDisk.diskSizeGB | numeric | | 30 |
action_result.data.\*.properties.storageProfile.osDisk.managedDisk.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Compute/disks/virtualMachine1_OsDisk_1_3475f0acf8aa4d3e8daa84c7327adde1 |
action_result.data.\*.properties.storageProfile.osDisk.managedDisk.storageAccountType | string | | StandardSSD_LRS |
action_result.data.\*.properties.storageProfile.osDisk.name | string | | virtualMachine1_OsDisk_1_3475f0acf8aa4d3e8daa84c7327adde1 |
action_result.data.\*.properties.storageProfile.osDisk.osType | string | | Linux |
action_result.data.\*.properties.storageProfile.osDisk.vhd.uri | string | | https://testdisks466.blob.core.windows.net/vhds/unmanagedVM20190125164741.vhd |
action_result.data.\*.properties.vmId | string | | 6ead047c-7405-4f68-a0da-0b12fd99e185 |
action_result.data.\*.resources.\*.id | string | | /subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/MYRESOURCEGROUP1/providers/Microsoft.Compute/virtualMachines/virtualMachine1/extensions/OmsAgentForLinux |
action_result.data.\*.type | string | | Microsoft.Compute/virtualMachines |
action_result.summary.subscription_id | string | | |
action_result.summary.num_vms | numeric | | |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'make request'

Make an authenticated request to Azure Resource Manager.

Type: **generic** <br>
Read only: **False**

'make request' action for the app. Used to handle arbitrary HTTP requests with the app's asset

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**http_method** | required | The HTTP method to use for the request. | string | |
**endpoint** | required | Azure Resource Manager endpoint path relative to the configured subscription. Example: '/resourceGroups/{resourceGroupName}/providers/Microsoft.Compute/virtualMachines'. Pass api-version and other query values in query_parameters. Do not include the base URL or a '/subscriptions/{subscriptionId}' prefix. | string | |
**headers** | optional | The headers to send with the request (JSON object). An example is {'Content-Type': 'application/json'} | string | |
**query_parameters** | optional | Parameters to append to the URL (JSON object or query string). An example is ?key=value&key2=value2 | string | |
**body** | optional | The body to send with the request (JSON object). An example is {'key': 'value', 'key2': 'value2'} | string | |
**timeout** | optional | The timeout for the request in seconds. | numeric | |
**verify_ssl** | optional | TLS certificate verification is required. Only True is supported. | boolean | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.http_method | string | | |
action_result.parameter.endpoint | string | | |
action_result.parameter.headers | string | | |
action_result.parameter.query_parameters | string | | |
action_result.parameter.body | string | | |
action_result.parameter.timeout | numeric | | |
action_result.parameter.verify_ssl | boolean | | |
action_result.data.\*.status_code | numeric | | 200 404 500 |
action_result.data.\*.response_body | string | | {"key": "value"} |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'redeploy vm'

Redeploy a virtual machine

Type: **generic** <br>
Read only: **False**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**vm_name** | required | The name of the virtual machine | string | `vm management virtual machine` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.vm_name | string | `vm management virtual machine` | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.resource_group_name | string | | |
action_result.data.\*.vm_name | string | | |
action_result.summary.status | string | | Successfully redeployed the vm |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'run command'

Run a command on the virtual machine

Type: **generic** <br>
Read only: **False**

Run a command or a script in an Azure Windows or Linux VM. Refer to <a href='https://learn.microsoft.com/en-us/rest/api/compute/virtual-machines/run-command?tabs=HTTP' target='_blank'>API Docs</a> for more information.

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**vm_name** | required | The name of the virtual machine | string | `vm management virtual machine` |
**command_id** | required | The command to run against the VM | string | `vm management command id` |
**script** | optional | The script to be executed. When this value is given, the given script will override the default script of the command | string | |
**script_parameters** | optional | The run command parameters | string | |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |
**wait_timeout_seconds** | optional | Polling window in seconds after Azure accepts the command. Must be greater than zero | numeric | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.vm_name | string | `vm management virtual machine` | |
action_result.parameter.command_id | string | `vm management command id` | |
action_result.parameter.script | string | | |
action_result.parameter.script_parameters | string | | |
action_result.parameter.subscription_id | string | | |
action_result.parameter.wait_timeout_seconds | numeric | | |
action_result.data.\*.operation_url | string | `url` | |
action_result.data.\*.operation_status | string | | |
action_result.data.\*.resource_group_name | string | | |
action_result.data.\*.vm_name | string | | |
action_result.data.\*.command_id | string | | |
action_result.data.\*.script | string | | |
action_result.data.\*.script_parameters | string | | |
action_result.data.\*.results_url | string | `vm management results url` | https://management.azure.com/subscriptions/\<subscription_id>/providers/Microsoft.Compute/locations/<location>/operations/\<operation_id>monitor=true&api-version=2017-03-30 |
action_result.data.\*.results.startTime | string | | |
action_result.data.\*.results.endTime | string | | |
action_result.data.\*.results.status | string | | |
action_result.data.\*.results.name | string | | |
action_result.data.\*.results.properties.output.\*.code | string | | |
action_result.data.\*.results.properties.output.\*.level | string | | |
action_result.data.\*.results.properties.output.\*.displayStatus | string | | |
action_result.data.\*.results.properties.output.\*.message | string | | |
action_result.data.\*.results.error.code | string | | |
action_result.data.\*.results.error.message | string | | |
action_result.data.\*.results.error.target | string | | |
action_result.data.\*.results.error.details.\*.code | string | | |
action_result.data.\*.results.error.details.\*.message | string | | |
action_result.data.\*.results.error.details.\*.target | string | | |
action_result.data.\*.results.error.innererror.errordetail | string | | |
action_result.data.\*.results.error.innererror.exceptiontype | string | | |
action_result.data.\*.results.value.\*.code | string | | |
action_result.data.\*.results.value.\*.level | string | | |
action_result.data.\*.results.value.\*.displayStatus | string | | |
action_result.data.\*.results.value.\*.message | string | | |
action_result.summary.status | string | | Successfully executed command |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'snapshot vm'

Take a snapshot of the VM

Type: **generic** <br>
Read only: **False**

While creating a snapshot using the COPY option, 'source_resource_id' parameter is required and while using the IMPORT option, 'source_uri' parameter is required. For the 'source_uri' parameter, the uri value should be valid page blob uri path. For more information refer to <a href='https://docs.microsoft.com/en-us/rest/api/compute/snapshots/create-or-update' target='_blank'>API Docs</a>.

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**snapshot_name** | required | The name of the snapshot that is being created. The name can't be changed after the snapshot is created. Supported characters for the name are a-z, A-Z, 0-9, and \_. The max name length is 80 characters | string | |
**location** | required | Resource location | string | |
**create_option** | required | Source for disk's creation | string | |
**source_resource_id** | optional | If create_option is Copy, this is the ARM ID of the source snapshot or disk | string | |
**source_uri** | optional | If create_option is Import, this is the URI of a blob to be imported into a managed disk | string | |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.snapshot_name | string | | |
action_result.parameter.location | string | | |
action_result.parameter.create_option | string | | |
action_result.parameter.source_resource_id | string | | |
action_result.parameter.source_uri | string | | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.name | string | | my_new_snapshot |
action_result.data.\*.location | string | | West US |
action_result.data.\*.properties.creationData.createOption | string | | Copy |
action_result.data.\*.properties.creationData.sourceResourceId | string | | subscriptions/a81fccf8-0405-43ae-990c-ab1389e40c6d/resourceGroups/myResourceGroup1/providers/Microsoft.Compute/snapshots/mySnapshot1 |
action_result.data.\*.properties.creationData.sourceUri | string | | https://testdisks466.blob.core.windows.net/vhds/unmanagedVM20190125164741.vhd |
action_result.data.\*.properties.diskSizeBytes | numeric | | 13636730880 |
action_result.data.\*.properties.diskSizeGB | numeric | | 30 |
action_result.data.\*.properties.faultDomain | numeric | `domain` | 0 |
action_result.data.\*.properties.isArmResource | boolean | | True False |
action_result.data.\*.properties.osType | string | | Linux |
action_result.data.\*.properties.provisioningState | string | | Updating |
action_result.data.\*.sku.name | string | | Standard_LRS |
action_result.data.\*.sku.tier | string | | Standard |
action_result.summary.subscription_id | string | | |
action_result.summary.status | string | | |
action_result.summary.provisioning_state | string | | |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'start vm'

Start a stopped or suspended VM

Type: **correct** <br>
Read only: **False**

By default returns after Azure accepts the request. Enable wait_for_completion to confirm the Azure operation finishes, within wait_timeout_seconds (default 300). This does not check SSH/RDP or application readiness. A failed wait retains operation_url and operation_status; the VM may still start, so inspect the operation before retrying.

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**vm_name** | required | The name of the virtual machine | string | `vm management virtual machine` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |
**wait_for_completion** | optional | Wait for Azure's start operation to complete. Does not check SSH, RDP, or application readiness | boolean | |
**wait_timeout_seconds** | optional | Maximum polling window in seconds when wait_for_completion is true. Must be greater than zero | numeric | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.vm_name | string | `vm management virtual machine` | |
action_result.parameter.subscription_id | string | | |
action_result.parameter.wait_for_completion | boolean | | |
action_result.parameter.wait_timeout_seconds | numeric | | |
action_result.data.\*.operation_url | string | `url` | |
action_result.data.\*.operation_status | string | | |
action_result.data.\*.resource_group_name | string | | |
action_result.data.\*.vm_name | string | | |
action_result.summary.status | string | | Successfully started VM |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

## action: 'stop vm'

Stop a VM

Type: **contain** <br>
Read only: **False**

#### Action Parameters

PARAMETER | REQUIRED | DESCRIPTION | TYPE | CONTAINS
--------- | -------- | ----------- | ---- | --------
**resource_group_name** | required | The name of the resource group | string | `vm management resource group` |
**vm_name** | required | The name of the virtual machine | string | `vm management virtual machine` |
**subscription_id** | optional | Subscription ID to overwrite asset configuration value | string | |

#### Action Output

DATA PATH | TYPE | CONTAINS | EXAMPLE VALUES
--------- | ---- | -------- | --------------
action_result.status | string | | success failure |
action_result.message | string | | |
action_result.parameter.resource_group_name | string | `vm management resource group` | |
action_result.parameter.vm_name | string | `vm management virtual machine` | |
action_result.parameter.subscription_id | string | | |
action_result.data.\*.resource_group_name | string | | |
action_result.data.\*.vm_name | string | | |
action_result.summary.status | string | | Successfully stopped VM |
summary.total_objects | numeric | | 1 |
summary.total_objects_successful | numeric | | 1 |

______________________________________________________________________

Auto-generated Splunk SOAR Connector documentation.

Copyright 2026 Splunk Inc.

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing,
software distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and limitations under the License.
