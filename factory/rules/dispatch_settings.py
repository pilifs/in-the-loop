"""Moved to build/orchestration/pairs/rules/dispatch_settings.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import dispatch_settings

sys.modules[__name__] = dispatch_settings
