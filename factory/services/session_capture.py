"""Moved to build/publication/sessions/session_capture.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_capture

sys.modules[__name__] = session_capture
