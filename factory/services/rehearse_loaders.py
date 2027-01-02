"""Moved to build/commands/rehearse_loaders.py. This file keeps the old name working."""
import sys

from build.commands import rehearse_loaders

sys.modules[__name__] = rehearse_loaders
