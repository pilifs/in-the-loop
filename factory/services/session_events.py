"""Moved to build/publication/sessions/session_events.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_events

sys.modules[__name__] = session_events
