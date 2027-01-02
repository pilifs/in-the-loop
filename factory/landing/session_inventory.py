"""Moved to build/landing/session_inventory.py. This file keeps the old name working."""
import sys

from build.landing import session_inventory

sys.modules[__name__] = session_inventory
