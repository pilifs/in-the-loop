"""Moved to factory/landing/finding_numbers.py. This file keeps the old name working."""
import sys

from factory.landing import finding_numbers

if __name__ == "__main__":
    sys.exit(finding_numbers.main())
sys.modules[__name__] = finding_numbers
