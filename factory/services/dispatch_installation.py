"""Moved to build/orchestration/pairs/dispatch_installation.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_installation

sys.modules[__name__] = dispatch_installation
