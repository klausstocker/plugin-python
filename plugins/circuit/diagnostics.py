"""Request metadata for comparing LeTTo variable sets without logging their values."""

import logging
import re

from core.dto import PluginDto, PluginQuestionDto, VarHashDto
from plugins.circuit.variables import diagnostic_unit

logger = logging.getLogger("plugin-circuit.variables")
QUESTION_REQUESTS = {
    "/open setconfigurationdata request": "/open/setconfigurationdata",
    "/open loadplugindto request": "/open/loadplugindto",
    "/open reloadplugindto request": "/open/reloadplugindto",
}


def _summary(source: VarHashDto | None) -> str:
    if source is None or source.vars is None:
        return "missing"
    entries = []
    for name, var in source.vars.items():
        identifier = name if re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]{0,63}", name) else "<redacted>"
        entries.append(f"{identifier}:{diagnostic_unit(var)}")
    return "[" + ", ".join(entries) + "]"


def log_dataset_transfer(
    label: str,
    question: PluginQuestionDto | None = None,
    vars_question: VarHashDto | None = None,
    plugin_dto: PluginDto | None = None,
) -> None:
    if not logger.isEnabledFor(logging.DEBUG):
        return
    if label == "/open score request":
        # A score request has no question DTO. Only extract the ID from our own tag format.
        tag_name = plugin_dto.tagName if plugin_dto else None
        tag = re.fullmatch(r"([1-9][0-9]{0,18})_[A-Za-z_][A-Za-z_0-9]*_[0-9]+", tag_name or "")
        logger.debug("/open/score questionId=%s dsNr=- varsQuestion=%s",
                     tag[1] if tag else "-", _summary(vars_question))
    elif label in QUESTION_REQUESTS:
        endpoint = QUESTION_REQUESTS[label]
        if question is None:
            logger.debug("%s question=missing", endpoint)
            return
        logger.debug("%s questionId=%s dsNr=%s vars=%s cvars=%s varsMaxima=%s mvars=%s",
                     endpoint, question.id if "id" in question.model_fields_set else "-",
                     question.dsNr if "dsNr" in question.model_fields_set else "-",
                     _summary(question.vars), _summary(question.cvars),
                     _summary(question.varsMaxima), _summary(question.mvars))
