"""Moved to build/publication/sessions/session_redaction.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_redaction

sys.modules[__name__] = session_redaction
