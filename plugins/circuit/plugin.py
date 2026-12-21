"""Circuit implementation of the shared LeTTo plugin contract."""

import json
import re

from pydantic import ValidationError

from core.base_plugin import BasePlugin
from core.dto import PluginQuestionDto
from core.preview import editor_preview
from plugins.circuit.evaluation import MAX_DOCUMENT_LENGTH, evaluate, load_circuit
from plugins.circuit.models import Circuit, PublicConfig, Weights
from plugins.circuit.variables import ValueReferenceError, resolve_values


def public_config(raw: dict, answer: Circuit | None = None) -> PublicConfig:
    candidate = raw.get("public", raw)
    if isinstance(candidate, dict):
        try:
            # Validate an allowlist of public fields, recursively, before serialization.
            settings = PublicConfig.model_validate({
                key: candidate[key] for key in PublicConfig.model_fields if key in candidate
            })
            if "public" in raw:
                rules = raw.get("rules")
                weights = Weights.model_validate(rules.get("weights", {}) if isinstance(rules, dict) else {})
                settings.edit_labels = bool(weights.labels)
                settings.edit_values = bool(weights.values)
            fixed_labels = {p.id: p.label for p in settings.starter.topology.components
                            if p.kind == "terminal" and p.fixed}
            if answer is not None:
                settings.starter = answer
            for part in settings.starter.topology.components:
                if part.kind == "ground":
                    part.label = "GND"
                elif part.kind == "terminal" and not settings.edit_labels:
                    # A fixed port's name is part of the task. Free labels stay private.
                    part.label = fixed_labels.get(part.id) if part.fixed else None
                elif not settings.edit_labels and (answer is None or not re.fullmatch(
                        r"(?:[RCLDTUI]|OP|Th|IO)[1-9][0-9]*", part.label or "")):
                    # Only a saved student answer can carry a generic number across result rendering.
                    part.label = None
                if not settings.edit_values:
                    part.value = None
            return settings
        except ValidationError:
            pass
    return PublicConfig()


def dev_example() -> dict:
    return PublicConfig.model_validate({
        "edit_labels": True,
        "starter": {
            "topology": {"components": [
                {"id": "source", "kind": "voltage", "value": 5},
                {"id": "load", "kind": "resistor", "value": 1000},
            ]},
            "layout": {"components": {"source": {"x": 80, "y": 120, "rotation": 90},
                                      "load": {"x": 220, "y": 50}}},
        },
    }).model_dump()


class PluginCircuit(BasePlugin):
    TYPE = RESOURCE_NAME = "Circuit"
    SERVICEPATH = "/plugincircuit"
    VERSION = "1.0"
    PLUGIN_TYPE = "circuit.PluginCircuit"
    CONFIG_MODEL = PublicConfig
    INIT_JS = "initPluginCircuit"
    CONFIG_JS = "configPluginCircuit"
    DETAILED_HELPFILE = "help/Circuit.html"
    HELPFILES = [DETAILED_HELPFILE]
    IMAGE_TEMPLATE_LABEL = "Schaltungseditor"
    JSLIBS = [
        "plugins/plugintools.js", "plugins/editor-theme.js", "plugins/config-theme.js",
        "plugins/Circuit/CircuitScript.js", "plugins/Circuit/CircuitConfigScript.js",
    ]
    dev_example = staticmethod(dev_example)
    dev_config_scripts = ("plugins/Circuit/CircuitScript.js",)
    dev_uses_jquery = False
    dev_student_hint = "Place components and connect their terminals. The palette is set by the task."

    def __init__(self, name: str, params: str):
        # Circuit configuration is JSON. Skip the legacy semicolon parameter parser.
        super().__init__(name, "")
        self.config = params or ""

    def client_config(self, config: str | None, question: PluginQuestionDto | None = None) -> str:
        if config and len(config) <= MAX_DOCUMENT_LENGTH:
            try:
                raw = json.loads(config)
                if isinstance(raw, dict):
                    resolve_values(raw, question.vars if question else None, question.mvars if question else None)
                    return public_config(raw).model_dump_json()
            except ValueReferenceError as error:
                return PublicConfig(value_error=str(error)).model_dump_json()
            except (ValueError, RecursionError):
                pass
        return PublicConfig().model_dump_json()

    def preview_config(self, settings: dict) -> dict:
        return public_config(settings).model_dump()

    def get_html(self, params, q, plugin_dto=None) -> str:
        return editor_preview(self.RESOURCE_NAME, self.SERVICEPATH, self.client_config(self.config, q), plugin_dto,
                              init_js=self.INIT_JS, public_config=self.preview_config)

    def render_result(self, req) -> str:
        question = PluginQuestionDto(vars=req.varsQuestion, mvars=req.varsQuestion)
        try:
            circuit = load_circuit(req.antwort or (req.answerDto.answerText if req.answerDto else "") or "")
        except (ValueError, RecursionError):
            return self.get_html("", question, req.pluginDto)
        display = public_config(json.loads(self.client_config(self.config, question)), circuit).model_dump()
        return editor_preview(self.RESOURCE_NAME, self.SERVICEPATH, json.dumps(display),
                              init_js=self.INIT_JS, public_config=lambda value: value)

    def get_angabe(self) -> str:
        return ""

    def score(self, antwort, toleranz, answerDto, grade, config="", pluginDto=None, varsQuestion=None):
        answer = antwort or (answerDto.answerText if answerDto else "") or ""
        return evaluate(answer, config, grade, varsQuestion)
