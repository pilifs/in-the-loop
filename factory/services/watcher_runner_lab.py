"""Moved to build/landing/service/watcher_runner_lab.py. This file keeps the old name working."""
import sys

from build.landing.service import watcher_runner_lab

sys.modules[__name__] = watcher_runner_lab
