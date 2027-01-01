"""Moved to build/libs/brief_paths.py. This file keeps the old name working."""
import sys

from build.libs import brief_paths

sys.modules[__name__] = brief_paths
