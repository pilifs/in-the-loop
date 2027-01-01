"""Moved to build/commands/upstream.py. This file keeps the old name working."""
import sys

from build.commands import upstream

sys.modules[__name__] = upstream
