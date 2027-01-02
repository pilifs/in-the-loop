"""Moved to build/observability/query.py. This file keeps the old name working."""
import sys

from build.observability import query

sys.modules[__name__] = query
