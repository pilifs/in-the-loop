"""Moved to build/orchestration/pairs/dispatch_lab.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_lab

sys.modules[__name__] = dispatch_lab
