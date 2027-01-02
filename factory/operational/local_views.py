"""Moved to build/observability/local_views.py. This file keeps the old name working."""
import sys

from build.observability import local_views

sys.modules[__name__] = local_views
