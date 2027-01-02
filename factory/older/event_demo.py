"""Moved to build/commands/event_demo.py. This file keeps the old name working."""
import sys

from build.commands import event_demo

sys.modules[__name__] = event_demo
