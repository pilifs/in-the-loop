"""Moved to factory/landing/change_log.py. This file keeps the old name working."""
import sys

from factory.landing import change_log

if __name__ == "__main__":
    sys.exit(change_log.main())
sys.modules[__name__] = change_log
