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
import secrets
from hmac import compare_digest
from urllib.parse import urlencode

from soar_sdk.auth import AuthorizationCodeFlow, ClientCredentialsFlow
from soar_sdk.auth.client import (
    AuthorizationRequiredError,
    SOARAssetOAuthClient,
    TokenExpiredError,
)
from soar_sdk.auth.models import OAuthConfig, OAuthGrantType, OAuthState, OAuthToken

from soar_sdk.exceptions import ActionFailure
from soar_sdk.shims.phantom.encryption_helper import encryption_helper

from .consts import MS_AZURE_CODE_GENERATION_SCOPE, MS_AZURE_RESOURCE, SERVER_TOKEN_URL


def migrate_legacy_oauth_state(asset) -> None:
    """Import delegated legacy tokens once, before SDK authentication consumes them."""
    if is_client_credentials(asset):
        return
    auth_state = asset.auth_state
    current = auth_state.get_all()
    oauth = current.get("oauth")
    # A new authorization session must also win, so reauthorization can recover
    # an asset whose legacy encrypted credentials are unreadable.
    if isinstance(oauth, dict) and (oauth.get("token") or oauth.get("session")):
        return

    legacy = auth_state.backend.load_state() or {}
    if not isinstance(legacy, dict):
        return
    legacy_token = legacy.get("token")
    if not isinstance(legacy_token, dict):
        return
    access = legacy_token.get("access_token")
    refresh = legacy_token.get("refresh_token")
    if not access and not refresh:
        return

    try:
        if legacy.get("is_encrypted"):
            if access:
                access = encryption_helper.decrypt(access, auth_state.asset_id)
            if refresh:
                refresh = encryption_helper.decrypt(refresh, auth_state.asset_id)
        # Legacy expires_in is relative to issuance, not the migration time.
        # Refresh before use instead of granting a stale token a new lifetime.
        token = OAuthToken(
            access_token=access or "",
            refresh_token=refresh,
            token_type=legacy_token.get("token_type") or "Bearer",
            scope=legacy_token.get("scope"),
            expires_at=0,
        )
    except Exception:
        # Decryption/validation exceptions can contain credential values.
        raise ActionFailure(
            "Unable to migrate legacy OAuth credentials. Run test connectivity "
            "to authorize this asset again."
        ) from None

    migrated = dict(current)
    migrated["oauth"] = OAuthState(token=token, client_id=asset.client_id).model_dump(
        mode="json", exclude_none=True
    )
    auth_state.put_all(migrated)


def oauth_config(asset, redirect_uri: str | None = None) -> OAuthConfig:
    tenant = asset.tenant_id
    return OAuthConfig(
        client_id=asset.client_id,
        client_secret=asset.client_secret,
        authorization_endpoint=(
            f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize"
        ),
        token_endpoint=f"https://login.microsoftonline.com/{tenant}/oauth2/token",
        redirect_uri=redirect_uri,
        scope=None,
        grant_type=OAuthGrantType.AUTHORIZATION_CODE,
    )


def get_azure_oauth_client(
    asset, redirect_uri: str | None = None
) -> SOARAssetOAuthClient:
    migrate_legacy_oauth_state(asset)
    return SOARAssetOAuthClient(oauth_config(asset, redirect_uri), asset.auth_state)


def get_authorization_flow(
    asset, asset_id: str, redirect_uri: str
) -> AuthorizationCodeFlow:
    return AuthorizationCodeFlow(
        asset.auth_state,
        str(asset_id),
        client_id=asset.client_id,
        client_secret=asset.client_secret,
        authorization_endpoint=(
            f"https://login.microsoftonline.com/{asset.tenant_id}/oauth2/v2.0/authorize"
        ),
        token_endpoint=f"https://login.microsoftonline.com/{asset.tenant_id}/oauth2/token",
        redirect_uri=redirect_uri,
        scope=MS_AZURE_CODE_GENERATION_SCOPE,
        use_pkce=False,
        poll_timeout=120,
        poll_interval=3,
    )


def get_client_credentials_flow(asset) -> ClientCredentialsFlow:
    return ClientCredentialsFlow(
        asset.auth_state,
        client_id=asset.client_id,
        client_secret=asset.client_secret,
        token_endpoint=SERVER_TOKEN_URL.format(asset.tenant_id),
        extra_params={"resource": MS_AZURE_RESOURCE},
    )


def is_client_credentials(asset) -> bool:
    return bool(asset.admin_consent)


def create_admin_consent_state(asset) -> str:
    state = secrets.token_urlsafe(32)
    auth_state = asset.auth_state.get_all(force_reload=True)
    auth_state.pop("azure_admin_consent", None)
    auth_state["azure_admin_consent_state"] = state
    asset.auth_state.put_all(auth_state)
    return state


def record_admin_consent(asset, state: str, *, granted: bool) -> bool:
    """Validate the pending attempt and record its nonce only on approval."""
    auth_state = asset.auth_state.get_all(force_reload=True)
    expected_state = auth_state.get("azure_admin_consent_state")
    if not isinstance(expected_state, str) or not expected_state:
        return False
    if not compare_digest(expected_state.encode(), state.encode()):
        return False
    if granted:
        auth_state["azure_admin_consent"] = state
        del auth_state["azure_admin_consent_state"]
        asset.auth_state.put_all(auth_state)
    return True


def build_admin_consent_url(asset, redirect_uri: str, state: str) -> str:
    query = urlencode(
        {
            "client_id": asset.client_id,
            "redirect_uri": redirect_uri,
            "state": state,
        }
    )
    return f"https://login.microsoftonline.com/{asset.tenant_id}/adminconsent?{query}"


def get_access_token(asset, *, force_renew: bool = False) -> str:
    if is_client_credentials(asset):
        flow = get_client_credentials_flow(asset)
        token = flow.authenticate() if force_renew else flow.get_token()
        return token.access_token

    client = get_azure_oauth_client(asset)
    try:
        token = client.get_valid_token(auto_refresh=False)
        if not force_renew:
            return token.access_token
    except TokenExpiredError:
        token = client.get_stored_token()

    if token and token.refresh_token:
        return client.refresh_token(token.refresh_token).access_token
    raise AuthorizationRequiredError(
        "Unexpected OAuth state. Please run test connectivity first."
    )
