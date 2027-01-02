"""Moved to build/publication/sessions/session_store_plan.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_store_plan

sys.modules[__name__] = session_store_plan
