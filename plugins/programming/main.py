"""FastAPI entry point for the three Programming plugins."""

import json
from typing import Any, Optional
from plugins.programming.code_execution_endpoints import router as code_execution_router
from core.dto import CalcErgebnisDto, PluginConfigDto, PluginDto, PluginQuestionDto, VarDto, VarHashDto
from plugins.programming.execution_feedback import initialize_teacher_secrets, teacher_params
from core.api import create_app
from core.logging import TRACE_LOG_LEVEL
from core.registry import encode_question_config
from core.settings import ServiceSettings
from plugins.programming.cpp_execution_endpoints import router as cpp_execution_router
from plugins.programming.sql_execution_endpoints import router as sql_execution_router
from plugins.programming.dataset_helper import extract_question_dataset_variables
from dataclasses import asdict
from shared.question_config import QuestionConfigDto

from plugins.programming.cpp_plugin import PluginCpp
from plugins.programming.python_plugin import PluginPython
from plugins.programming.sql_plugin import PluginSQL
from plugins.programming.settings import (
    CONF_APPLICATION_NAME, CONF_PLUGIN_AUTHOR, CONF_PLUGIN_LICENSE, CONF_VERSION, SERVICEPATH, logger,
)


def encode_question_config_base64(config_raw: Optional[str], config_model=QuestionConfigDto) -> str:
    return encode_question_config(config_raw, config_model)


def _calc_result_summary(calc_result: Optional[CalcErgebnisDto]) -> dict[str, Any]:
    if calc_result is None:
        return {"present": False}
    return {
        "present": True,
        "type": calc_result.type,
        "string": calc_result.string,
        "json": calc_result.json_value,
    }


def _var_summary(var_dto: Optional[VarDto]) -> dict[str, Any]:
    if var_dto is None:
        return {"present": False}
    return {
        "present": True,
        "calcErgebnisDto": _calc_result_summary(var_dto.calcErgebnisDto),
        "ze": var_dto.ze,
        "hasCalcParams": var_dto.cp is not None,
    }


def _var_hash_summary(var_hash: Optional[VarHashDto]) -> dict[str, Any]:
    if var_hash is None:
        return {"present": False}
    vars_map = var_hash.vars or {}
    return {
        "present": True,
        "variableNames": list(vars_map.keys()),
        "count": len(vars_map),
        "variables": {name: _var_summary(var_dto) for name, var_dto in vars_map.items()},
    }


def _question_dataset_summary(question: Optional[PluginQuestionDto]) -> dict[str, Any]:
    if question is None:
        return {"present": False}
    return {
        "present": True,
        "id": question.id,
        "dsNr": question.dsNr,
        "vars": _var_hash_summary(question.vars),
        "cvars": _var_hash_summary(question.cvars),
        "varsMaxima": _var_hash_summary(question.varsMaxima),
        "mvars": _var_hash_summary(question.mvars),
        "datasetVariables": [
            asdict(variable)
            for variable in extract_question_dataset_variables(question)
        ],
    }


def _plugin_dto_dataset_summary(plugin_dto: Optional[PluginDto]) -> dict[str, Any]:
    if plugin_dto is None:
        return {"present": False}
    params = plugin_dto.params or {}
    return {
        "present": True,
        "tagName": plugin_dto.tagName,
        "paramKeys": list(params.keys()),
        "paramsVarsLength": len(params.get("vars") or "") if isinstance(params.get("vars"), str) else None,
        "jsonDataLength": len(plugin_dto.jsonData or ""),
    }


def log_dataset_transfer(
    label: str,
    question: Optional[PluginQuestionDto] = None,
    vars_question: Optional[VarHashDto] = None,
    plugin_dto: Optional[PluginDto] = None,
) -> None:
    logger.log(
        TRACE_LOG_LEVEL,
        "[pluginpython dataset] %s: question=%s varsQuestion=%s pluginDto=%s",
        label,
        _question_dataset_summary(question),
        _var_hash_summary(vars_question),
        _plugin_dto_dataset_summary(plugin_dto),
    )

def add_question_params(config: PluginConfigDto, question: PluginQuestionDto) -> None:
    config.params["datasetVariables"] = json.dumps([
        asdict(variable)
        for variable in extract_question_dataset_variables(question)
    ])


def create_programming_app():
    return create_app(
        settings=ServiceSettings.from_env(
            CONF_APPLICATION_NAME, CONF_VERSION, SERVICEPATH, CONF_PLUGIN_AUTHOR, CONF_PLUGIN_LICENSE,
        ),
        plugins=[PluginPython, PluginCpp, PluginSQL],
        logger=logger,
        routers=[code_execution_router, cpp_execution_router, sql_execution_router],
        on_startup=initialize_teacher_secrets,
        teacher_params=teacher_params,
        add_question_params=add_question_params,
        log_dataset_transfer=log_dataset_transfer,
    )

app = create_programming_app()

# Compatibility for callers using the original in-process API.
create_plugin = app.state.plugin_registry.create
CONFIG_STATES = app.state.plugin_configurations.states
create_or_update_configuration_state = app.state.plugin_configurations.create_or_update_configuration_state
