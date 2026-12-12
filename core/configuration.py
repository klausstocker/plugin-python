"""Short-lived teacher dialog state."""

import time
from dataclasses import dataclass
from typing import Optional

from core.base_plugin import BasePlugin
from core.dto import PluginConfigDto, PluginConfigurationInfoDto, PluginQuestionDto
from core.static_resources import read_resource_text


@dataclass
class PluginConfigurationState:
    configurationID: str                                                         # Konfigurations ID
    typ: str = ""                                                                # Typ des Plugins
    name: str = ""                                                               # Name des Plugins
    config: str = ""                                                             # Configurationsstring des Plugins
    pluginPython: Optional[BasePlugin] = None                                  # Plugin das gerade bearbeitet wird
    pluginConfigurationInfoDto: Optional[PluginConfigurationInfoDto] = None      # Plugin Configurations-Information
    pluginConfigDto: Optional[PluginConfigDto] = None                            # PluginConfigDto welches aktuell gültig ist
    questionDto: Optional[PluginQuestionDto] = None                              # PluginQuestionDto der Frage welche zu dem Plugin gehört
    timeout: int = 300
    lastAccessTime: int = 0

    def touch(self) -> None:
        self.lastAccessTime = int(time.time())

    def is_expired(self) -> bool:
        if self.timeout <= 0:
            return False
        return (int(time.time()) - self.lastAccessTime) > self.timeout


class ConfigurationStore:
    def __init__(self, settings, add_question_params, log_transfer):
        self.settings = settings
        self.add_question_params = add_question_params
        self.log_transfer = log_transfer
        self.states: dict[str, PluginConfigurationState] = {}

    def cleanup_configuration_states(self) -> None:
        expired_ids = [cid for cid, state in self.states.items() if state.is_expired()]
        for cid in expired_ids:
            del self.states[cid]


    def get_configuration_state(self, configuration_id: Optional[str]) -> Optional[PluginConfigurationState]:
        if not configuration_id:
            return None

        self.cleanup_configuration_states()
        state = self.states.get(configuration_id)
        if not state:
            return None

        if state.is_expired():
            del self.states[configuration_id]
            return None

        state.touch()
        return state

    def create_or_update_configuration_state(
        self,
        configuration_id: str,
        typ: str = "",
        name: str = "",
        config: str = "",
        plugin_python: Optional[BasePlugin] = None,
        question_dto: Optional[PluginQuestionDto] = None,
        timeout: int = 300,
    ) -> PluginConfigurationState:
        self.cleanup_configuration_states()

        state = self.states.get(configuration_id)

        if state is None:
            state = PluginConfigurationState(
                configurationID=configuration_id,
                typ=typ or "",
                name=name or "",
                config=config or "",
                pluginPython = plugin_python,
                timeout=timeout,
                lastAccessTime=int(time.time()),
            )
            self.states[configuration_id] = state
        if typ is not None:
            state.typ = typ or state.typ
        if name is not None:
            state.name = name or state.name
        if config is not None:
            state.config = config
        if plugin_python is not None:
            state.pluginPython = plugin_python
        if question_dto is not None:
            state.questionDto = question_dto
        if timeout:
            state.timeout = timeout

        if state.pluginConfigDto is None:
            state.pluginConfigDto = PluginConfigDto()

        state.pluginConfigDto.configurationID = configuration_id
        state.pluginConfigDto.typ = state.typ
        state.pluginConfigDto.name = state.name
        state.pluginConfigDto.config = state.config
        state.pluginConfigDto.tagName = state.name or "plugintag"
        state.pluginConfigDto.pluginDtoUri = self.settings.external_uri + self.settings.external_open + "/reloadplugindto"
        state.pluginConfigDto.pluginDtoToken = ""

        if state.pluginConfigDto.params is None:
            state.pluginConfigDto.params = {}

        state.pluginConfigDto.params["config"] = state.config
        state.pluginConfigDto.params.pop("pluginToken", None)

        if state.pluginPython is not None:
            state.pluginConfigDto.params["help"] = read_resource_text(state.pluginPython.DETAILED_HELPFILE)
            state.pluginConfigDto.params["serviceBase"] = state.pluginPython.SERVICEPATH

            state.pluginConfigurationInfoDto = PluginConfigurationInfoDto(
                configurationID=configuration_id,
                configurationMode=state.pluginPython.configurationMode,
                useQuestion=True,
                useVars=True,
                useCVars=True,
                useMaximaVars=True,
                useMVars=True,
                addDataSet=True,
                calcMaxima=True,
                externUrl=False,
                javaScriptMethode=state.pluginPython.CONFIG_JS,
                configurationUrl=self.settings.external_uri or "",
            )

        if state.questionDto is not None:
            state.pluginConfigDto.params["vars"] = (
                state.questionDto.vars.to_java_string()
                if state.questionDto.vars is not None
                else "null"
            )
            self.add_question_params(state.pluginConfigDto, state.questionDto)

        self.log_transfer(
            "create_or_update_configuration_state",
            question=state.questionDto,
            plugin_dto=state.pluginConfigDto.pluginDto,
        )

        state.touch()
        return state
