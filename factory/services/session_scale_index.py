"""Moved to build/publication/sessions/session_scale_index.py. This file keeps the old name working."""
import sys

from build.publication.sessions import session_scale_index

sys.modules[__name__] = session_scale_index
