"""Compatibility entry point for the original Programming editor preview."""

from core.preview import editor_preview as render_preview


def editor_preview(plugin: str, service_path: str, config: str = "", plugin_dto=None) -> str:
    from plugins.programming.main import create_plugin

    definition = create_plugin(plugin, "", config)
    if definition is not None:
        return render_preview(plugin, service_path, config, plugin_dto,
                              init_js=definition.INIT_JS, public_config=definition.preview_config)
    return render_preview(
        plugin, service_path, config, plugin_dto,
        init_js=f"initPlugin{plugin}",
        public_config=lambda settings: {"indication": str(settings.get("indication") or "")},
    )
