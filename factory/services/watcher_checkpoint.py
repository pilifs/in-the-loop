"""Moved to build/landing/service/watcher_checkpoint.py. This file keeps the old name working."""
import sys

from build.landing.service import watcher_checkpoint

sys.modules[__name__] = watcher_checkpoint
