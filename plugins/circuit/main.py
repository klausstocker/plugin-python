"""Standalone Circuit service."""

import os
from pathlib import Path

from core.api import create_app
from core.logging import configure_logging
from core.settings import ServiceSettings
from plugins.circuit.diagnostics import log_dataset_transfer, with_request_id
from plugins.circuit.plugin import PluginCircuit
from plugins.circuit.variables import add_question_params


os.environ.setdefault("RESOURCE_DIR", str(Path(__file__).with_name("resources")))
settings = ServiceSettings.from_env(
    name="CircuitPlugin", version=PluginCircuit.VERSION, service_path=PluginCircuit.SERVICEPATH,
    author="Klaus Stocker", license="OpenSource",
)
app = create_app(
    settings=settings, plugins=[PluginCircuit],
    add_question_params=add_question_params,
    log_dataset_transfer=log_dataset_transfer,
    logger=configure_logging("plugin-circuit", None, "PLUGIN_CIRCUIT_LOG_LEVEL"),
)
app.middleware("http")(with_request_id)


@app.get(f"{PluginCircuit.SERVICEPATH}/buildhash")
def get_build_hash() -> dict[str, str]:
    return {"commitHash": os.getenv("PLUGIN_BUILD_HASH", "").strip(), "version": PluginCircuit.VERSION}
