"""Moved to factory/older/sync.py. This file keeps the old name working."""
import sys

from factory.older import sync

if __name__ == "__main__":
    sys.exit(sync.command())
sys.modules[__name__] = sync
