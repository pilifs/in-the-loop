"""Moved to build/landing/watcher_exceptions.py. This file keeps the old name working."""
import sys

from build.landing import watcher_exceptions

sys.modules[__name__] = watcher_exceptions
