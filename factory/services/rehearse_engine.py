"""Moved to build/commands/rehearse_engine.py. This file keeps the old name working."""
import sys

from build.commands import rehearse_engine

sys.modules[__name__] = rehearse_engine
