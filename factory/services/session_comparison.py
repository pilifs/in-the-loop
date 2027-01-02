"""Moved to build/publication/sessions/session_comparison.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_comparison

sys.modules[__name__] = session_comparison
