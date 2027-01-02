"""Moved to build/publication/sessions/session_history.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_history

sys.modules[__name__] = session_history
