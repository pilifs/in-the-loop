"""Moved to build/commands/rehearse_runner.py. This file keeps the old name working."""
import sys

from build.commands import rehearse_runner

sys.modules[__name__] = rehearse_runner
