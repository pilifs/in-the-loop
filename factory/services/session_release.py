"""Moved to build/publication/sessions/session_release.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_release

sys.modules[__name__] = session_release
