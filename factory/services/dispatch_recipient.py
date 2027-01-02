"""Moved to build/orchestration/pairs/dispatch_recipient.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_recipient

sys.modules[__name__] = dispatch_recipient
