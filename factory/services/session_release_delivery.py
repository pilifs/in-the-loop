"""Moved to build/publication/sessions/session_release_delivery.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_release_delivery

sys.modules[__name__] = session_release_delivery
