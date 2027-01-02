"""Moved to build/observability/admissions.py. This file keeps the old name working."""
import sys

from build.observability import admissions

sys.modules[__name__] = admissions
