"""Moved to factory/landing/projection_history.py. This file keeps the old name working."""
import sys

from factory.landing import projection_history

if __name__ == "__main__":
    sys.exit(projection_history.main())
sys.modules[__name__] = projection_history
