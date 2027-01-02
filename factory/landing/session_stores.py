"""Moved to build/landing/session_stores.py. This file keeps the old name working."""
import sys

from build.landing import session_stores

sys.modules[__name__] = session_stores
