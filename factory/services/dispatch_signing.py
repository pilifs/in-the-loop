"""Moved to build/orchestration/pairs/dispatch_signing.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_signing

sys.modules[__name__] = dispatch_signing
