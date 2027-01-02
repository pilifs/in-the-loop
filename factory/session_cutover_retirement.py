"""Moved to build/publication/sessions/session_cutover_retirement.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_cutover_retirement

sys.modules[__name__] = session_cutover_retirement
