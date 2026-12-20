"""Opt-in standalone teacher/student previews and local resource serving."""

import json
import os
from collections.abc import Callable
from html import escape
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from core.static_resources import SHARED_SCRIPTS, shared_script_response


def install_dev_ui(
    app: FastAPI, service_path: str, plugin: str, *,
    example: Callable[[], dict], init_js: str, config_js: str, config_scripts: tuple[str, ...],
    teacher_params: Callable[[str], dict] | None = None,
    uses_jquery: bool = True, student_hint: str | None = None,
) -> None:
    if os.getenv("PLUGIN_DEV_UI", "false").lower() != "true":
        return

    jquery = '<script src="https://code.jquery.com/jquery-4.0.0.min.js"></script>' if uses_jquery else ""
    hint = student_hint or "Edit the starter code and use the editor buttons. Reload this page to start a fresh preview."
    prefix = f"{service_path}/dev"
    resources = Path(os.getenv("RESOURCE_DIR", "/app/resources"))
    for script in SHARED_SCRIPTS:
        app.add_api_route(
            f"{prefix}/resources/plugins/{script}", shared_script_response(resources, script),
            methods=["GET"], include_in_schema=False,
        )
    app.mount(f"{prefix}/resources", StaticFiles(directory=resources), name=f"{plugin}-dev-resources")

    @app.get(f"{prefix}/student", response_class=HTMLResponse, include_in_schema=False)
    def student_preview(readonly: bool = False) -> str:
        config = example()
        dto = json.dumps({
            "tagName": "dev_student", "serviceBase": service_path,
            "jsonData": json.dumps(config),
        }).replace("<", "\\u003c")
        script_url = f"{prefix}/resources/plugins/{plugin}/{plugin}Script.js"
        return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{plugin} student preview — Example 1</title>
{jquery}
<script src="{escape(prefix, quote=True)}/resources/plugins/plugintools.js"></script>
<script src="{escape(prefix, quote=True)}/resources/plugins/editor-theme.js"></script>
<script src="{escape(script_url, quote=True)}"></script>
</head>
<body>
<h1>{plugin} student preview — Example 1</h1>
<p>{escape("Read-only preview." if readonly else hint)}</p>
<input type="hidden" class="dev_student_inp" value="">
<div id="dev_student_div"></div>
<script>
{init_js}(JSON.stringify({dto}), {json.dumps(not readonly)});
</script>
</body></html>"""

    @app.get(f"{prefix}/config", response_class=HTMLResponse, include_in_schema=False)
    def configuration_dialog() -> str:
        script_url = f"{prefix}/resources/plugins/{plugin}/{plugin}ConfigScript.js"
        support_scripts = "\n".join(
            f'<script src="{escape(prefix + "/resources/" + script, quote=True)}"></script>'
            for script in config_scripts
        )
        # JSON encoding also keeps custom service paths safe in the inline script.
        config = {"tagName": "dev", "serviceBase": service_path}
        if teacher_params:
            config["params"] = teacher_params(plugin)
        dto = json.dumps(config).replace("<", "\\u003c")
        return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{plugin} plugin development dialog</title>
{jquery}
<script src="{escape(prefix, quote=True)}/resources/plugins/plugintools.js"></script>
<script src="{escape(prefix, quote=True)}/resources/plugins/editor-theme.js"></script>
<script src="{escape(prefix, quote=True)}/resources/plugins/config-theme.js"></script>
{support_scripts}
<script src="{escape(script_url, quote=True)}"></script>
</head>
<body>
<h1>{plugin} plugin development dialog</h1>
<input type="hidden" class="configform_config" value="{{}}">
<div id="configform_div"></div>
<script>
{config_js}(JSON.stringify({dto}));
</script>
</body></html>"""
