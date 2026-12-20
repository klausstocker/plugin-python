"""Service identity and runtime environment settings."""

import os
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class ServiceSettings:
    name: str
    version: str
    author: str
    license: str
    service_path: str
    setup_uri: str
    setup_password: str
    internal_uri: str
    external_uri: str
    network_address: str
    container_name: str
    register_on_ready: bool
    register_retries: int
    register_delay: float

    @classmethod
    def from_env(cls, name: str, version: str, service_path: str, author: str, license: str):
        setup_uri = os.getenv(
            "letto_setup_uri", os.getenv("LETTO_SETUP_URI", "http://letto-setup.nw-letto:8096"),
        ).rstrip("/")
        setup_password = os.getenv("letto_user_user_password", os.getenv("LETTO_USER_USER_PASSWORD", ""))
        register_on_ready = os.getenv("PLUGIN_REGISTER_ON_READY", "true").lower() == "true"
        register_retries = int(os.getenv("PLUGIN_REGISTER_RETRIES", "30"))
        register_delay = float(os.getenv("PLUGIN_REGISTER_DELAY_SECONDS", "1.0"))
        network_address = os.getenv("network_letto_address", os.getenv("NETWORK_LETTO_ADDRESS", name))
        container_name = os.getenv("docker_container_name", os.getenv("DOCKER_CONTAINER_NAME", name))
        internal_uri = os.getenv(
            "letto_plugin_uri_intern",
            os.getenv("LETTO_PLUGIN_URI_INTERN", f"http://{network_address}.nw-letto:8080"),
        )
        service_path = service_path.rstrip("/")
        external_uri = os.getenv("letto_plugin_uri_extern", os.getenv("LETTO_PLUGIN_URI_EXTERN", "")).rstrip("/")
        if external_uri and not urlsplit(external_uri).path:
            external_uri += service_path
        return cls(
            name=name,
            version=version,
            author=author,
            license=license,
            service_path=service_path,
            setup_uri=setup_uri,
            setup_password=setup_password,
            internal_uri=internal_uri,
            external_uri=external_uri,
            network_address=network_address,
            container_name=container_name,
            register_on_ready=register_on_ready,
            register_retries=register_retries,
            register_delay=register_delay,
        )

    @property
    def external_open(self) -> str:
        return f"{self.service_path}/api/open"

    @property
    def external_open_url(self) -> str:
        return f"{self.external_uri or self.service_path}/api/open"

    def public_service_url(self, service_path: str, request_base_url: str) -> str:
        if not self.external_uri:
            return request_base_url.rstrip("/") + service_path
        if service_path == self.service_path:
            return self.external_uri
        if self.external_uri.endswith(self.service_path):
            return self.external_uri[:-len(self.service_path)] + service_path
        # A custom public alias of the primary plugin can coexist with the other service paths.
        return urlsplit(self.external_uri)._replace(path=service_path, query="", fragment="").geturl()
