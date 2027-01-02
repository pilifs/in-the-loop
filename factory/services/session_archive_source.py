"""Moved to build/publication/sessions/session_archive_source.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_archive_source

sys.modules[__name__] = session_archive_source
