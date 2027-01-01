"""Moved to build/commands/open_jobs.py. This file keeps the old name working."""
import sys

from build.commands import open_jobs

sys.modules[__name__] = open_jobs
