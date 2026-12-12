"""LeTTo setup readiness checks and service registration."""

import asyncio
import os
import platform
import socket
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from logging import Logger

import httpx2 as httpx

from core.settings import ServiceSettings

SETUP_ENDPOINT_REGISTER = "/config/auth/user/registerplugin"


def get_system_info():
    # OS
    os_name = platform.system()
    os_version = platform.version()

    # IP
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    finally:
        s.close()

    return {
        "bs": f"{os_name} {os_version}",
        "ip": ip
    }

def _build_service_base_urls(settings: ServiceSettings) -> dict:
    """
    Erzeugt die öffentlichen URLs, unter denen das Setup dieses Service erreicht.
    PLUGIN_PUBLIC_URL muss die aus dem Docker-Netz erreichbare URL sein,
    z.B. http://plugin-python:8080
    """
    base = settings.internal_uri.rstrip("/")
    return {
        "root": base,
        "ping": f"{base}/ping",
        "pluginlist": f"{base}/open/pluginlist",
        "generalinfolist": f"{base}/open/generalinfolist",
        "generalinfo": f"{base}/open/generalinfo",
        "reloadplugindto": f"{base}{settings.service_path}/api/open/reloadplugindto",
        "info": f"{base}/info",
    }


async def _wait_until_service_is_ready(settings: ServiceSettings, primary_type: str, logger: Logger) -> dict:
    """
    Wartet, bis das Service von außen wirklich erreichbar ist.
    Das Setup ruft direkt nach der Registrierung synchron weitere Endpoints auf.
    """
    urls = _build_service_base_urls(settings)

    async with httpx.AsyncClient(timeout=3.0) as client:
        for attempt in range(1, settings.register_retries + 1):
            try:
                ping_ok = (await client.get(urls["ping"])).status_code == 200
                pluginlist_ok = (await client.get(urls["pluginlist"])).status_code == 200
                generalinfolist_ok = (await client.get(urls["generalinfolist"])).status_code == 200
                generalinfo_ok = (
                                     await client.post(
                                         urls["generalinfo"],
                                         json=primary_type,
                                     )
                                 ).status_code == 200

                if ping_ok and pluginlist_ok and generalinfolist_ok and generalinfo_ok:
                    logger.info("Service ist vollständig erreichbar und bereit für Setup-Registrierung")
                    return urls
            except Exception as ex:
                logger.info("Service noch nicht bereit (%s/%s): %s", attempt, settings.register_retries, ex)

            await asyncio.sleep(settings.register_delay)

    raise RuntimeError("Service wurde vor der Registrierung nicht rechtzeitig erreichbar")


# --------------------------
# Plugin am Setup registrieren
# --------------------------
REGISTRATION_TIMEZONE = ZoneInfo(os.getenv("TZ", "Europe/Berlin"))
SECONDS_BETWEEN_YEAR_0000_AND_UNIX_EPOCH = 62_167_219_200


def _dateinteger_now() -> int:
    """LeTTo DateInteger: seconds since 0000-01-01 00:00:00 (not Unix epoch)."""
    return int(time.time()) + SECONDS_BETWEEN_YEAR_0000_AND_UNIX_EPOCH


def _dateinteger_to_datetime(value: int) -> datetime:
    """Converts LeTTo DateInteger back to local datetime for HTML fields."""
    unix_seconds = value - SECONDS_BETWEEN_YEAR_0000_AND_UNIX_EPOCH
    return datetime.fromtimestamp(unix_seconds, tz=REGISTRATION_TIMEZONE)


SERVICE_START_TIME = _dateinteger_now()


def now_time_int() -> int:
    return _dateinteger_now()


def now_time_str() -> str:
    return datetime.now(REGISTRATION_TIMEZONE).strftime("%d.%m.%Y %H:%M:%S")


