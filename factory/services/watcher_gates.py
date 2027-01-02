"""Moved to build/landing/service/watcher_gates.py. This file keeps the old name working."""
import sys

from build.landing.service import watcher_gates

sys.modules[__name__] = watcher_gates
