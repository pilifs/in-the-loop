"""Moved to build/commands/collector.py. This file keeps the old name working."""
import sys

from build.commands import collector

sys.modules[__name__] = collector
