"""Registry for the plugin types included in one application."""

import base64

from pydantic import ValidationError

from core.base_plugin import BasePlugin


class PluginRegistry:
    def __init__(self, plugins: list[type[BasePlugin]]):
        self.plugins = {plugin.TYPE: plugin for plugin in plugins}
        if len(self.plugins) != len(plugins):
            raise ValueError("Duplicate LeTTo plugin type")

    def create(self, typ: str, name: str, params: str) -> BasePlugin | None:
        plugin = self.plugins.get(typ)
        return plugin(name, params) if plugin else None


def encode_question_config(config_raw: str | None, config_model) -> str:
    if not config_raw:
        question_config = config_model()
    else:
        try:
            question_config = config_model.model_validate_json(config_raw)
        except (ValidationError, ValueError):
            question_config = config_model(indication=config_raw)

    return base64.b64encode(question_config.model_dump_json().encode("utf-8")).decode("ascii")
