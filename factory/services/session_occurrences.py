"""Moved to build/publication/sessions/session_occurrences.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_occurrences

sys.modules[__name__] = session_occurrences
