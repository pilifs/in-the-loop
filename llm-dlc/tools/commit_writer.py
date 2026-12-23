"""Moved to factory/landing/commit_writer.py. This file keeps the old name working."""
import sys

from factory.landing import commit_writer

sys.modules[__name__] = commit_writer
