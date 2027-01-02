"""Moved to build/observability/inventory_snapshot.py. This file keeps the old name working."""
import sys

from build.observability import inventory_snapshot

sys.modules[__name__] = inventory_snapshot
