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
"""Tests for OAuth callback state validation."""

from importlib import import_module
from types import SimpleNamespace
from unittest.mock import Mock

import httpx2
import pytest

from soar_sdk.auth import AuthorizationCodeFlow, ClientCredentialsFlow
from soar_sdk.auth.client import SOARAssetOAuthClient
from soar_sdk.exceptions import ActionFailure
from src.app import oauth_callback
from src.auth import (
    get_authorization_flow,
    get_azure_oauth_client,
    get_client_credentials_flow,
)
from src.consts import MS_AZURE_CODE_GENERATION_SCOPE, MS_AZURE_RESOURCE


class FakeAuthState:
    def __init__(self, state=None):
        self.state = dict(state or {})
        self.backend = SimpleNamespace(load_state=lambda: {})

    def get_all(self, force_reload=False):
        return dict(self.state)

    def put_all(self, state):
        self.state = dict(state)


def make_request(state):
    asset = SimpleNamespace(
        auth_state=FakeAuthState({"azure_admin_consent_state": "expected-state"}),
        client_id="client-id",
        tenant_id="tenant-id",
    )
    request = SimpleNamespace(
        asset=asset,
        query={"admin_consent": ["true"], "state": [state]},
    )
    return request, asset


def test_admin_consent_callback_rejects_wrong_state():
    request, asset = make_request("wrong-state")

    response = oauth_callback(request)

    assert response.status_code == 400
    assert "azure_admin_consent" not in asset.auth_state.get_all()


def test_admin_consent_callback_records_consent_for_matching_state():
    request, asset = make_request("expected-state")

    response = oauth_callback(request)

    state = asset.auth_state.get_all()
    assert response.status_code == 200
    assert state["azure_admin_consent"] == "expected-state"
    assert "azure_admin_consent_state" not in state


def make_asset():
    return SimpleNamespace(
        auth_state=FakeAuthState(),
        client_id="client-id",
        client_secret="client-secret",  # pragma: allowlist secret -- dummy test credential
        tenant_id="tenant-id",
        admin_consent=False,
    )


@pytest.mark.parametrize("grant_current_attempt", [False, True])
def test_connectivity_requires_consent_for_the_current_attempt(
    monkeypatch, grant_current_attempt
):
    app_module = import_module("src.app")
    asset = make_asset()
    asset.admin_access = True
    asset.auth_state.put_all(
        {
            "azure_admin_consent": True,
            "azure_admin_consent_state": "previous-attempt",
        }
    )
    soar = SimpleNamespace(get_asset_id=lambda: "asset-id")
    flow = Mock()
    flow.get_authorization_url.return_value = "https://login.example/authorize"
    arm_request = Mock()
    monkeypatch.setattr(
        app_module.app,
        "get_webhook_url",
        lambda route: "https://soar.example/callback",
    )
    monkeypatch.setattr(app_module, "get_authorization_flow", lambda *args: flow)
    monkeypatch.setattr(app_module, "get_access_token", Mock())
    monkeypatch.setattr(app_module, "make_azure_request", arm_request)

    def deliver_callback(_seconds):
        request = SimpleNamespace(
            asset=asset,
            query={"admin_consent": ["true"], "state": ["previous-attempt"]},
        )
        assert oauth_callback(request).status_code == 400
        if grant_current_attempt:
            nonce = asset.auth_state.get_all()["azure_admin_consent_state"]
            request.query["state"] = [nonce]
            assert oauth_callback(request).status_code == 200

    monkeypatch.setattr(app_module.time, "sleep", deliver_callback)

    if grant_current_attempt:
        app_module.test_connectivity.__wrapped__(soar, asset)
        flow.wait_for_authorization.assert_called_once()
        arm_request.assert_called_once()
    else:
        with pytest.raises(ActionFailure, match="consent was not received"):
            app_module.test_connectivity.__wrapped__(soar, asset)
        flow.get_authorization_url.assert_not_called()
        arm_request.assert_not_called()


def test_delegated_connectivity_persists_exchanged_token(monkeypatch):
    app_module = import_module("src.app")
    asset = make_asset()
    asset.admin_access = False
    soar = SimpleNamespace(get_asset_id=lambda: "asset-id")
    callback_url = "https://soar.example/callback"
    flow = get_authorization_flow(asset, "asset-id", callback_url)
    token_response = httpx2.Response(
        200,
        request=httpx2.Request("POST", flow.client.config.token_endpoint),
        json={
            "access_token": "test-access",
            "refresh_token": "test-refresh",
            "expires_in": 3600,
            "token_type": "Bearer",
        },
    )
    exchange_token = Mock(return_value=token_response)
    arm_request = Mock()
    monkeypatch.setattr(app_module.app, "get_webhook_url", lambda route: callback_url)
    monkeypatch.setattr(app_module, "get_authorization_flow", lambda *args: flow)
    monkeypatch.setattr(flow.client._http_client, "post", exchange_token)
    monkeypatch.setattr(app_module, "make_azure_request", arm_request)

    def deliver_callback(_seconds):
        session = flow.client.get_pending_session()
        assert session is not None
        request = SimpleNamespace(
            asset=asset, query={"state": [session.state], "code": ["test-code"]}
        )
        assert oauth_callback(request).status_code == 200

    monkeypatch.setattr(app_module.time, "sleep", deliver_callback)

    app_module.test_connectivity.__wrapped__(soar, asset)

    fresh_client = get_azure_oauth_client(asset)
    token = fresh_client.get_stored_token()
    assert token is not None
    assert token.access_token == "test-access"
    assert token.refresh_token == "test-refresh"
    assert fresh_client.get_pending_session() is None
    exchange_token.assert_called_once()
    arm_request.assert_called_once()


def test_delegated_auth_uses_sdk_flow_and_legacy_scope():
    flow = get_authorization_flow(
        make_asset(), "asset-id", "https://phantom.example/oauth_callback"
    )

    assert isinstance(flow, AuthorizationCodeFlow)
    assert flow._config.scope == MS_AZURE_CODE_GENERATION_SCOPE
    assert flow._extra_token_params is None


def test_client_credentials_auth_uses_sdk_flow_and_arm_resource():
    flow = get_client_credentials_flow(make_asset())

    assert isinstance(flow, ClientCredentialsFlow)
    assert flow._extra_params == {"resource": MS_AZURE_RESOURCE}


def test_delegated_token_refresh_uses_sdk_oauth_client():
    client = get_azure_oauth_client(make_asset())

    assert type(client) is SOARAssetOAuthClient
