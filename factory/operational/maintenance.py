"""Moved to build/observability/maintenance.py. This file keeps the old name working."""
import sys

from build.observability import maintenance

sys.modules[__name__] = maintenance
