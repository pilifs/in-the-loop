"""Moved to build/publication/sessions/session_journal.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_journal

sys.modules[__name__] = session_journal
