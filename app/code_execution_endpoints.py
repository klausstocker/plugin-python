"""Compatibility import for the Programming service."""

import sys

from plugins.programming import code_execution_endpoints

sys.modules[__name__] = code_execution_endpoints
