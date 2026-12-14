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
"""Render custom views using the original SOAR action results."""

import re
from collections.abc import Callable
from functools import wraps
from pathlib import Path

from soar_sdk.action_results import ActionOutput, ActionResult, OutputField
from soar_sdk.shims.phantom.action_result import ActionResult as PlatformActionResult
from soar_sdk.views.template_renderer import get_template_renderer

from .action_errors import preserve_failure_params
from .helper import is_safe_arm_path_value, resolve_subscription

type AppRuns = list[tuple[dict, list[PlatformActionResult]]]

_TEMPLATES_DIR = Path(__file__).resolve().parents[1] / "templates"
_LEADING_HTML_COMMENTS = re.compile(r"\A\s*(?:<!--.*?-->\s*)+", re.DOTALL)
_ARM_SUBSCRIPTION = re.compile(r"^/subscriptions/([^/]+)(?:/|$)", re.IGNORECASE)


class SubscriptionSummary(ActionOutput):
    subscription_id: str | None = None


class SubscriptionTableSummary(SubscriptionSummary):
    subscription_id: str | None = OutputField(column_name="Subscription ID")


def with_view_subscription(function: Callable) -> Callable:
    """Record the effective subscription even when the result has no rows."""
    handle_action = preserve_failure_params(function)

    @wraps(function)
    def wrapped(params, soar, asset):
        result = handle_action(params, soar, asset)
        if isinstance(result, tuple):
            result = ActionResult(*result)

        try:
            subscription_id = resolve_subscription(asset, params.subscription_id)
        except ValueError:
            return result

        if isinstance(result, ActionResult):
            result.set_summary(
                {**result.get_summary(), "subscription_id": subscription_id}
            )
        else:
            summary = soar.get_summary() or SubscriptionSummary()
            soar.set_summary(
                summary.model_copy(update={"subscription_id": subscription_id})
            )
        return result

    return wrapped


def _subscription_from_resource_ids(data: list[dict]) -> str | None:
    """Infer the subscription for older results when the resource IDs agree."""
    subscriptions = {}
    for row in data:
        resource_id = row.get("id")
        if isinstance(resource_id, str) and (
            match := _ARM_SUBSCRIPTION.match(resource_id)
        ):
            subscription_id = match[1]
            if is_safe_arm_path_value(subscription_id):
                subscriptions.setdefault(subscription_id.casefold(), subscription_id)
    if len(subscriptions) == 1:
        return next(iter(subscriptions.values()))
    return None


def render_action_results(template: str, all_app_runs: AppRuns, context: dict) -> str:
    """Use the platform callback directly so empty and repeated results survive."""
    results = []
    for _, action_results in all_app_runs:
        for result in action_results:
            data = result.get_data()
            params = result.get_param() or {}
            summary = result.get_summary() or {}
            subscription_id = next(
                (
                    value
                    for value in (
                        summary.get("subscription_id"),
                        params.get("subscription_id"),
                    )
                    if is_safe_arm_path_value(value)
                ),
                None,
            )
            results.append(
                {
                    "data": data,
                    "param": params,
                    "subscription_id": subscription_id
                    or _subscription_from_resource_ids(data),
                    "failure_message": result.get_message()
                    if not result.get_status()
                    else None,
                }
            )

    renderer = get_template_renderer(templates_dir=str(_TEMPLATES_DIR))
    try:
        html = renderer.render_template(template, {**context, "results": results})
    except Exception as exc:
        html = renderer.render_error_template(
            "View Rendering Failed", str(exc), "render_action_results", template
        )
    context["prerender"] = True
    return _LEADING_HTML_COMMENTS.sub("", html).lstrip()
