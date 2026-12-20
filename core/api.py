"""FastAPI application factory and LeTTo Open routes."""

import asyncio
import os
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import APIRouter, Body, FastAPI, Request
from fastapi.responses import FileResponse, PlainTextResponse

from core.base_plugin import BasePlugin
from core.configuration import ConfigurationStore
from core.dev_ui import install_dev_ui
from core.dto import (
    AdminInfoDto,
    ConfigurationMode,
    ImageBase64Dto,
    ImageUrlDto,
    LoadPluginRequestDto,
    PluginAngabeRequestDto,
    PluginConfigDto,
    PluginConfigurationInfoDto,
    PluginConfigurationInfoRequestDto,
    PluginConfigurationRequestDto,
    PluginDatasetListDto,
    PluginDto,
    PluginGeneralInfo,
    PluginGeneralInfoList,
    PluginRenderDto,
    PluginRenderLatexRequestDto,
    PluginRenderResultRequestDto,
    PluginRequestDto,
    PluginScoreInfoDto,
    PluginScoreRequestDto,
    PluginSetConfigurationDataRequestDto,
    PluginUpdateJavascriptRequestDto,
    ServiceInfoDTO,
)
from core.logging import install_request_logging
from core.registration import register_plugin_in_setup
from core.registry import PluginRegistry, encode_question_config
from core.settings import ServiceSettings
from core.static_resources import install_static_resources, sync_resources_for_webserver


