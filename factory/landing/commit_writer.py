"""Moved to build/landing/commit_writer.py. This file keeps the old name working."""
import sys

from build.landing import commit_writer

sys.modules[__name__] = commit_writer
