"""Request metadata for comparing LeTTo variable sets without logging their values."""

import logging
import re
from contextvars import ContextVar
from itertools import islice
from uuid import uuid4

from fastapi import Request

from core.dto import PluginDto, PluginQuestionDto, VarHashDto
from plugins.circuit.variables import diagnostic_unit

logger = logging.getLogger("plugin-circuit.variables")
_request_id = ContextVar("circuit_request_id", default=None)
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z_0-9]{0,63}")
_PRIVATE = re.compile(
    r"answer|antwort|config|solution|cookie|token|passwor[dt]|secret|auth|jsonData|formula|credential|api_?key",
    re.I,
)
QUESTION_REQUESTS = {
    "/open setconfigurationdata request": "/open/setconfigurationdata",
    "/open loadplugindto request": "/open/loadplugindto",
    "/open reloadplugindto request": "/open/reloadplugindto",
}


def _identifier(name: str) -> str:
    return name if _IDENTIFIER.fullmatch(name) and not _PRIVATE.search(name) else "<redacted>"


async def with_request_id(request: Request, call_next):
    """Keep the request ID local to this Circuit request, without reading its body."""
    if request.method != "POST" or not logger.isEnabledFor(logging.DEBUG):
        return await call_next(request)
    request_id = request.headers.get("x-request-id", "")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", request_id):
        request_id = uuid4().hex[:12]
    token = _request_id.set(request_id)
    try:
        return await call_next(request)
    finally:
        _request_id.reset(token)


def _summary(source: VarHashDto | None) -> str:
    if source is None or source.vars is None:
        return "missing"
    entries = []
    for name, var in islice(source.vars.items(), 64):
        entries.append(f"{_identifier(name)}:{diagnostic_unit(var)}")
    if len(source.vars) > len(entries):
        entries.append("...")
    return "[" + ", ".join(entries) + "]"


def log_dataset_transfer(
    label: str,
    question: PluginQuestionDto | None = None,
    vars_question: VarHashDto | None = None,
    plugin_dto: PluginDto | None = None,
) -> None:
    if not logger.isEnabledFor(logging.DEBUG):
        return
    context = f" requestId={_request_id.get() or '-'}"
    if label == "/open score request":
        # A score request has no question DTO. Only extract the ID from our own tag format.
        tag_name = plugin_dto.tagName if plugin_dto else None
        tag = re.fullmatch(r"([1-9][0-9]{0,18})_[A-Za-z_][A-Za-z_0-9]*_[0-9]+", tag_name or "")
        logger.debug("/open/score%s questionId=%s dsNr=- varsQuestion=%s",
                     context, tag[1] if tag else "-", _summary(vars_question))
    elif label in QUESTION_REQUESTS:
        endpoint = QUESTION_REQUESTS[label]
        if question is None:
            logger.debug("%s%s question=missing", endpoint, context)
            return
        logger.debug("%s%s questionId=%s dsNr=%s vars=%s cvars=%s varsMaxima=%s mvars=%s",
                     endpoint, context, question.id if "id" in question.model_fields_set else "-",
                     question.dsNr if "dsNr" in question.model_fields_set else "-",
                     _summary(question.vars), _summary(question.cvars),
                     _summary(question.varsMaxima), _summary(question.mvars))
