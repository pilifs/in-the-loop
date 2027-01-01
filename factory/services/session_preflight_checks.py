"""Moved to build/publication/sessions/session_preflight_checks.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_preflight_checks

sys.modules[__name__] = session_preflight_checks
