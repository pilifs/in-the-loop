"""Moved to planning/briefs/brief_artifacts.py. This file keeps the old name working."""
import sys

from planning.briefs import brief_artifacts

sys.modules[__name__] = brief_artifacts
