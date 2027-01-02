"""Moved to build/commands/rehearse_workloads.py. This file keeps the old name working."""
import sys

from build.commands import rehearse_workloads

sys.modules[__name__] = rehearse_workloads
