"""Moved to build/observability/activity.py. This file keeps the old name working."""
import sys

from build.observability import activity

sys.modules[__name__] = activity
