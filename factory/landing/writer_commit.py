"""Moved to build/landing/writer_commit.py. This file keeps the old name working."""
import sys

from build.landing import writer_commit

sys.modules[__name__] = writer_commit
