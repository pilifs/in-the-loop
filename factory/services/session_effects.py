"""Moved to build/publication/sessions/session_effects.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_effects

sys.modules[__name__] = session_effects
