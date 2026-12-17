#!/usr/bin/env python
# Copyright OpenSearch Contributors
# SPDX-License-Identifier: Apache-2.0
#
# The OpenSearch Contributors require contributions made to
# this file be licensed under the Apache-2.0 license or a
# compatible open source license.

from typing import Any

import requests

from system.oidc_auth import OidcBearerAuth

"""
This class is to run API test againt on local OpenSearch API URL with default port 9200.
It returns response status code and the response content.
"""


class ApiTest:

    def __init__(self, request_url: str, version: str) -> None:
        self.request_url = request_url
        self.auth = OidcBearerAuth()
        self.apiHeaders_accept = {"Accept": "*/*"}
        self.apiHeaders_content_type = {"Content-Type": "application/json"}
        self.apiHeaders = {}
        self.apiHeaders.update(self.apiHeaders_accept)
        self.apiHeaders.update(self.apiHeaders_content_type)

    def api_get(self) -> Any:

        response = requests.get(self.request_url, headers=self.apiHeaders, auth=self.auth, verify=False)
        return response.status_code, response.text
