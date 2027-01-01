"""Moved to build/commands/jobs.py. This file keeps the old name working."""
import sys

from build.commands import jobs

sys.modules[__name__] = jobs
