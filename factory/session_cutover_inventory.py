"""Moved to build/publication/sessions/session_cutover_inventory.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_cutover_inventory

sys.modules[__name__] = session_cutover_inventory
