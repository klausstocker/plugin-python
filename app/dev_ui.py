"""Compatibility installer for the Programming development dialogs."""

from core.dev_ui import install_dev_ui as install_plugin_dev_ui


def install_dev_ui(app, service_path, plugin="Python"):
    from plugins.programming.cpp_plugin import PluginCpp
    from plugins.programming.python_plugin import PluginPython
    from plugins.programming.sql_plugin import PluginSQL

    definition = {cls.RESOURCE_NAME: cls for cls in (PluginPython, PluginCpp, PluginSQL)}[plugin]
    install_plugin_dev_ui(
        app, service_path, plugin, example=definition.dev_example,
        init_js=definition.INIT_JS, config_js=definition.CONFIG_JS,
        config_scripts=definition.dev_config_scripts,
    )
