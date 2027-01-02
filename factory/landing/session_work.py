"""Moved to build/landing/session_work.py. This file keeps the old name working."""
import sys

from build.landing import session_work

sys.modules[__name__] = session_work
