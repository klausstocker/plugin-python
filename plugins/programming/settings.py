"""Programming plugin service identity and defaults."""

import os

from core.logging import configure_logging


CONF_STANDARD_SERVICEPATH = "/pluginpython"
# Name des Plugin-Service
CONF_APPLICATION_NAME = "PythonCppPlugin"
# Name des Services wie es am Setup registriert wird
# Author des Plugins
CONF_PLUGIN_AUTHOR = "Klaus Stocker"
# Lizenz des Plugins
CONF_PLUGIN_LICENSE = "OpenSource"
# Name des Plugins wie es in Letto erscheint
CONF_PLUGIN = "Python"
# Version des Plugins
CONF_VERSION = "1.0"
# Java-Script function für die Initialisierung des Plugins wenn es im Java-Script modus laufen sollte
CONF_INIT_JS = "initPluginPython"
# Java-Script function für die Konfiguration des Plugins wenn es im Java-Script konfiguriert werden sollte
CONF_CONFIG_JS = "configPluginPython"
# Hilfe als HTML-Datei
CONF_HELPFILES = ["plugins/Python/Python.html"]
CONF_DETAILED_HELPFILE = "help/Python.html"
# Javascript Dateien die für dieses Plugin von LeTTo eingebunden werden müssen
CONF_JSLIBS = [
    "plugins/plugintools.js", "plugins/editor-theme.js",
    "plugins/config-theme.js",
    "plugins/Python/PythonScript.js", "plugins/Python/PythonConfigScript.js",
]
SERVICEPATH = os.getenv("SERVICEPATH", CONF_STANDARD_SERVICEPATH).rstrip("/")
logger = configure_logging("plugin-python", "/log/pluginpython.log", "PluginPythonLogLevel")
