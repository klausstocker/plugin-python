"""Compatibility import for the Programming service."""

import sys

from plugins.programming import cpp_execution_endpoints

sys.modules[__name__] = cpp_execution_endpoints
