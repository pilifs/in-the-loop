"""Moved to build/commands/rehearse_keeper.py. This file keeps the old name working."""
import sys

from build.commands import rehearse_keeper

sys.modules[__name__] = rehearse_keeper
