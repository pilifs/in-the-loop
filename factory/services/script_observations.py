"""Moved to build/observability/script_observations.py. This file keeps the old name working."""
import sys

from build.observability import script_observations

sys.modules[__name__] = script_observations
