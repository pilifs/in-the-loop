"""Moved to build/orchestration/pairs/dispatch_prompt.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_prompt

sys.modules[__name__] = dispatch_prompt
