"""Serve the public Python plugin resources with and without a proxy prefix."""

import os

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def install_static_resources(app: FastAPI, service_path: str, plugin: str = 'Python', root_alias: bool = True) -> None:
    resources = os.getenv("RESOURCE_DIR", "/app/resources")
    directory = os.path.join(resources, f"plugins/{plugin}")
    # Container resources may not exist yet when the application is imported.
    prefixes = ("", service_path.rstrip("/")) if root_alias else (service_path.rstrip("/"),)

    def shared_script(filename: str):
        def serve():
            return FileResponse(os.path.join(resources, "plugins", filename), media_type="text/javascript")
        return serve

    for index, prefix in enumerate(dict.fromkeys(prefixes)):
        # Register before the plugin-specific /static mount.
        for filename in ("plugintools.js", "editor-theme.js", "config-theme.js", "diagnostic-navigation.js"):
            app.add_api_route(f"{prefix}/static/shared/{filename}", shared_script(filename),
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
