"""Read-only previews using the regular student editors."""

import base64
import binascii
import json
from html import escape


def editor_preview(plugin: str, service_path: str, config: str = "", plugin_dto=None) -> str:
    settings = {}
    # Prefer the configuration already resolved by LeTTo for this plugin/dataset.
    candidates = [getattr(plugin_dto, "jsonData", None)]
    candidates.append((getattr(plugin_dto, "params", None) or {}).get("config"))
    candidates.append(config)
    for candidate in candidates:
        if not candidate:
            continue
        try:
            try:
                value = json.loads(candidate)
            except ValueError:
                value = json.loads(base64.b64decode(candidate, validate=True).decode("utf-8"))
            if isinstance(value, dict):
                settings = value
                break
        except (ValueError, UnicodeError, binascii.Error):
            continue

    # Do not publish validation code, preparation SQL, or uploaded teacher files.
    display = {"indication": str(settings.get("indication") or "")}
    if plugin == "Cpp":
        display["language"] = "c" if settings.get("language") == "c" else "cpp"
    dto = json.dumps({
        "tagName": "plugin_preview", "serviceBase": service_path,
        "jsonData": json.dumps(display),
    }).replace("<", "\\u003c").replace("&", "\\u0026")
    static = escape(service_path.rstrip("/"), quote=True) + "/static"
    document = f'''<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<style>body {{margin:0;}}</style>
<script src="{static}/shared/plugintools.js"></script>
<script src="{static}/shared/editor-theme.js"></script>
<script src="{static}/{plugin}Script.js"></script></head>
<body><div id="plugin_preview_div"></div>
<script>initPlugin{plugin}(JSON.stringify({dto}), false);</script></body></html>'''
    # srcdoc runs even when LeTTo inserts the returned markup through innerHTML.
    return (f'<iframe class="letto-plugin-preview" title="{plugin} preview" '
            f'style="width:100%;height:500px;border:0" srcdoc="{escape(document, quote=True)}"></iframe>')
