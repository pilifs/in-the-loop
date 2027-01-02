"""Moved to build/landing/service/watcher_repair.py. This file keeps the old name working."""
import sys

from build.landing.service import watcher_repair

sys.modules[__name__] = watcher_repair
