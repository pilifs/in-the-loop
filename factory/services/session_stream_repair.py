"""Moved to build/publication/sessions/session_stream_repair.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_stream_repair

sys.modules[__name__] = session_stream_repair