def mount_internal_open(router_prefix: str, registry, configurations, log_dataset_transfer,
                        settings: ServiceSettings) -> APIRouter:
    r = APIRouter(prefix=router_prefix)

    @r.get("/pluginlist")
    def plugin_list():
        return list(registry.plugins.keys())

    @r.get("/generalinfolist", response_model=PluginGeneralInfoList)
    def general_info_list():
        lst = [registry.create(t, "", "").plugin_general_info(t) for t in registry.plugins.keys()]
        return PluginGeneralInfoList(pluginInfos=lst)

    @r.post("/generalinfo", response_model=PluginGeneralInfo)
    def general_info(plugintyp: str = Body(..., embed=False)):
        pi = registry.create(plugintyp, "", "")
        if not pi:
            return PluginGeneralInfo(typ=plugintyp)
        return pi.plugin_general_info(plugintyp)

    @r.post("/gethtml", response_class=PlainTextResponse)
    def get_html(req: PluginRequestDto):
        pi = registry.create(req.typ or "", req.name or "", req.config or "")
        return "" if not pi else pi.get_html(req.params or "", req.q, req.pluginDto)

    @r.post("/angabe", response_class=PlainTextResponse)
    def get_angabe(req: PluginRequestDto):
        pi = registry.create(req.typ or "", req.name or "", req.config or "")
        return "" if not pi else pi.get_angabe()

    @r.post("/generatedatasets", response_model=PluginDatasetListDto)
    def generate_datasets(req: PluginRequestDto):
        return PluginDatasetListDto(datasets=[])

    @r.post("/image", response_model=ImageBase64Dto)
    def image(req: PluginRequestDto, request: Request):
        pi = registry.create(req.typ or "", req.name or "", req.config or "")
        if not pi:
            return ImageBase64Dto(error="unknown plugin")
        service_base = settings.public_service_url(pi.SERVICEPATH, str(request.base_url))
        return pi.get_image_base64(req.params or "", req.q, service_base)

    @r.post("/imageurl", response_model=ImageUrlDto)
    def image_url(req: PluginRequestDto, request: Request):
        pi = registry.create(req.typ or "", req.name or "", req.config or "")
        if not pi:
            return ImageUrlDto(imageUrl="", error="unknown plugin")
        return pi.get_image_url(settings.public_service_url(pi.SERVICEPATH, str(request.base_url)))

    @r.post("/imagetemplates")
    def image_templates(req: PluginRequestDto):
        plugin = registry.plugins.get(req.typ or "")
        label = plugin.IMAGE_TEMPLATE_LABEL if plugin else BasePlugin.IMAGE_TEMPLATE_LABEL
        return [[label, f'[PIG {req.name} ""]', label]]

    @r.post("/score", response_model=PluginScoreInfoDto)
    def score(req: PluginScoreRequestDto):
        log_dataset_transfer("/open score request", vars_question=req.varsQuestion, plugin_dto=req.pluginDto)
        pi = registry.create(req.typ or "", req.name or "", req.config or "")
        if not pi:
            return PluginScoreInfoDto()
        return pi.score(
            req.antwort or "",
            req.toleranz,
            req.answerDto,
            req.grade,
            req.config or "",
            req.pluginDto,
            req.varsQuestion,
        )

    @r.post("/modifyangabe", response_class=PlainTextResponse)
    def modify_angabe(req: PluginAngabeRequestDto):
        return req.text

    @r.post("/modifyangabetextkomplett", response_class=PlainTextResponse)
    def modify_angabe_textkomplett(req: PluginAngabeRequestDto):
        return req.text

    @r.post("/updatepluginstringjavascript", response_class=PlainTextResponse)
    def update_pluginstring_javascript(req: PluginUpdateJavascriptRequestDto):
        return req.pluginstring

    @r.post("/loadplugindto", response_model=PluginDto)
    def load_plugin_dto(req: LoadPluginRequestDto, request: Request):
        log_dataset_transfer("/open loadplugindto request", question=req.q)
        plugin_dto = build_plugin_dto(req, request)
        log_dataset_transfer("/open loadplugindto response", question=req.q, plugin_dto=plugin_dto)
        return plugin_dto

    def build_plugin_dto(req: LoadPluginRequestDto, request: Request):
        pi = registry.create(req.typ or "", req.name or "", req.config or "")
        if not pi:
            return PluginDto()
        tag_name = f"{(req.q.id if req.q else 0)}_{req.name}_{req.nr}"
        service_base = settings.public_service_url(pi.SERVICEPATH, str(request.base_url))
        return PluginDto(
            tagName=tag_name,
            imageUrl=pi.get_image_url(service_base).imageUrl or "",
            width=500,
            height=500,
            params={"serviceBase": pi.SERVICEPATH},
            jsonData=encode_question_config(pi.client_config(req.config, req.q), pi.CONFIG_MODEL)
        )

    @r.post("/renderlatex", response_model=PluginRenderDto)
    def render_latex(req: PluginRenderLatexRequestDto):
        # keep empty like BasePlugin default
        return PluginRenderDto()

    @r.post("/renderpluginresult", response_model=PluginRenderDto)
    def render_plugin_result(req: PluginRenderResultRequestDto):
        pi = registry.create(req.typ or "", req.name or "", req.config or "")
        if not pi:
            return PluginRenderDto(source="")
        if req.tex:
            return PluginRenderDto(source="")
        return PluginRenderDto(source=pi.render_result(req))

    # Liefert die Informationen welche notwendig sind um einen Konfigurationsdialog zu starten<br>
    # Ist die configurationID gesetzt wird eine Konfiguration gestartet und damit auch die restlichen Endpoints für die Konfiguration aktiviert.
    # LeTTo/Plugintester muss die configurationID für jeden Konfigurationsdialog eindeutig setzen, sie dient als Zustandsdefinition
    # Die Konfiguration ist NICHT stateless - der Zustand muss über die configurationID beidseitig gespeichert werden.
    # Nach längerer Untätigkeit sollte der Zustand der ConfigurationID wieder entfernt werden (z.B. über die timeout Angabe) damit es nicht zu einem Speicherüberlauf am Plugin-Service kommt<br>
    # Im Zustand müssen typ,name und config gespeichert werden<br>
    # Die Konfiguration kann über die configurationID jederzeit über open-Endpoints mit den restlichen Endpoints abgefragt und verändert werden<br>
    # Die configurationID wird also als Authentifizierung an den Open-Endpoints verwendet.<br>
    @r.post("/configurationinfo", response_model=PluginConfigurationInfoDto)
    def configuration_info(req: PluginConfigurationInfoRequestDto):
        log_dataset_transfer("/open configurationinfo request")
        pi = registry.create(req.typ or "", req.name or "", req.config or "")
        if not pi:
            return PluginConfigurationInfoDto(
                configurationID=req.configurationID or "",
                configurationMode=ConfigurationMode.STRING,
            )

        cid = req.configurationID or ""
        if cid:
            state = configurations.create_or_update_configuration_state(
                configuration_id=cid,
                typ=req.typ or "",
                name=req.name or "",
                config=req.config or "",
                plugin_python=pi,
                question_dto=None,
                timeout=req.timeout or 300,
            )
            return state.pluginConfigurationInfoDto

        return pi.plugin_configuration_info(cid)

    @r.post("/setconfigurationdata", response_model=PluginConfigDto)
    def set_configuration_data(req: PluginSetConfigurationDataRequestDto, request: Request):
        log_dataset_transfer("/open setconfigurationdata request", question=req.questionDto)
        state = configurations.get_configuration_state(req.configurationID)
        if state is None:
            return PluginConfigDto(
                configurationID=req.configurationID or "",
                typ=req.typ or "",
                errorMsg="configurationID unknown or expired",
            )

        updated_state = configurations.create_or_update_configuration_state(
            configuration_id=state.configurationID,
            typ=req.typ or state.typ,
            name=state.name,
            config=req.configuration if req.configuration is not None else state.config,
            plugin_python=state.pluginPython,
            question_dto=req.questionDto if req.questionDto is not None else state.questionDto,
            timeout=state.timeout,
        )

        updated_state.pluginConfigDto.pluginDto = build_plugin_dto(
            LoadPluginRequestDto(
                typ=updated_state.typ or "",
                name=updated_state.name or "",
                config=updated_state.config or "",
                q=updated_state.questionDto or None,
                configurationID=updated_state.configurationID,
            ),
            request,
        )

        return updated_state.pluginConfigDto

    @r.post("/getconfiguration", response_class=PlainTextResponse)
    def get_configuration(req: PluginConfigurationRequestDto):
        state = configurations.get_configuration_state(req.configurationID)
        if state is None:
            return ""
        return state.config or ""

    @r.post("/reloadplugindto", response_model=PluginDto)
    def reload_plugin_dto(req: LoadPluginRequestDto, request: Request):
        log_dataset_transfer("/open reloadplugindto request", question=req.q)
        effective_typ = req.typ or ""
        effective_name = req.name or ""
        effective_config = req.config or ""
        effective_question = req.q

        if req.configurationID:
            state = configurations.get_configuration_state(req.configurationID)
            if state is not None:
                effective_typ = state.typ or effective_typ
                effective_name = state.name or effective_name
                effective_config = state.config or effective_config
                effective_question = state.questionDto or effective_question

        pi = registry.create(effective_typ, effective_name, effective_config)
        if not pi:
            return PluginDto()

        tag_name = f"{(effective_question.id if effective_question else 0)}_{effective_name}_{req.nr or 0}"
        client_config = pi.client_config(effective_config, effective_question)
        service_base = settings.public_service_url(pi.SERVICEPATH, str(request.base_url))
        plugin_dto = PluginDto(
            tagName=tag_name,
            imageUrl=pi.get_image_url(service_base).imageUrl or "",
            width=500,
            height=500,
            params={"config": client_config or "", "serviceBase": pi.SERVICEPATH},
            jsonData=encode_question_config(client_config, pi.CONFIG_MODEL),
        )
        log_dataset_transfer("/open reloadplugindto response", question=effective_question, plugin_dto=plugin_dto)
        return plugin_dto

    return r




