"""Moved to build/observability/catalog.py. This file keeps the old name working."""
import sys

from build.observability import catalog

sys.modules[__name__] = catalog
