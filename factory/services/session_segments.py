"""Moved to build/publication/sessions/session_segments.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_segments

sys.modules[__name__] = session_segments
