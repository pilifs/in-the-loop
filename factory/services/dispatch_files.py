"""Moved to build/orchestration/pairs/dispatch_files.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_files

sys.modules[__name__] = dispatch_files
