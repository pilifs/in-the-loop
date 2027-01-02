"""Moved to build/publication/sessions/session_release_git.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_release_git

sys.modules[__name__] = session_release_git
