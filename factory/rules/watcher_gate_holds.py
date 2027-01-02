"""Moved to build/landing/rules/watcher_gate_holds.py. This file keeps the old name working."""
import sys

from build.landing.rules import watcher_gate_holds

sys.modules[__name__] = watcher_gate_holds
