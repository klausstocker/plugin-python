import os
import base64
import html
from core.dto import CalcErgebnisDto, PluginScoreInfoDto
from core.base_plugin import BasePlugin
from plugins.programming.cpp_execution_endpoints import CPP_SERVICEPATH
from shared.check_catch2 import check_catch2
from shared.cpp_dataset import cpp_dataset_files
from shared.question_config import CppQuestionConfigDto
from plugins.programming.dataset_helper import extract_dataset_variables
from pydantic import ValidationError
from shared.feedback import SYSTEM_ERROR, QUESTION_ERROR
from shared.jobe_wrapper import JobeWrapper

from plugins.programming.settings import CONF_VERSION, logger
from shared.cpp_examples import cpp_examples
from plugins.programming.scoring_config import _extract_cputime, _extract_file_specs_from_config, _extract_validation_code


class PluginCpp(BasePlugin):
    TYPE = "Cpp"
    CONFIG_MODEL = CppQuestionConfigDto
    RESOURCE_NAME = "Cpp"
    dev_example = staticmethod(lambda: cpp_examples("c")[0])
    VERSION = CONF_VERSION
    PLUGIN_TYPE = "cpp.PluginCpp"
    SERVICEPATH = CPP_SERVICEPATH
    DETAILED_HELPFILE = "help/Cpp.html"
    HELPFILES = ["plugins/Cpp/Cpp.html"]
    JSLIBS = [
        "plugins/plugintools.js", "plugins/editor-theme.js",
        "plugins/config-theme.js", "plugins/Cpp/CppScript.js", "plugins/Cpp/CppConfigScript.js",
    ]
    INIT_JS = "initPluginCpp"
    CONFIG_JS = "configPluginCpp"

    def preview_config(self, settings: dict) -> dict:
        return {**super().preview_config(settings),
                "language": "c" if settings.get("language") == "c" else "cpp"}

    def get_help(self) -> str:
        return super().get_help().replace("{{CPP_SERVICEPATH}}", html.escape(self.SERVICEPATH, quote=True))

    def score(self, antwort, toleranz, answerDto, grade, config="", pluginDto=None, varsQuestion=None):
        info = PluginScoreInfoDto(
            schuelerErgebnis=CalcErgebnisDto(string=""), zielEinheit=answerDto.ze if answerDto else "",
            punkteIst=0.0, punkteSoll=float(grade), status="FALSCH", htmlScoreInfo="", feedback="")
        try:
            raw = config or "{}"
            if pluginDto and pluginDto.jsonData:
                raw = base64.b64decode(pluginDto.jsonData).decode("utf-8")
            settings = CppQuestionConfigDto.model_validate_json(raw)
            files_for_jobe = _extract_file_specs_from_config(config, pluginDto)
            files_for_jobe.update(cpp_dataset_files(extract_dataset_variables(varsQuestion), settings.language))
            result = check_catch2(
                os.getenv("JOBE_SERVER", "jobe:80"), antwort or "",
                _extract_validation_code(answerDto, config, pluginDto), language=settings.language,
                files=JobeWrapper.createFiles(files_for_jobe),
                cputime=_extract_cputime(config, pluginDto), compiler_flags=settings.compilerFlags)
            info.punkteIst = float(grade * result.score())
            info.status = result.status()
            info.feedback = result.student_output()
            if result.has_internal_error():
                logger.error("Private scoring diagnostic: %r", result)
        except Exception as error:
            logger.exception("C/C++ scoring failed")
            info.status = "NotScored"
            info.feedback = QUESTION_ERROR if isinstance(error, (ValidationError, ValueError, TypeError)) else SYSTEM_ERROR
        info.schuelerErgebnis = CalcErgebnisDto(string=info.feedback)
        info.htmlScoreInfo = f"<pre>{html.escape(info.feedback)}</pre>"
        return info
