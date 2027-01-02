"""Moved to build/orchestration/pairs/dispatch_settings.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_settings

sys.modules[__name__] = dispatch_settings
