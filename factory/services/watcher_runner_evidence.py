"""Moved to build/landing/service/watcher_runner_evidence.py. This file keeps the old name working."""
import sys

from build.landing.service import watcher_runner_evidence

sys.modules[__name__] = watcher_runner_evidence
