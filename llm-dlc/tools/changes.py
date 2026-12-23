"""Moved to factory/landing/changes.py. This file keeps the old name working."""
import sys

from factory.landing import changes

if __name__ == "__main__":
    sys.exit(changes.main())
sys.modules[__name__] = changes
