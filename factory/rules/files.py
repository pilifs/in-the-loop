"""Moved to build/landing/rules/files.py. This file keeps the old name working."""
import sys

from build.landing.rules import files

sys.modules[__name__] = files
