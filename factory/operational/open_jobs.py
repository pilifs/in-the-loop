"""Moved to build/observability/open_jobs.py. This file keeps the old name working."""
import sys

from build.observability import open_jobs

sys.modules[__name__] = open_jobs
