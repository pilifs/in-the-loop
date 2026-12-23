"""Moved to factory/landing/landing_timing.py. This file keeps the old name working."""
import sys

from factory.landing import landing_timing

if __name__ == "__main__":
    sys.exit(landing_timing.main())
sys.modules[__name__] = landing_timing
