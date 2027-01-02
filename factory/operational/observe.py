"""Moved to build/observability/observe.py. This file keeps the old name working."""
import sys

from build.observability import observe

sys.modules[__name__] = observe
