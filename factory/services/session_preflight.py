"""Moved to build/publication/sessions/session_preflight.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_preflight

sys.modules[__name__] = session_preflight
