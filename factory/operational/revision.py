"""Moved to build/observability/revision.py. This file keeps the old name working."""
import sys

from build.observability import revision

sys.modules[__name__] = revision
