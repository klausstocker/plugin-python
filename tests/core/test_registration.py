"""Verify the setup registration protocol independently of an installed LeTTo."""

import asyncio
import json
import logging
import unittest
from unittest.mock import patch

import httpx2 as httpx

from core import registration
from core.configuration import ConfigurationStore
from core.settings import ServiceSettings


class TestRegistration(unittest.TestCase):
    def test_external_base_uri_and_reload_url(self):
        for service_path, configured_uri, expected_uri in (
            ("/plugincircuit", "https://school.example", "https://school.example/plugincircuit"),
            ("/plugincircuit", "https://school.example/plugincircuit/", "https://school.example/plugincircuit"),
            ("/pluginpython", "https://school.example/pluginpython", "https://school.example/pluginpython"),
            ("/plugincircuit", "https://proxy.example/custom", "https://proxy.example/custom"),
            ("/plugincircuit", "", ""),
        ):
            with self.subTest(service_path=service_path, configured_uri=configured_uri):
                with patch.dict("os.environ", {"letto_plugin_uri_extern": configured_uri}, clear=True):
                    settings = ServiceSettings.from_env("Plugin", "1.0", service_path, "Test", "OpenSource")
                payload = registration._build_registration_payload(settings, {})
                self.assertEqual(payload["uriExtern"], expected_uri)
                store = ConfigurationStore(settings, None, lambda *args, **kwargs: None)
                dto = store.create_or_update_configuration_state("test").pluginConfigDto
                self.assertEqual(dto.pluginDtoUri, (expected_uri or service_path) + "/api/open/reloadplugindto")

    def test_waits_until_ready_then_retries_setup(self):
        requests = []
        pings = 0
        attempts = 0

        async def handler(request):
            nonlocal pings, attempts
            requests.append(request)
            if request.url.path == "/ping":
                pings += 1
                return httpx.Response(503 if pings == 1 else 200)
            if request.url.path == registration.SETUP_ENDPOINT_REGISTER:
                attempts += 1
                return httpx.Response(503 if attempts == 1 else 201)
            return httpx.Response(200)

        with patch.dict("os.environ", {
            "LETTO_PLUGIN_URI_INTERN": "http://plugin:8080",
            "LETTO_PLUGIN_URI_EXTERN": "https://school.example/pluginpython",
            "LETTO_SETUP_URI": "http://setup:8096",
            "LETTO_USER_USER_PASSWORD": "test-password",
            "PLUGIN_REGISTER_DELAY_SECONDS": "0",
            "PLUGIN_REGISTER_RETRIES": "2",
        }, clear=True):
            settings = ServiceSettings.from_env("PythonCppPlugin", "1.0", "/pluginpython", "Klaus Stocker", "OpenSource")
        http_client = httpx.AsyncClient
        transport = httpx.MockTransport(handler)

        with patch.object(httpx, "AsyncClient", side_effect=lambda **opts: http_client(transport=transport, **opts)), \
                patch.object(registration, "get_system_info", return_value={"bs": "Linux", "ip": "172.20.0.2"}):
            asyncio.run(registration.register_plugin_in_setup(settings, "Python", logging.getLogger(__name__)))

        self.assertEqual(pings, 2)
        self.assertEqual(attempts, 2)
        self.assertEqual([request.content for request in requests if request.url.path == "/open/generalinfo"],
                         [b'"Python"', b'"Python"'])
        self.assertEqual(requests[-1].url.host, "setup")
        self.assertTrue(requests[-1].headers["Authorization"].startswith("Basic "))
        payload = json.loads(requests[-1].content)
        self.assertEqual(payload["uriIntern"], "http://plugin:8080/open")
        self.assertEqual(payload["uriExtern"], "https://school.example/pluginpython")
        self.assertEqual(payload["name"], "PythonCppPlugin")
        self.assertIs(payload["stateless"], True)
