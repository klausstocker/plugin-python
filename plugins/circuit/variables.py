"""Resolve teacher-only LeTTo references before validating numeric circuits."""

import json
import math
import re

from core.dto import PluginConfigDto, PluginQuestionDto, VarDto, VarHashDto
from plugins.circuit.models import VALUE_UNITS

REFERENCE = re.compile(r"\{(=?)([A-Za-z_][A-Za-z0-9_]*)\}")
NUMBER = re.compile(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(.*)")
PREFIXES = {"": 1, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6,
            "m": 1e-3, "k": 1e3, "M": 1e6, "G": 1e9, "T": 1e12, "P": 1e15}


class ValueReferenceError(ValueError):
    """Only the error category may leave the teacher context."""


def parse_unit(text: str) -> tuple[str, float]:
    unit = text.strip().strip("'").strip()
    if unit in ("", "1", "none"):
        raise ValueReferenceError("missing_unit")
    match = re.fullmatch(r"(.?)(Ohm|ohm|Ω|Ω|V|A|F|H)1?", unit)
    if not match or match[1] not in PREFIXES:
        raise ValueReferenceError("wrong_unit")
    symbol = "Ω" if match[2] in ("Ohm", "ohm", "Ω") else match[2]
    return symbol, PREFIXES[match[1]]


def _quantity_fields(var: VarDto) -> tuple[object, str, bool, re.Match[str] | None]:
    calc = var.calcErgebnisDto
    if not calc or calc.type == "ERROR":
        raise ValueReferenceError("invalid_value")
    try:
        data = json.loads(calc.json_value or "{}")
    except (ValueError, RecursionError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    text = NUMBER.fullmatch((calc.string or "").strip())
    # ze is a formatting target. It cannot supply a missing physical unit.
    original = data.get("originalEinheitString")
    base = data.get("grundEinheitString")
    raw_unit = original or base or (text[2] if text else "")
    if not isinstance(raw_unit, str):
        raise ValueReferenceError("invalid_value")
    return data.get("d"), raw_unit, bool(base), text


def quantity(var: VarDto) -> tuple[float, str]:
    number, raw_unit, base, text = _quantity_fields(var)
    unit, factor = parse_unit(raw_unit)
    if number is None and text:
        number = float(text[1])
        if text[2]:
            display_unit, factor = parse_unit(text[2])
            if display_unit != unit:
                raise ValueReferenceError("wrong_unit")
    elif base:
        # With a base unit the numeric d is already normalized.
        factor = 1
    if type(number) not in (float, int) or not 0 <= number <= 1e27:
        raise ValueReferenceError("invalid_value")
    if factor != 1 and text and text[2]:
        # A formatted display value can accompany a normalized d even without a base unit.
        display_unit, scale = parse_unit(text[2])
        if display_unit != unit:
            raise ValueReferenceError("wrong_unit")
        if math.isclose(number, float(text[1]) * scale):
            factor = 1
    result = number * factor
    if not math.isfinite(result) or result > 1e15 or (number and result == 0):
        raise ValueReferenceError("invalid_value")
    return result, unit


def _preview_value(var: VarDto) -> tuple[float | str | None, str]:
    """Keep non-component variables visible, including unitless factors and text."""
    try:
        number, unit, _, text = _quantity_fields(var)
    except ValueReferenceError:
        return None, ""
    if number is None and text:
        number = text[1]
    if number is None:
        number = var.calcErgebnisDto.string
    if not isinstance(number, (str, int, float)) or (isinstance(number, float) and not math.isfinite(number)):
        number = None
    return number, unit.strip().strip("'").strip()


def diagnostic_unit(var: VarDto) -> str:
    """Only log recognized unit symbols, never arbitrary LeTTo result text."""
    try:
        _, raw_unit, _, _ = _quantity_fields(var)
        parse_unit(raw_unit)
    except ValueReferenceError as error:
        return {"missing_unit": "unitless", "wrong_unit": "other"}.get(str(error), "unavailable")
    return raw_unit.strip().strip("'").strip()


def add_question_params(config: PluginConfigDto, question: PluginQuestionDto) -> None:
    """Show the current dataset and evaluated Maxima results in the teacher dialog."""
    units = {}
    dataset_rows = []
    maxima_rows = []
    # mvars also contains the dataset and constants. Keep their aliases valid
    # for component references without listing them again as Maxima results.
    inputs = {name for source in (question.vars, question.cvars) if source for name in source.vars or {}}
    for prefix, source, rows in (("", question.vars, dataset_rows), ("=", question.mvars, maxima_rows)):
        if not source or not source.vars:
            continue
        for name, var in source.vars.items():
            ref = "{" + prefix + name + "}"
            try:
                value, unit = quantity(var)
                units[ref] = unit
            except ValueReferenceError as error:
                units[ref] = str(error)
                value, unit = _preview_value(var)
            if not prefix or name not in inputs:
                rows.append({"name": name, "value": value, "unit": unit})
    config.params["circuitUnits"] = json.dumps(units)
    config.params["datasetVariables"] = json.dumps(dataset_rows, allow_nan=False)
    config.params["maximaVariables"] = json.dumps(maxima_rows, allow_nan=False)
    config.params["dsNr"] = str(question.dsNr)


def resolve_values(raw: dict, dataset: VarHashDto | None, maxima: VarHashDto | None) -> None:
    """Mutate only a freshly decoded configuration, never a saved student answer."""
    public = raw.get("public", raw)
    starter = public.get("starter") if isinstance(public, dict) else None
    for diagram in (starter, raw.get("solution")):
        topology = diagram.get("topology") if isinstance(diagram, dict) else None
        parts = topology.get("components") if isinstance(topology, dict) else None
        if not isinstance(parts, list):
            continue
        for part in parts:
            ref = part.get("value") if isinstance(part, dict) else None
            if not isinstance(ref, str):
                continue
            match = REFERENCE.fullmatch(ref)
            if not match:
                raise ValueReferenceError("invalid_value")
            source = maxima if match[1] else dataset
            var = (source.vars or {}).get(match[2]) if source else None
            if var is None:
                raise ValueReferenceError("missing_variable")
            value, unit = quantity(var)
            kind = part.get("kind")
            if not isinstance(kind, str) or VALUE_UNITS.get(kind) != unit:
                raise ValueReferenceError("wrong_unit")
            part["value"] = value
