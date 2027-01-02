"""Moved to build/publication/sessions/session_other_stores.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_other_stores

sys.modules[__name__] = session_other_stores
