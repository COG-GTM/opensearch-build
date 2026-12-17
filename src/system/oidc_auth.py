# Copyright OpenSearch Contributors
# SPDX-License-Identifier: Apache-2.0
#
# The OpenSearch Contributors require contributions made to
# this file be licensed under the Apache-2.0 license or a
# compatible open source license.

import os
import time
from typing import Optional

import requests
from requests import PreparedRequest
from requests.auth import AuthBase


class OidcBearerAuth(AuthBase):
    """
    Attach an OIDC access token as a Bearer credential.

    The token comes from the OIDC client credentials grant against the issuer's token endpoint,
    discovered from {OIDC_ISSUER}/.well-known/openid-configuration. Configuration is read from the
    OIDC_ISSUER, OIDC_CLIENT_ID, OIDC_CLIENT_SECRET and optional OIDC_SCOPE environment variables.
    """

    EXPIRY_LEEWAY_SECONDS = 30

    def __init__(self, issuer: Optional[str] = None, client_id: Optional[str] = None,
                 client_secret: Optional[str] = None, scope: Optional[str] = None) -> None:
        self.issuer = issuer or os.environ.get("OIDC_ISSUER")
        self.client_id = client_id or os.environ.get("OIDC_CLIENT_ID")
        self.client_secret = client_secret or os.environ.get("OIDC_CLIENT_SECRET")
        self.scope = scope or os.environ.get("OIDC_SCOPE")
        self._access_token: Optional[str] = None
        self._expires_at = 0.0

    def __call__(self, request: PreparedRequest) -> PreparedRequest:
        request.headers["Authorization"] = f"Bearer {self.access_token()}"
        return request

    def access_token(self) -> str:
        if self._access_token and time.time() < self._expires_at - self.EXPIRY_LEEWAY_SECONDS:
            return self._access_token

        missing = [name for name, value in (("OIDC_ISSUER", self.issuer), ("OIDC_CLIENT_ID", self.client_id),
                                            ("OIDC_CLIENT_SECRET", self.client_secret)) if not value]
        if missing:
            raise ValueError(f"OIDC configuration missing: {', '.join(missing)}")

        discovery = requests.get(f"{self.issuer.rstrip('/')}/.well-known/openid-configuration", timeout=30)
        discovery.raise_for_status()

        form = {"grant_type": "client_credentials", "client_id": self.client_id, "client_secret": self.client_secret}
        if self.scope:
            form["scope"] = self.scope
        response = requests.post(discovery.json()["token_endpoint"], data=form, timeout=30)
        response.raise_for_status()
        token = response.json()

        self._access_token = token["access_token"]
        self._expires_at = time.time() + float(token.get("expires_in", 300))
        return self._access_token
