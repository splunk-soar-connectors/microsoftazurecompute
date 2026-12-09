# Copyright (c) 2026 Splunk Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Verify the SDK-rendered Azure Compute result views."""

import json
import re
from html.parser import HTMLParser
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from soar_sdk.action_results import ActionResult
from soar_sdk.exceptions import ActionFailure
from soar_sdk.views.template_renderer import JinjaTemplateRenderer
from src.app import app


class ContextMenus(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = []

    def handle_starttag(self, tag, attrs):
        handler = dict(attrs).get("onclick")
        if tag == "a" and handler and handler.startswith("context_menu("):
            match = re.search(r"'value':(.*?) \}\], 0, 42, null, false\);$", handler)
            assert match is not None, handler
            self.values.append(json.loads(match[1]))


@pytest.fixture
def renderer():
    templates = Path(__file__).resolve().parents[1] / "templates"
    return JinjaTemplateRenderer(str(templates))


@pytest.mark.parametrize(
    ("view", "menu_values"),
    [
        ("add_network_security_group", ["engineering", "production"]),
        ("get_system_info", ["engineering", "vm-1", "operator", "guest"]),
        ("list_tags", ["environment"]),
        ("list_virtual_networks", ["engineering", "resource"]),
        ("list_vms", ["engineering", "operator", "guest"]),
    ],
)
def test_rendered_context_menu_keeps_its_complete_value(view, menu_values):
    params = {
        "resource_group_name": "engineering",
        "group_name": "production",
        "vm_name": "vm-1",
    }
    data = {
        "name": "resource",
        "tagName": "environment",
        "count": {"value": 1},
        "values": [{"tagValue": "production-tag", "count": {"value": 1}}],
        "sku": {},
        "properties": {
            "osProfile": {"adminUsername": "operator", "computerName": "guest"},
            "creationData": {},
            "faultDomain": 0,
        },
    }

    result = ActionResult(True, "", params)
    result.set_summary({"subscription_id": "asset-subscription"})
    result.add_data(data)
    render = app.get_actions()[view].meta.view_handler
    context = {"container": 42}
    html = render(view, [({}, [result])], context)

    assert context["prerender"] is True
    assert html.startswith("<div")
    assert "Subscription ID: asset-subscription" in html
    parser = ContextMenus()
    parser.feed(html)
    assert parser.values == menu_values
    if view == "list_tags":
        assert "production-tag" in html


@pytest.mark.parametrize(
    ("action", "data_paths"),
    [
        (
            "list_snapshots",
            [
                "name",
                "location",
                "properties.creationData.sourceResourceId",
                "properties.provisioningState",
            ],
        ),
        (
            "snapshot_vm",
            [
                "name",
                "location",
                "properties.creationData.createOption",
                "properties.creationData.sourceResourceId",
                "properties.diskSizeGB",
                "properties.provisioningState",
                "sku.name",
            ],
        ),
        (
            "add_application_security_group",
            ["name", "location", "id", "properties.provisioningState"],
        ),
    ],
)
def test_native_table_uses_existing_data_and_subscription_datapaths(action, data_paths):
    metadata = app.get_actions()[action].meta.model_dump()

    assert metadata["render"] == {"type": "table"}
    columns = [field for field in metadata["output"] if "column_name" in field]
    assert [field["data_path"] for field in columns] == [
        *(f"action_result.data.*.{path}" for path in data_paths),
        "action_result.summary.subscription_id",
    ]
    assert columns[-1]["column_name"] == "Subscription ID"


@pytest.mark.parametrize("view", ["list_vms", "get_system_info"])
def test_vm_views_render_with_missing_profile_fields(renderer, view):
    result = {
        "param": {"resource_group_name": "engineering", "vm_name": "vm-1"},
        "data": [
            {"name": "vm-without-profile"},
            {
                "name": "vm-without-username",
                "properties": {"osProfile": {"computerName": "guest"}},
            },
        ],
    }

    html = renderer.render_template(
        f"microsoftazurecompute_{view}.html", {"container": 42, "results": [result]}
    )

    assert "vm-without-profile" in html
    assert "vm-without-username" in html
    parser = ContextMenus()
    parser.feed(html)
    assert parser.values[-1] == "guest"
    assert None not in parser.values


def test_view_keeps_rows_and_failures_inside_their_original_result_sections():
    params = {"resource_group_name": "engineering"}
    first = ActionResult(True, "", params)
    first.set_summary({"subscription_id": "shared-subscription"})
    first.add_data({"name": "first-page-vm"})
    first.add_data({"name": "second-page-vm"})
    second = ActionResult(False, "Could not retrieve next page", params)
    second.set_summary({"subscription_id": "shared-subscription"})
    second.add_data({"name": "partial-vm"})
    empty = ActionResult(True, "", {"subscription_id": "empty-subscription"})
    older = ActionResult(True, "", params)
    older.add_data(
        {"name": "older-vm", "id": "/subscriptions/historical/resourceGroups/rg"}
    )
    no_scope = ActionResult(True, "", params)
    render = app.get_actions()["list_vms"].meta.view_handler

    html = render(
        "list_vms",
        [({}, [first, second, empty]), ({}, [older, no_scope])],
        {"container": 42},
    )

    sections = re.findall(
        r'<section class="azure-compute-result">(.*?)</section>', html, re.DOTALL
    )
    assert len(sections) == 5
    assert "Subscription ID: shared-subscription" in sections[0]
    assert "first-page-vm" in sections[0]
    assert "second-page-vm" in sections[0]
    assert "partial-vm" not in sections[0]
    assert "Subscription ID: shared-subscription" in sections[1]
    assert "partial-vm" in sections[1]
    assert "Could not retrieve next page" in sections[1]
    assert "second-page-vm" not in sections[1]
    assert "Subscription ID: empty-subscription" in sections[2]
    assert "No data found" in sections[2]
    assert "Subscription ID: historical" in sections[3]
    assert "older-vm" in sections[3]
    assert "Subscription ID: Unavailable" in sections[4]


@pytest.mark.parametrize(
    ("response", "override", "subscription", "success", "count"),
    [
        (([], None), None, "asset-subscription", True, 0),
        (([{"name": "partial-vm"}], "Page failed"), "override", "override", False, 1),
        (ActionFailure("First page failed"), "", "asset-subscription", False, None),
    ],
)
def test_registered_view_action_records_effective_subscription(
    monkeypatch, response, override, subscription, success, count
):
    module = import_module("src.actions.list_vms")
    action = app.get_actions()["list_vms"]
    monkeypatch.setattr(
        module, "make_azure_collection_request", Mock(side_effect=[response])
    )
    results = []
    monkeypatch.setattr(
        app, "actions_manager", SimpleNamespace(add_result=results.append)
    )
    asset = SimpleNamespace(subscription_id="asset-subscription")
    params = action.params_class(subscription_id=override)
    soar = SimpleNamespace(summary=None)
    soar.set_summary = lambda summary: setattr(soar, "summary", summary)
    soar.get_summary = lambda: soar.summary
    soar.get_message = lambda: ""

    assert action(params, soar=soar, asset=asset) is success

    assert len(results) == 1
    result = results[0]
    assert result.get_param() == params.model_dump()
    assert result.get_summary().get("subscription_id") == subscription
    assert result.get_summary().get("num_vms") == count
