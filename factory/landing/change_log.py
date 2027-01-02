"""Moved to build/landing/change_log.py. This file keeps the old name working."""
import sys

from build.landing import change_log

sys.modules[__name__] = change_log
