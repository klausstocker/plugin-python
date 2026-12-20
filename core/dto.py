"""LeTTo DTOs with Java-compatible field names."""

from enum import IntEnum
from typing import Any, Dict, List, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class JavascriptLibrary(BaseModel):
    model_config = ConfigDict(extra="ignore")
    library: Optional[str] = None
    name: Optional[str] = None
    globalName: Optional[str] = None
    local: Optional[str] = "LOCAL"
    js_code: Optional[str] = ""

class PluginGeneralInfo(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = ""
    version: Optional[str] = "1.0"
    wikiHelp: Optional[str] = "Plugins"
    helpUrl: Optional[str] = ""
    help: Optional[str] = ""
    defaultPluginConfig: bool = False
    math: bool = False
    pluginType: Optional[str] = "python.PluginPython"
    initPluginJS: Optional[str] = "initPluginPython"
    javaScript: bool = True
    javascriptLibraries: Optional[List[JavascriptLibrary]] = Field(default_factory=list)
    javascriptLibrariesLocal: Optional[List[JavascriptLibrary]] = Field(default_factory=list)
    inputElement: Optional[str] = "JAVASCRIPT"
    cacheable: bool = True
    useVars: bool = True
    useCVars: bool = True
    useVarsMaxima: bool = True
    useMVars: bool = True
    pluginServiceURL: Optional[str] = ""


class PluginGeneralInfoList(BaseModel):
    model_config = ConfigDict(extra="ignore")
    pluginInfos: Optional[List[PluginGeneralInfo]] = Field(default_factory=list)


class ImageInfoDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    version: Optional[str] = ""
    pluginTyp: Optional[str] = Field(default="", validation_alias=AliasChoices("pluginTyp", "pluginType"))
    filename: Optional[str] = ""
    url: Optional[str] = ""
    width: int = 0
    height: int = 0
    unit: Optional[str] = "none"     # Einheit none,px,pt,cm,percent,em
    imageWidth: int = 100
    style: Optional[str] = ""
    alternate: Optional[str] = "plugin image"
    title: Optional[str] = ""
    lifetime: int = 0


class ImageUrlDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    imageUrl: Optional[str] = None
    imageInfoDto: Optional[ImageInfoDto] = Field(default=None, validation_alias=AliasChoices("imageInfoDto", "imageInfo"))
    error: Optional[str] = None


class ImageBase64Dto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    base64Image: Optional[str] = None
    imageInfoDto: Optional[ImageInfoDto] = None
    error: Optional[str] = None


class CalcErgebnisDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    string: Optional[str] = None
    json_value: Optional[str] = Field(default=None, alias="json")
    type: Optional[str] = "STRING"


class ToleranzDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    toleranz: float = 1e-10
    mode: Optional[str] = "RELATIV"


class CalcParamsDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    optmode: Optional[str] = None
    toleranz: Optional[ToleranzDto] = None
    rekursiv: bool = True
    symbolicMode: bool = False
    showpotenz: Optional[str] = "AUTO"           # AUTO, POW, SQRT
    calcmode: Optional[str] = "MAXIMA"           # MAXIMA, LOESUNG, ERGEBNIS, VIEW
    ausmultiplizieren: bool = True
    herausheben: bool = True
    forceOpt: bool = True


class VarDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    calcErgebnisDto: Optional[CalcErgebnisDto] = None
    ze: Optional[str] = None
    cp: Optional[CalcParamsDto] = None

    def to_java_string(self) -> str:
        parts: List[str] = []

        if self.calcErgebnisDto is not None:
            parts.append(f"calcErgebnisDto={self.calcErgebnisDto}")
        if self.ze is not None:
            parts.append(f"ze={self.ze}")
        if self.cp is not None:
            parts.append(f"cp={self.cp}")

        return ",".join(parts)


class VarHashDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    vars: Optional[Dict[str, VarDto]] = Field(default_factory=dict)

    def to_java_string(self) -> str:
        if not self.vars:
            return ""

        parts: List[str] = []
        for name, var_dto in self.vars.items():
            parts.append(f"{name}={var_dto.to_java_string() if var_dto else 'null'}")

        return ",".join(parts)


class PluginSubQuestionDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: Optional[str] = None           # Name der SubQuestion
    points: float = 0.0                  # die erreichbare Punkteanzahl einer Teilfrage


class PluginQuestionDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: int = 0
    name: Optional[str] = None
    maximaDefs: Optional[str] = None
    moodlemac: Optional[str] = None
    points: float = 0.0
    subQuestions: Optional[List[PluginSubQuestionDto]] = Field(default_factory=list)
    maxima: Optional[str] = None
    images: Optional[List[str]] = Field(default_factory=list)
    imagesContent: Optional[List[str]] = Field(default_factory=list)
    dsNr: int = 0
    vars: Optional[VarHashDto] = None
    cvars: Optional[VarHashDto] = None
    varsMaxima: Optional[VarHashDto] = None
    mvars: Optional[VarHashDto] = None


class PluginMaximaCalcModeDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    maxima: bool = False
    preCalc: bool = False


class PluginRequestDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    params: Optional[str] = ""
    q: Optional[PluginQuestionDto] = None
    pluginDto: Optional["PluginDto"] = None
    pluginMaximaCalcMode: Optional[PluginMaximaCalcModeDto] = None


class PluginParserRequestDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = ""
    name: Optional[str] = ""
    config: Optional[str] = ""
    vars: Optional[VarHashDto] = None
    cp: Optional[CalcParamsDto] = None
    p: Optional[List[CalcErgebnisDto]] = Field(default_factory=list)


class PluginEinheitRequestDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = ""
    name: Optional[str] = ""
    config: Optional[str] = ""
    p: Optional[List[str]] = Field(default_factory=list)

class PluginAnswerDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    ergebnis: Optional[CalcErgebnisDto] = None
    answerText: Optional[str] = ""
    ze: Optional[str] = ""

class PluginScoreInfoDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    schuelerErgebnis: Optional[CalcErgebnisDto] = None
    zielEinheit: Optional[str] = ""
    punkteIst: float = 0.0
    punkteSoll: float = 0.0
    status: Optional[str] = "FALSCH"    # NotScored,OK,FALSCH,TEILWEISE_OK,EINHEITENFEHLER,OK_Lehrer,FALSCH_Lehrer,TEILWEISE_OK_Lehrer,EINHEITENFEHLER_Lehrer,ANGABEFEHLER_EH,PARSERFEHLER_SYSTEM,NichtEntschieden,MEHRFACHANTWORT_OK,MEHRFACHANTWORT_OK_LEHRER,MEHRFACHANTWORT_TW_RICHTIG,MEHRFACHANTWORT_TW_RICHTIG_LEHRER
    htmlScoreInfo: Optional[str] = ""
    feedback: Optional[str] = ""

class PluginDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    imageUrl: Optional[str] = ""      # Url eines eingebetteten Bildes - meist base64 codiert
    pig: bool = True                 # True wenn das Plugin über ein PIG-Tag direkt in der Frage eingebunden ist
    result: bool = True               # True wenn Plugin in einer Subquestion definiert ist
    tagName: Optional[str] = "plugintag"       # Eindeutiger Bezeichner des PluginTags
    width: int = 500           # Breite des Plugin-Bereiches in Pixel
    height: int = 500          # Höhe des Plugin-Bereiches in Pixel
    params: Optional[Dict[str, str]] = Field(default_factory=dict)   # Parameter welche vom Plugin an Javascript weitergegeben werden sollen, wird von LeTTo nicht verwendet
    jsonData: Optional[str] = None    # JSON-String welcher vom Plugin an Javascript weitergegeben werden soll, wird von LeTTo nicht verwendet

class LoadPluginRequestDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    params: Optional[str] = ""
    q: Optional[PluginQuestionDto] = None
    nr: int = 0
    configurationID: Optional[str] = None


class PluginRenderLatexRequestDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    pluginDto: Optional[PluginDto] = None
    answer: Optional[str] = ""
    mode: Optional[str] = "default"


class PluginRenderResultRequestDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    tex: bool = False
    pluginDto: Optional[PluginDto] = None
    antwort: Optional[str] = ""
    toleranz: Optional[ToleranzDto] = None
    varsQuestion: Optional[VarHashDto] = None
    answerDto: Optional[PluginAnswerDto] = None
    grade: float = 1.0


class PluginRenderDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    source: Optional[str] = ""
    images: Optional[Dict[str, str]] = Field(default_factory=dict)


class PluginScoreRequestDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    pluginDto: Optional[PluginDto] = None
    antwort: Optional[str] = ""
    toleranz: Optional[ToleranzDto] = None
    varsQuestion: Optional[VarHashDto] = None
    answerDto: Optional[PluginAnswerDto] = None
    grade: float = 1.0


class PluginAngabeRequestDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    text: Optional[str] = ""
    q: Optional[PluginQuestionDto] = None


class PluginUpdateJavascriptRequestDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = ""            # Typ des Plugins
    name: Optional[str] = ""           # Name des Plugins in der Frage
    config: Optional[str] = ""         # Konfigurationsstring des Plugins
    pluginDef: Optional[str] = ""      # akt. Plugin-Definition
    jsResult: Optional[str] = ""       # Rückgabe von Javascript

class PluginDatasetDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: Optional[str] = ""
    bereich: Optional[str] = ""
    einheit: Optional[str] = ""
    useTemplate: bool = False

class PluginDatasetListDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    datasets: Optional[List[PluginDatasetDto]] = Field(default_factory=list)



class ConfigurationMode(IntEnum):
    STRING = 0
    JSF = 1
    JAVASCRIPT = 2
    URL = 3

class PluginConfigurationInfoRequestDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = None
    name: Optional[str] = ""
    config: Optional[str] = ""
    configurationID: Optional[str] = None
    timeout: int = 300


class PluginConfigurationInfoDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    configurationID: Optional[str] = ""         # Konfigurations ID
    configurationMode: ConfigurationMode = ConfigurationMode.STRING  # Konfigurations-Mode 0..String, 1..JSF, 2..Javascript, 3..Url
    useQuestion: bool = True          # Gibt an ob im Plugin für die Konfiguration die Frage benötigt wird
    useVars: bool = True              # Gibt an ob im Plugin für die Konfiguration der Vars Varhash benötigt wird
    useCVars: bool = True             # Gibt an ob im Plugin für die Konfiguration der cVars Varhash benötigt wird
    useMaximaVars: bool = True        # Gibt an ob im Plugin für die Konfiguration der MaximaVars Varhash benötigt wird
    useMVars: bool = True             # Gibt an ob im Plugin für die Konfiguration der MVars Varhash benötigt wird
    addDataSet: bool = False          # Gibt an, ob im Plugin-Konfig-Dialog Datensätze hinzugefügt werden können  => Button AddDataset in Fußzeile des umgebenden Dialogs, (nicht vom Plugin)
    calcMaxima: bool = False          # Gibt an ob im Plugin bei der Konfiguration die Maxima-Berechnung durchlaufen werden kann. => Button Maxima in Fußzeile des umgebenden Dialogs, (nicht vom Plugin)
    externUrl: bool = False           # Gibt an, ob das Plugin über den Browser direkt erreichbar ist
    javaScriptMethode: Optional[str] = None     # Java-Script-Methode, die beim Konfigurieren des Plugins aufgerufen wird.
    configurationUrl: Optional[str] = ""        # Konfigurations-URL für den Konfigurationsdialog im Mode CONFIGMODE_URL


class PluginConfigurationRequestDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = ""
    configurationID: Optional[str] = ""

class PluginConfigDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = ""                                        # Typ des Plugins
    name: Optional[str] = ""                                       # Name des Plugins im Dialog
    config: Optional[str] = ""                                     # Konfigurationsstring
    tagName: Optional[str] = "plugintag"                           # Eindeutiger Bezeichner des PluginTags
    width: int = 500                                        # Breite des Plugin-Bereiches in Pixel
    height: int = 500                                      # Höhe des Plugin-Bereiches in Pixel
    configurationID: Optional[str] = ""                            # Configuration-ID
    errorMsg: Optional[str] = None                                 # Fehlermeldung wenn das DTO nicht korrekt erzeugt wurde
    pluginDto: Optional[PluginDto] = None                          # PluginDto für die Initialisierung des Plugins
    pluginDtoUri: Optional[str] = ""                               # Uri am Question-Service für das PluginDto
    pluginDtoToken: Optional[str] = ""                             # Token welcher an der pluginDtoUri benötigt wird
    params: Optional[Dict[str, Any]] = Field(default_factory=dict) # Parameter welche vom Plugin an Javascript weitergegeben werden sollen
    jsonData: Optional[str] = None                                 # JSON-String welcher vom Plugin an Javascript weitergegeben werden soll

class PluginSetConfigurationDataRequestDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    typ: Optional[str] = ""
    configurationID: Optional[str] = None
    configuration: Optional[str] = ""
    questionDto: Optional[PluginQuestionDto] = None


class AdminInfoDto(BaseModel):
    model_config = ConfigDict(extra="ignore")
    applicationname: Optional[str] = "PythonCppPlugin"
    pid: int = 0
    applicationhome: Optional[str] = ""
    startupDate: int = 0
    uptime: int = 0
    version: Optional[str] = "python"
    servername: Optional[str] = ""
    system: Optional[str] = ""
    encoding: Optional[str] = ""
    javaVersion: Optional[str] = ""
    ip: Optional[str] = ""
    dockerName: Optional[str] = ""
    uriIntern: Optional[str] = ""
    uriInternEnabled: bool = True
    uriExtern: Optional[str] = ""
    uriExternEnabled: bool = True


class ServiceInfoDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")
    serviceName: Optional[str] = "PythonCppPlugin"
    version: Optional[str] = "1.0"
    author: Optional[str] = "LeTTo"
    license: Optional[str] = ""
    endpoints: Optional[str] = ""
    jarfilename: Optional[str] = ""
    starttime: Optional[str] = ""
    adminInfoDto: Optional[AdminInfoDto] = None
    jarLibs: Optional[List[str]] = Field(default_factory=list)
