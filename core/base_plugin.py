"""Shared plugin metadata, configuration parameters and rendering."""

import base64
import hashlib
import os
import re
from abc import ABC, abstractmethod
from collections.abc import Callable

from pydantic import BaseModel
from typing import ClassVar, Optional

from core.dto import (
    ConfigurationMode, ImageBase64Dto, ImageInfoDto, ImageUrlDto, JavascriptLibrary,
    PluginAnswerDto, PluginConfigurationInfoDto, PluginDto, PluginGeneralInfo, PluginQuestionDto,
    PluginRenderResultRequestDto, PluginScoreInfoDto, ToleranzDto, VarHashDto,
)
from core.preview import editor_preview
from core.static_resources import read_resource_text


class BasePlugin(ABC):
    TYPE: str
    CONFIG_MODEL: type[BaseModel]
    dev_example: ClassVar[Callable[[], dict] | None] = None
    dev_config_scripts: ClassVar[tuple[str, ...]] = ()
    dev_uses_jquery = True
    dev_student_hint: ClassVar[str | None] = None
    IMAGE_TEMPLATE_LABEL = "Code-Editor"
    RESOURCE_NAME: str
    SERVICEPATH: str
    VERSION: str
    HELPFILES: list[str]
    JSLIBS: list[str]
    INIT_JS: str
    CONFIG_JS: str
    PLUGIN_TYPE: str
    USE_MVARS = True
    CALC_MAXIMA = False

    def client_config(self, config: str | None, question: PluginQuestionDto | None = None) -> str | None:
        """Return the configuration sent in load and reload responses."""
        return config

    def preview_config(self, settings: dict) -> dict:
        return {"indication": str(settings.get("indication") or "")}

    def __init__(self, name: str, params: str):
        self.name = name or ""
        self.config = params or ""
        # defaults
        self.imageWidthProzent = 100
        self.bgcolor = "white"
        self.configMessage = ""
        # configuration modes from Java PluginConfigurationInfoDto
        self.configurationMode = ConfigurationMode.JAVASCRIPT

        # parse semicolon params like in Java
        for p in (self.config.split(";") if self.config else []):
            p = p.strip()
            if not p:
                continue
            m = re.match(r"^[wW](\d+)\s*$", p)
            if m:
                self.imageWidthProzent = max(1, min(100, int(m.group(1))))
                continue
            key = p.replace(" ", "")
            if key == "mode=iframe":
                self.configurationMode = ConfigurationMode.URL
            elif key == "mode=string":
                self.configurationMode = ConfigurationMode.STRING
            elif key == "mode=jsf":
                self.configurationMode = ConfigurationMode.JSF
            elif key == "mode=js":
                self.configurationMode = ConfigurationMode.JAVASCRIPT
            else:
                self._parse_param(p)

    def _config_message(self, msg: str) -> None:
        self.configMessage = (self.configMessage + ", " if self.configMessage else "") + msg

    def _parse_param(self, p: str) -> None:
        # bgcolor=...
        m = re.match(r"^\s*bgcolor\s*=\s*([a-zA-Z]+)\s*$", p)
        if m:
            color = m.group(1).lower()
            allowed = {"white", "black", "red", "green", "blue", "yellow"}
            if color in allowed:
                self.bgcolor = color
            else:
                self._config_message(f"bgcolor {color} not allowed")

    def get_help(self) -> str:
        parts: list[str] = []
        for hf in self.HELPFILES or []:
            msg = read_resource_text(hf)
            if msg:
                parts.append(msg)
        help_text = "".join(parts).strip()
        if not help_text:
            help_text = "<h1>Plugin-Template</h1>Help ist noch nicht konfiguriert!"
        return help_text

    def plugin_general_info(self, typ: str) -> PluginGeneralInfo:
        # local JS libs are embedded as content in javascriptLibrariesLocal
        libs_local = []
        for lib in self.JSLIBS:
            libs_local.append(JavascriptLibrary(name=lib, local="JAVASCRIPT", js_code=read_resource_text(lib)))
        # help_text = read_resource_text(self.HELPFILES[0])
        help_text = self.get_help()
        return PluginGeneralInfo(
            typ=typ,
            version=self.VERSION,
            wikiHelp="Plugins",
            help=help_text,
            useMVars=self.USE_MVARS,
            pluginType=self.PLUGIN_TYPE,
            initPluginJS=self.INIT_JS,
            javaScript=True,
            javascriptLibrariesLocal=libs_local
        )

    def plugin_configuration_info(self, configuration_id: str) -> PluginConfigurationInfoDto:
        return PluginConfigurationInfoDto(
            configurationID=configuration_id,
            configurationMode=self.configurationMode,
            useMVars=self.USE_MVARS,
            calcMaxima=self.CALC_MAXIMA,
            javaScriptMethode=self.CONFIG_JS,
        )

    def _preview_image(self, service_base: str | None) -> tuple[bytes, ImageInfoDto]:
        plugin = self.RESOURCE_NAME
        path = os.path.join(os.getenv("RESOURCE_DIR", "/app/resources"),
                            "plugins", plugin, "editor-preview.png")
        with open(path, "rb") as image:
            png = image.read()
        revision = hashlib.sha256(png).hexdigest()[:16]
        url = f"{(service_base or self.SERVICEPATH).rstrip('/')}/static/editor-preview.png?v={revision}"
        return png, ImageInfoDto(
            version=self.VERSION, pluginTyp=self.TYPE, filename="editor-preview.png", url=url,
            width=1000, height=420, unit="px", alternate=f"{plugin} editor example",
            title=f"{plugin} editor example",
        )

    def get_image_url(self, service_base: str | None = None) -> ImageUrlDto:
        try:
            _, info = self._preview_image(service_base)
        except FileNotFoundError:
            return ImageUrlDto(imageUrl="", error=f"Editor preview missing for {self.RESOURCE_NAME}")
        return ImageUrlDto(imageUrl=info.url, imageInfoDto=info, error=self.configMessage)

    def get_image_base64(self, params: str, q: Optional[PluginQuestionDto],
                         service_base: str | None = None) -> ImageBase64Dto:
        try:
            png, info = self._preview_image(service_base)
        except FileNotFoundError:
            return ImageBase64Dto(error=f"Editor preview missing for {self.RESOURCE_NAME}")
        return ImageBase64Dto(
            base64Image=base64.b64encode(png).decode("ascii"),
            imageInfoDto=info,
            error=self.configMessage,
        )

    def get_html(self, params: str, q: Optional[PluginQuestionDto], plugin_dto=None) -> str:
        return editor_preview(self.RESOURCE_NAME, self.SERVICEPATH, self.config, plugin_dto,
                              init_js=self.INIT_JS, public_config=self.preview_config)

    def render_result(self, req: PluginRenderResultRequestDto) -> str:
        return self.get_html("", None, req.pluginDto)

    def get_angabe(self) -> str:
        return "Here part or the whole 'Angabe' will be dsiplayed"


    @abstractmethod
    def score(
        self,
        antwort: str,
        toleranz: ToleranzDto | None,
        answerDto: PluginAnswerDto | None,
        grade: float,
        config: str = "",
        pluginDto: PluginDto | None = None,
        varsQuestion: VarHashDto | None = None,
    ) -> PluginScoreInfoDto:
        """Grade the answer with the configuration supplied in this request."""
