import os
import base64
import html
from core.dto import CalcErgebnisDto, PluginScoreInfoDto
from core.base_plugin import BasePlugin
from plugins.programming.sql_execution_endpoints import SQL_SERVICEPATH
from shared.check_sql import check_sql
from shared.question_config import SqlQuestionConfigDto
from plugins.programming.dataset_helper import dataset_file_from_payload, dataset_file_from_variables, extract_dataset_variables
from pydantic import ValidationError
from shared.feedback import SYSTEM_ERROR, QUESTION_ERROR
from shared.jobe_wrapper import JobeWrapper

from plugins.programming.settings import CONF_VERSION, logger
from shared.sql_examples import sql_example


class PluginSQL(BasePlugin):
    TYPE = "SQL"
    CONFIG_MODEL = SqlQuestionConfigDto
    RESOURCE_NAME = "SQL"
    dev_example = staticmethod(lambda: sql_example(0).model_dump())
    dev_config_scripts = ("plugins/SQL/SQLScript.js",)
    VERSION = CONF_VERSION
    PLUGIN_TYPE = "sql.PluginSQL"
    SERVICEPATH = SQL_SERVICEPATH
    DETAILED_HELPFILE = "help/SQL.html"
    HELPFILES = ["plugins/SQL/SQL.html"]
    JSLIBS = [
        "plugins/plugintools.js", "plugins/editor-theme.js",
        "plugins/config-theme.js", "plugins/SQL/SQLScript.js", "plugins/SQL/SQLConfigScript.js",
    ]
    INIT_JS = "initPluginSQL"
    CONFIG_JS = "configPluginSQL"

    def score(self, antwort, toleranz, answerDto, grade, config="", pluginDto=None, varsQuestion=None):
        info = PluginScoreInfoDto(
            schuelerErgebnis=CalcErgebnisDto(string=""), zielEinheit=answerDto.ze if answerDto else "",
            punkteIst=0.0, punkteSoll=float(grade), status="FALSCH", htmlScoreInfo="", feedback="")
        try:
            raw = config or self.config or "{}"
            if pluginDto and pluginDto.jsonData:
                raw = base64.b64decode(pluginDto.jsonData).decode("utf-8")
            settings = SqlQuestionConfigDto.model_validate_json(raw)
            if varsQuestion is None:
                files = dataset_file_from_payload(settings.model_dump())
            else:
                files = dataset_file_from_variables(extract_dataset_variables(varsQuestion))
            result = check_sql(os.getenv("JOBE_SERVER", "jobe:80"), antwort or "", settings.validation,
                               settings.preparation,
                               files=JobeWrapper.createFiles(files), cputime=settings.cpuTime)
            info.punkteIst = float(grade * result.score())
            info.status = result.status()
            info.feedback = result.student_output()
            if result.has_internal_error():
                logger.error("Private scoring diagnostic: %r", result)
        except Exception as error:
            logger.exception("SQL scoring failed")
            info.status = "NotScored"
            info.feedback = QUESTION_ERROR if isinstance(error, (ValidationError, ValueError, TypeError)) else SYSTEM_ERROR
        info.schuelerErgebnis = CalcErgebnisDto(string=info.feedback)
        info.htmlScoreInfo = f"<pre>{html.escape(info.feedback)}</pre>"
        return info
