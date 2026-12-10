**Unreleased**

* Migrated Microsoft Azure Compute to the Splunk SOAR SDK. This release requires Splunk SOAR 7.0.0 or later and supports Python 3.13 and 3.15.
* Added `make_request` for custom Azure Resource Manager requests under the asset's configured subscription.
* `start vm` still returns after submission by default. Set `wait_for_completion` to `true` to wait for Azure's start operation. The polling window is `wait_timeout_seconds` (300 by default). If polling fails or times out, check the operation before retrying.
* `run command` polls for up to 60 seconds by default. Set `wait_timeout_seconds` to a positive whole number of seconds to change that window. Azure may continue running the command after a timeout. Pass the saved `results_url` to `get results` when available and poll while `action_result.data.*.operation_status` is `Pending`.
* `run command` and `get results` wrap Azure list responses under `results.properties.output`. Update playbooks that read `action_result.data.*.results.*.message` to use `action_result.data.*.results.properties.output.*.message`. Parse the message as JSON if your playbook reads fields inside it. Azure operation objects keep their existing paths.
* `create tag` playbooks that read a tag value response from `action_result.extra_data` should use `action_result.data`. If the name is created and the value write fails, the failed result retains the created tag details.
* Collection actions follow Azure pagination and retain rows already collected if a later page fails. In `list virtual networks`, use `action_result.data.*.properties.addressSpace.addressPrefixes.*` to select individual prefixes.
* Delegated OAuth now uses a SOAR webhook in place of the legacy `/result` REST handler. Register the new callback URL as a Web redirect URI in Microsoft Entra. Run test connectivity to reauthorize an existing asset if its legacy refresh token is unusable.
