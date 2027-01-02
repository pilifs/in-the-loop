"""Moved to build/orchestration/pairs/dispatch_clients.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_clients

sys.modules[__name__] = dispatch_clients
