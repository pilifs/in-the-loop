"""Moved to build/observability/database.py. This file keeps the old name working."""
import sys

from build.observability import database

sys.modules[__name__] = database
