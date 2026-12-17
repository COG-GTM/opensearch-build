# Copyright OpenSearch Contributors
# SPDX-License-Identifier: Apache-2.0
#
# The OpenSearch Contributors require contributions made to
# this file be licensed under the Apache-2.0 license or a
# compatible open source license.

import os
import unittest
from unittest.mock import MagicMock, Mock, patch

import requests

from system.oidc_auth import OidcBearerAuth

OIDC_ENV = {"OIDC_ISSUER": "https://idp.example.com/", "OIDC_CLIENT_ID": "build-client", "OIDC_CLIENT_SECRET": "test-secret"}


class TestOidcBearerAuth(unittest.TestCase):
    def mock_idp(self, mock_get: Mock, mock_post: Mock, expires_in: int = 3600) -> None:
        mock_get.return_value.json.return_value = {"token_endpoint": "https://idp.example.com/oauth2/token"}
        mock_post.return_value.json.return_value = {"access_token": "token-1", "expires_in": expires_in}

    @patch.dict(os.environ, OIDC_ENV, clear=True)
    @patch("system.oidc_auth.requests.post")
    @patch("system.oidc_auth.requests.get")
    def test_sets_bearer_header_from_client_credentials(self, mock_get: Mock, mock_post: Mock) -> None:
        self.mock_idp(mock_get, mock_post)
        request = requests.Request("GET", "https://cluster.example.com/_cluster/health").prepare()

        OidcBearerAuth()(request)

        self.assertEqual(request.headers["Authorization"], "Bearer token-1")
        mock_get.assert_called_once_with("https://idp.example.com/.well-known/openid-configuration", timeout=30)
        mock_post.assert_called_once_with(
            "https://idp.example.com/oauth2/token",
            data={"grant_type": "client_credentials", "client_id": "build-client", "client_secret": "test-secret"},
            timeout=30)

    @patch.dict(os.environ, dict(OIDC_ENV, OIDC_SCOPE="opensearch"), clear=True)
    @patch("system.oidc_auth.requests.post")
    @patch("system.oidc_auth.requests.get")
    def test_sends_scope_when_configured(self, mock_get: Mock, mock_post: Mock) -> None:
        self.mock_idp(mock_get, mock_post)
        OidcBearerAuth().access_token()
        self.assertEqual(mock_post.call_args.kwargs["data"]["scope"], "opensearch")

    @patch.dict(os.environ, OIDC_ENV, clear=True)
    @patch("system.oidc_auth.requests.post")
    @patch("system.oidc_auth.requests.get")
    def test_caches_token_until_expiry(self, mock_get: Mock, mock_post: Mock) -> None:
        self.mock_idp(mock_get, mock_post)
        auth = OidcBearerAuth()
        self.assertEqual(auth.access_token(), "token-1")
        self.assertEqual(auth.access_token(), "token-1")
        self.assertEqual(mock_post.call_count, 1)

    @patch.dict(os.environ, OIDC_ENV, clear=True)
    @patch("system.oidc_auth.requests.post")
    @patch("system.oidc_auth.requests.get")
    def test_refreshes_expired_token(self, mock_get: Mock, mock_post: Mock) -> None:
        self.mock_idp(mock_get, mock_post, expires_in=0)
        auth = OidcBearerAuth()
        auth.access_token()
        auth.access_token()
        self.assertEqual(mock_post.call_count, 2)

    @patch.dict(os.environ, {"OIDC_ISSUER": "https://idp.example.com"}, clear=True)
    def test_missing_configuration(self) -> None:
        with self.assertRaises(ValueError) as context:
            OidcBearerAuth().access_token()
        self.assertEqual(str(context.exception), "OIDC configuration missing: OIDC_CLIENT_ID, OIDC_CLIENT_SECRET")

    @patch.dict(os.environ, OIDC_ENV, clear=True)
    @patch("system.oidc_auth.requests.post")
    @patch("system.oidc_auth.requests.get")
    def test_token_endpoint_error(self, mock_get: Mock, mock_post: Mock) -> None:
        self.mock_idp(mock_get, mock_post)
        mock_post.return_value.raise_for_status = MagicMock(side_effect=requests.HTTPError("401", response=None))
        with self.assertRaises(requests.HTTPError):
            OidcBearerAuth().access_token()
