"""Moved to build/observability/project.py. This file keeps the old name working."""
import sys

from build.observability import project

sys.modules[__name__] = project
