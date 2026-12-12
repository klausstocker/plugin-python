"""Compatibility import for the Programming service."""

import sys

from plugins.programming import dataset_helper

sys.modules[__name__] = dataset_helper
