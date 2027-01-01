"""Moved to build/publication/sessions/session_records.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_records

sys.modules[__name__] = session_records
