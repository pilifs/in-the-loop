"""Moved to build/landing/service/watcher_gate_git.py. This file keeps the old name working."""
import sys

from build.landing.service import watcher_gate_git

sys.modules[__name__] = watcher_gate_git
