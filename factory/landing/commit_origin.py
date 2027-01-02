"""Moved to build/landing/commit_origin.py. This file keeps the old name working."""
import sys

from build.landing import commit_origin

sys.modules[__name__] = commit_origin
