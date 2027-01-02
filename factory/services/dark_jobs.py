"""Moved to build/observability/dark_jobs.py. This file keeps the old name working."""
import sys

from build.observability import dark_jobs

sys.modules[__name__] = dark_jobs
