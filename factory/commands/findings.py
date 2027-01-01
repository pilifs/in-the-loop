"""Moved to build/commands/findings.py. This file keeps the old name working."""
import sys

from build.commands import findings

sys.modules[__name__] = findings
