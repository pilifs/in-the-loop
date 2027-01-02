"""Moved to build/observability/local_inputs.py. This file keeps the old name working."""
import sys

from build.observability import local_inputs

sys.modules[__name__] = local_inputs
