"""Moved to build/landing/rules/watcher_gates.py. This file keeps the old name working."""
import sys

from build.landing.rules import watcher_gates

sys.modules[__name__] = watcher_gates
