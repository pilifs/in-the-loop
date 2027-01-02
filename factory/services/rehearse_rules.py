"""Moved to build/commands/rehearse_rules.py. This file keeps the old name working."""
import sys

from build.commands import rehearse_rules

sys.modules[__name__] = rehearse_rules
