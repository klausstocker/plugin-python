import html
from typing import Optional
from core.dto import CalcErgebnisDto, ToleranzDto, VarHashDto, PluginAnswerDto, PluginScoreInfoDto, PluginDto
from core.base_plugin import BasePlugin
from plugins.programming.dataset_helper import dataset_file_from_variables, extract_dataset_variables
from pydantic import ValidationError
from shared.question_config import QuestionConfigDto
from shared.score import scoreCode
from shared.feedback import SYSTEM_ERROR, QUESTION_ERROR
from shared.jobe_wrapper import JobeWrapper

from plugins.programming.settings import CONF_VERSION, logger
from plugins.programming.settings import (
    CONF_CONFIG_JS, CONF_DETAILED_HELPFILE, CONF_HELPFILES,
    CONF_INIT_JS, CONF_JSLIBS, CONF_PLUGIN, SERVICEPATH,
)
from plugins.programming.scoring_config import (
    _extract_cputime, _extract_file_specs_from_config, _extract_linter_settings, _extract_validation_code,
)


class PluginPython(BasePlugin):
    TYPE = CONF_PLUGIN
    CONFIG_MODEL = QuestionConfigDto
    RESOURCE_NAME = "Python"
    PLUGIN_TYPE = "python.PluginPython"
    SERVICEPATH = SERVICEPATH
    DETAILED_HELPFILE = CONF_DETAILED_HELPFILE
    VERSION = CONF_VERSION
    HELPFILES = CONF_HELPFILES
    JSLIBS = CONF_JSLIBS
    INIT_JS = CONF_INIT_JS
    CONFIG_JS = CONF_CONFIG_JS

    @staticmethod
    def dev_example():
        from shared.question_examples import QuestionConfigDtoExamples

        return QuestionConfigDtoExamples()[0].model_dump()

    def score(self, antwort: str, toleranz: Optional[ToleranzDto], answerDto: Optional[PluginAnswerDto],
              grade: float, config: str = "", pluginDto: Optional[PluginDto] = None,
              varsQuestion: Optional[VarHashDto] = None) -> PluginScoreInfoDto:
        ze = answerDto.ze if answerDto else ""
        validation_code = _extract_validation_code(answerDto, config, pluginDto)
        linter_config, linter_weight = _extract_linter_settings(answerDto, config, pluginDto)
        cputime = _extract_cputime(config, pluginDto)

        # default result = wrong
        info = PluginScoreInfoDto(
            schuelerErgebnis=CalcErgebnisDto(string=""),
            zielEinheit=ze,
            punkteIst=0.0,
            punkteSoll=float(grade),
            status="FALSCH",
            htmlScoreInfo="",
            feedback=""
        )
        try:
            files_for_jobe = _extract_file_specs_from_config(config, pluginDto)
            files_for_jobe.update(
                dataset_file_from_variables(extract_dataset_variables(varsQuestion))
            )
            file_specs = JobeWrapper.createFiles(files_for_jobe)
            total_score, result = scoreCode(
                'jobe:80',
                antwort or "",
                validation_code or "",
                linter_config,
                linter_weight,
                files=file_specs,
                cputime=cputime,
            )
            result_text = result.student_output()
            if result.check_result.has_internal_error():
                logger.error("Private Python scoring diagnostic: %r", result)
            info.punkteIst = float(grade * total_score)
            info.status  = result.check_result.status()
            info.schuelerErgebnis = CalcErgebnisDto(string=result_text)
            info.feedback = result_text
            info.htmlScoreInfo = f"<pre>{html.escape(result_text)}</pre>"
        except Exception as ex:
            logger.exception("Scoring failed; returning zero score")
            info.status = "NotScored"
            info.feedback = QUESTION_ERROR if isinstance(ex, (ValidationError, ValueError, TypeError)) else SYSTEM_ERROR
            info.schuelerErgebnis = CalcErgebnisDto(string=info.feedback)
            info.htmlScoreInfo = f"<pre>{html.escape(info.feedback)}</pre>"
        return info
