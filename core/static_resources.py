"""Serve the public Python plugin resources with and without a proxy prefix."""

import os
import shutil
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


SHARED_SCRIPTS = ("plugintools.js", "editor-theme.js", "config-theme.js", "diagnostic-navigation.js")
CORE_RESOURCES = Path(__file__).resolve().parent / "resources"


def resource_path(base: str | Path, relative_path: str) -> Path:
    path = Path(base) / relative_path
    if not path.exists() and relative_path in {f"plugins/{name}" for name in SHARED_SCRIPTS}:
        return CORE_RESOURCES / relative_path
    return path


def shared_script_response(base: str | Path, filename: str):
    def serve():
        return FileResponse(resource_path(base, f"plugins/{filename}"), media_type="text/javascript")

    return serve


def install_static_resources(app: FastAPI, service_path: str, plugin: str = 'Python', root_alias: bool = True) -> None:
    resources = os.getenv("RESOURCE_DIR", "/app/resources")
    directory = os.path.join(resources, f"plugins/{plugin}")
    # Container resources may not exist yet when the application is imported.
    prefixes = ("", service_path.rstrip("/")) if root_alias else (service_path.rstrip("/"),)

    for index, prefix in enumerate(dict.fromkeys(prefixes)):
        # Register before the plugin-specific /static mount.
        for filename in SHARED_SCRIPTS:
            app.add_api_route(f"{prefix}/static/shared/{filename}", shared_script_response(resources, filename),
                              methods=["GET"], include_in_schema=False)
        app.mount(
            f"{prefix}/static/help",
            StaticFiles(directory=os.path.join(resources, "help"), check_dir=False),
            name=f"{plugin.lower()}-help-{index}",
        )
        app.mount(
            f"{prefix}/static/ace",
            StaticFiles(directory=os.path.join(resources, "vendor/ace"), check_dir=False),
            name=f"{plugin.lower()}-ace-{index}",
        )
        app.mount(
            f"{prefix}/static/formatting",
            StaticFiles(directory=os.path.join(resources, "formatting"), check_dir=False),
            name=f"{plugin.lower()}-formatting-{index}",
        )
        app.mount(
            f"{prefix}/static",
            StaticFiles(directory=directory, check_dir=False),
            name=f"{plugin.lower()}-static-{index}",
        )


def read_resource_text(rel_path: str) -> str:
    """
    Reads from ./resources (project root) at runtime inside container.
    We keep it file-based (no pkg resources) to make copying easy.
    """
    base = os.getenv("RESOURCE_DIR", "/app/resources")
    path = resource_path(base, rel_path)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return f"@ERROR: resource not found: {rel_path}"


def _copy_tree_contents(src_dir: str, dst_dir: str, logger) -> None:
    if not os.path.isdir(src_dir):
        logger.warning("Resource-Quelle existiert nicht: %s", src_dir)
        return
    os.makedirs(dst_dir, exist_ok=True)
    for entry in os.listdir(src_dir):
        src = os.path.join(src_dir, entry)
        dst = os.path.join(dst_dir, entry)
        if os.path.isdir(src):
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)


def sync_resources_for_webserver(logger) -> None:
    """
    Kopiert Ressourcen in Host-Volumes, damit Proxy/Webserver direkt darauf zugreifen kann.
    Quelle: ${RESOURCE_DIR}/plugins
    Ziele:
      - letto_pathPlugins / LETTO_PATH_PLUGINS
      - letto_pathImages / LETTO_PATH_IMAGES + "/plugins"
    """
    resource_dir = os.getenv("RESOURCE_DIR", "/app/resources")
    source_plugins_dir = os.path.join(resource_dir, "plugins")

    plugin_target = os.getenv("letto_pathPlugins", os.getenv("LETTO_PATH_PLUGINS", "")).strip()
    image_base = os.getenv("letto_pathImages", os.getenv("LETTO_PATH_IMAGES", "")).strip()
    image_plugins_target = os.path.join(image_base, "plugins") if image_base else ""

    targets = [path for path in [plugin_target, image_plugins_target] if path]
    if not targets:
        logger.info("Kein Zielpfad für Web-Ressourcen gesetzt (letto_pathPlugins/letto_pathImages).")
        return

    for target in targets:
        try:
            _copy_tree_contents(source_plugins_dir, target, logger)
            for filename in SHARED_SCRIPTS:
                script = resource_path(resource_dir, f"plugins/{filename}")
                if script.is_file():
                    shutil.copy2(script, Path(target) / filename)
            logger.info("Plugin-Ressourcen nach %s synchronisiert.", target)
        except Exception as ex:
            logger.warning("Konnte Ressourcen nicht nach %s kopieren: %s", target, ex)