def create_app(
    *,
    settings: ServiceSettings,
    plugins: list[type[BasePlugin]],
    logger,
    routers=(),
    on_startup=None,
    teacher_params=None,
    add_question_params=lambda config, question: None,
    log_dataset_transfer=lambda *args, **kwargs: None,
) -> FastAPI:
    registry = PluginRegistry(plugins)
    primary = plugins[0]
    configurations = ConfigurationStore(settings, add_question_params, log_dataset_transfer, teacher_params)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if on_startup is not None:
            on_startup()
        sync_resources_for_webserver(logger)
        task = None
        if settings.register_on_ready:
            task = asyncio.create_task(register_plugin_in_setup(settings, primary.TYPE, logger))
        try:
            yield
        finally:
            if task is not None:
                if not task.done():
                    task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    app = FastAPI(title=settings.name, version=settings.version, lifespan=lifespan)
    app.state.plugin_registry = registry
    app.state.plugin_configurations = configurations
    for plugin in plugins:
        install_static_resources(app, plugin.SERVICEPATH, plugin.RESOURCE_NAME, root_alias=plugin is primary)
    install_request_logging(app, logger)

    @app.get("/help", response_class=FileResponse)
    @app.get(f"{settings.service_path}/help", response_class=FileResponse)
    def detailed_help():
        path = os.path.join(os.getenv("RESOURCE_DIR", "/app/resources"), primary.DETAILED_HELPFILE)
        return FileResponse(path, media_type="text/html")


    # Info endpoints (both internal and external convenience)
    @app.get("/ping", response_class=PlainTextResponse)
    def ping() -> str:
        return "pong"


    PING_SERVICEPATH: str = f"{settings.service_path}/ping"
    @app.get(PING_SERVICEPATH, response_class=PlainTextResponse)
    def ping_servicepath() -> str:
        return "pong"


    @app.get(f"{settings.service_path}/open/ping", response_class=PlainTextResponse)
    def ping_open() -> str:
        return "pong"


    @app.get("/info", response_model=ServiceInfoDTO)
    def info():
        return ServiceInfoDTO(
            serviceName=settings.name,
            version="0.1",
            author=settings.author,
            starttime=datetime.now().isoformat(),
            adminInfoDto=AdminInfoDto(applicationname=settings.name),
        )


    @app.get(f"{settings.service_path}/open/info", response_model=ServiceInfoDTO)
    def info_open():
        return info()

    @app.get("/version", response_class=PlainTextResponse)
    def version():
        return settings.version

    for router in routers:
        app.include_router(router)
    for plugin in plugins:
        if plugin.dev_example is not None:
            install_dev_ui(
                app, plugin.SERVICEPATH, plugin.RESOURCE_NAME, example=plugin.dev_example,
                init_js=plugin.INIT_JS, config_js=plugin.CONFIG_JS, config_scripts=plugin.dev_config_scripts,
                teacher_params=teacher_params, uses_jquery=plugin.dev_uses_jquery, student_hint=plugin.dev_student_hint,
            )
    for prefix in ("/open", f"{settings.service_path}/open"):
        app.include_router(mount_internal_open(prefix, registry, configurations, log_dataset_transfer, settings))

    extern_router = APIRouter(prefix=settings.external_open)

    @extern_router.get("/pluginlist")
    def extern_pluginlist():
        return list(registry.plugins.keys())


    @extern_router.get("/generalinfolist", response_model=PluginGeneralInfoList)
    def extern_generalinfolist():
        lst = [registry.create(t, "", "").plugin_general_info(t) for t in registry.plugins.keys()]
        return PluginGeneralInfoList(pluginInfos=lst)


    @extern_router.post("/generalinfo", response_model=PluginGeneralInfo)
    def extern_generalinfo(plugintyp: str = Body(..., embed=False)):
        pi = registry.create(plugintyp, "", "")
        if not pi:
            return PluginGeneralInfo(typ=plugintyp)
        return pi.plugin_general_info(plugintyp)


    @extern_router.post("/reloadplugindto", response_model=PluginDto)
    def extern_reload(req: LoadPluginRequestDto, request: Request):
        # Use the /open implementation semantics
        pi = registry.create(req.typ or "", req.name or "", req.config or "")
        if not pi:
            return PluginDto()
        tag_name = f"{(req.q.id if req.q else 0)}_{req.name}_{req.nr}"
        client_config = pi.client_config(req.config, req.q)
        service_base = settings.public_service_url(pi.SERVICEPATH, str(request.base_url))
        return PluginDto(
            tagName=tag_name,
            imageUrl=pi.get_image_url(service_base).imageUrl or "",
            width=500,
            height=500,
            params={"config": client_config or "", "serviceBase": pi.SERVICEPATH},
            jsonData=encode_question_config(client_config, pi.CONFIG_MODEL),
        )


    app.include_router(extern_router)

    return app
