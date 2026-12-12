"""Read the configuration included with each Programming score request."""

import ast
import base64
import binascii
import json
import re
from typing import Any, Optional

from plugins.programming.code_execution_endpoints import _file_specs_from_config
from core.dto import PluginAnswerDto, PluginDto
from plugins.programming.settings import logger


def _extract_file_specs_from_config(plugin_config: str = "", plugin_dto: Optional[PluginDto] = None) -> dict[str, bytes]:
    """Extract configured files and prepare them for Jobe under their display names."""

    def _parse_json_string(raw: str) -> Optional[dict]:
        if not raw:
            return None
        try:
            obj = json.loads(raw)
            return obj if isinstance(obj, dict) else None
        except (json.JSONDecodeError, TypeError) as ex:
            logger.debug("Could not parse JSON configuration: %s", ex)
            return None

    def _extract_from_dict(data: dict) -> dict[str, bytes]:
        return _file_specs_from_config(data.get("files") or {})

    if plugin_dto and plugin_dto.jsonData:
        try:
            payload = base64.b64decode(plugin_dto.jsonData).decode("utf-8")
            data = _parse_json_string(payload)
            if data:
                file_data = _extract_from_dict(data)
                if file_data:
                    return file_data
        except (ValueError, UnicodeDecodeError, binascii.Error) as ex:
            logger.warning("Could not decode files from pluginDto.jsonData: %s", ex)

    config_obj = _parse_json_string(plugin_config or "")
    if config_obj:
        return _extract_from_dict(config_obj)

    return {}

def _extract_linter_settings(answer_dto: Optional[PluginAnswerDto], plugin_config: str = "", plugin_dto: Optional[PluginDto] = None) -> tuple[str, float]:
    """Extract linter config and linter weight from the flat question config payload."""

    def _parse_json_string(raw: str) -> Optional[dict]:
        if not raw:
            return None
        try:
            obj = json.loads(raw)
            return obj if isinstance(obj, dict) else None
        except (json.JSONDecodeError, TypeError) as ex:
            logger.debug("Could not parse JSON configuration: %s", ex)
            return None

    def _to_float(value: Any) -> float:
        if isinstance(value, str):
            value = value.strip().replace(",", ".")
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    def _extract_from_dict(data: dict) -> tuple[str, float]:
        linter_config = data.get("linterConfig")
        linter_weight = _to_float(data.get("linterWeight", 0.0))
        return linter_config if isinstance(linter_config, str) else "", linter_weight

    if plugin_dto and plugin_dto.jsonData:
        try:
            payload = base64.b64decode(plugin_dto.jsonData).decode("utf-8")
            data = _parse_json_string(payload)
            if data:
                return _extract_from_dict(data)
        except (ValueError, UnicodeDecodeError, binascii.Error) as ex:
            logger.warning("Could not decode linter settings from pluginDto.jsonData: %s", ex)

    config_obj = _parse_json_string(plugin_config or "")
    if config_obj:
        return _extract_from_dict(config_obj)

    return "", 0.0


def _extract_cputime(plugin_config: str = "", plugin_dto: Optional[PluginDto] = None) -> int:
    """Read the configured Jobe run_spec cputime, defaulting to Jobe's 5 seconds."""
    def _parse_json_string(raw: str) -> Optional[dict]:
        try:
            obj = json.loads(raw) if raw else None
            return obj if isinstance(obj, dict) else None
        except (json.JSONDecodeError, TypeError):
            return None

    def _to_positive_int(value: Any, default: int = 5) -> int:
        try:
            parsed = int(str(value).strip())
        except (TypeError, ValueError):
            return default
        return parsed if parsed > 0 else default

    def _extract_from_dict(data: dict) -> int:
        return _to_positive_int(data.get("cpuTime"))

    if plugin_dto and plugin_dto.jsonData:
        try:
            payload = base64.b64decode(plugin_dto.jsonData).decode("utf-8")
            data = _parse_json_string(payload)
            if data:
                return _extract_from_dict(data)
        except (ValueError, UnicodeDecodeError, binascii.Error) as ex:
            logger.warning("Could not decode CPU time setting from pluginDto.jsonData: %s", ex)

    config_obj = _parse_json_string(plugin_config or "")
    if config_obj:
        return _extract_from_dict(config_obj)

    return 5


def _extract_validation_code(answer_dto: Optional[PluginAnswerDto], plugin_config: str = "", plugin_dto: Optional[PluginDto] = None) -> str:
    """Extract validation unittest code from the flat question config payload."""

    def _parse_json_string(raw: str) -> Optional[dict]:
        if not raw:
            return None
        try:
            obj = json.loads(raw)
            return obj if isinstance(obj, dict) else None
        except (json.JSONDecodeError, TypeError) as ex:
            logger.debug("Could not parse JSON configuration: %s", ex)
            return None

    def _extract_from_dict(data: dict) -> str:
        validation = data.get("validation")
        return validation if isinstance(validation, str) and validation.strip() else ""

    if plugin_dto and plugin_dto.jsonData:
        try:
            payload = base64.b64decode(plugin_dto.jsonData).decode("utf-8")
            data = _parse_json_string(payload)
            if data:
                found = _extract_from_dict(data)
                if found:
                    return found
        except (ValueError, UnicodeDecodeError, binascii.Error) as ex:
            logger.warning("Could not decode validation code from pluginDto.jsonData: %s", ex)

    config_obj = _parse_json_string(plugin_config or "")
    if config_obj:
        found = _extract_from_dict(config_obj)
        if found:
            return found

    if answer_dto:
        raw = repr(answer_dto)
        m = re.search(r"validation='(.*?)'", raw, re.DOTALL)
        if m:
            try:
                return ast.literal_eval(f"'{m.group(1)}'")
            except (SyntaxError, ValueError) as ex:
                logger.debug("Could not literal-eval validation fallback: %s", ex)
                return m.group(1).encode('utf-8').decode('unicode_escape')

    return ""
