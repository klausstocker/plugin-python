"""Compatibility import for the Programming service."""

import sys

from plugins.programming import formatting_endpoints

sys.modules[__name__] = formatting_endpoints