def _build_registration_payload(settings: ServiceSettings, info: dict) -> dict:
    last_registration_time = now_time_int()
    htmlServiceStart_time = _dateinteger_to_datetime(SERVICE_START_TIME).strftime("%d.%m.%Y %H:%M:%S")
    htmlLastRegistration_time = now_time_str()
    return {
        "name": settings.name,                # Name des Services
        "version": settings.version,                 # Version des Services
        "author": settings.author,            # Information über den Autor des Services
        "license": settings.license,          # Information über die Lizenz des Services
        "bs": info.get("bs", ""),    # Betriebssystem auf dem das Service läuft
        "ip": info.get("ip", ""),    # IP des Services
        "encoding": "UTF-8",                     # Zeichen-Encoding
        "programmingLanguage": "python",         # Programmiersprache in der das Service Programmiert wurde
        "nwLettoAddress": settings.network_address,
        # Adresse innerhalb des Docker-Netzwerkes nw-letto, wenn das Service dort direkt erreichbar ist
        # Name des Docker-Containers, dieser muss eindeutig sein!!
        # Bei externen Services auf anderen Servcern gibt es keinen dockerName, dann muss die externe URI eindeutig sein
        "dockerName": settings.container_name,
        # interne URI mit der auf das Service ohne Authentifizierung zugegriffen werden kann.
        # die URI muss protokoll://adresse:port/basisendpunkt enthalten woran dann die Standard-Plugin-Endpoints angehängt werden.
        # Ist die uriIntern nicht gesetzt dann wird wenn extern=True ist auf der uriExtern verbunden.
        # Läuft das Service also auf einem Fremdserver muss Benutzername und Passwort angegeben sein um sich am Fremdserver zu authentifizieren oder alle Endpunkte müssen offen sein.
        "uriIntern": settings.internal_uri + "/open",
        "extern": False,     # Service ist von Extern (Browser) direkt erreichbar
        # externe URI mit der vom Browser auf das Service zugegriffen werden kann (wenn extern=true)
        # Hier muss die gesamte absolute Basis-URI angegeben werden unter der die Plugin-Endpoints liegen
        "uriExtern": settings.external_uri,
        "plugin": True,      # Gibt an ob es sich bei dem Service um ein Plugin handelt
        "scalable": False,   # Gibt an ob das Service skalierbar (mehrfach vorkommen kann) ist
        "stateless": True,   # Gibt an ob das Service nur Stateless-Endpoints hat
        "username": "",      # Benutzername wenn das Service mit einer User-Authentifizierung am Plugin anmelden muss
        "password": "",      # Passwort wenn das Service mit einer User-Authentifizierung am Plugin anmelden muss
        "usePluginToken": False,
        # Wenn hier True steht, dann muss für das Plugin ein Token verwendet werden, der in der Schule gespeichert ist. Dieser Token muss für die Authentifizierung am Plugin verwendet werden. - Ist noch nicht implementiert.
        "serviceStartTime": SERVICE_START_TIME,  # Datum und Uhrzeit an der das Service gestartet wurde als DateInteger
        "lastRegistrationTime": last_registration_time,  # Datum und Uhrzeit der letzten Service-Registratur
        "params": {},  # zusätzliche nicht weiter definierte Parameter des Plugins
        "htmlServiceStartTime": htmlServiceStart_time,
        "htmlLastRegistrationTime": htmlLastRegistration_time
    }


async def register_plugin_in_setup(settings: ServiceSettings, primary_type: str, logger: Logger) -> None:
    logger.info("waiting for registration process!")
    if not settings.register_on_ready:
        logger.info("PLUGIN_REGISTER_ON_READY=false -> keine Registrierung")
        return

    if not settings.setup_uri:
        logger.warning("letto_setup_uri/LETTO_SETUP_URI ist nicht gesetzt -> Registrierung übersprungen")
        return

    await _wait_until_service_is_ready(settings, primary_type, logger)
    systeminfo = get_system_info()
    payload = _build_registration_payload(settings, systeminfo)
    register_url = f"{settings.setup_uri}{SETUP_ENDPOINT_REGISTER}"
    auth = httpx.BasicAuth("user", settings.setup_password)

    logger.info("trying to register plugin: %s", register_url)
    async with httpx.AsyncClient(timeout=10.0, auth=auth) as client:
        for attempt in range(1, settings.register_retries + 1):
            try:
                response = await client.post(register_url, json=payload)
                if 200 <= response.status_code < 300:
                    logger.info("Plugin erfolgreich beim Setup registriert: %s", register_url)
                    return

                logger.warning(
                    "Registrierung fehlgeschlagen (%s/%s), HTTP %s: %s",
                    attempt,
                    settings.register_retries,
                    response.status_code,
                    response.text,
                )
            except Exception as ex:
                logger.warning(
                    "Fehler bei Registrierung (%s/%s): %s",
                    attempt,
                    settings.register_retries,
                    ex,
                )

            await asyncio.sleep(settings.register_delay)

    raise RuntimeError("Plugin konnte nicht beim Setup registriert werden")
