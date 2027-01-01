"""Moved to build/publication/sessions/session_commits.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_commits

sys.modules[__name__] = session_commits
