"""Moved to factory/landing/merge_resolution.py. This file keeps the old name working."""
import sys

from factory.landing import merge_resolution

if __name__ == "__main__":
    sys.exit(merge_resolution.main())
sys.modules[__name__] = merge_resolution
