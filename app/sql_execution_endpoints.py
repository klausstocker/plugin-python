"""Compatibility import for the Programming service."""

import sys

from plugins.programming import sql_execution_endpoints

sys.modules[__name__] = sql_execution_endpoints
