"""Moved to planning/briefs/brief_authoring.py. This file keeps the old name working."""
import sys

from planning.briefs import brief_authoring

sys.modules[__name__] = brief_authoring
