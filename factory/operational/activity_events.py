"""Moved to build/observability/activity_events.py. This file keeps the old name working."""
import sys

from build.observability import activity_events

sys.modules[__name__] = activity_events
