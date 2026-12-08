"""Compatibility import for the Programming service."""

import sys

from plugins.programming import execution_feedback

sys.modules[__name__] = execution_feedback
