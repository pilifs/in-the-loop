"""Moved to build/landing/writer_publication.py. This file keeps the old name working."""
import sys

from build.landing import writer_publication

sys.modules[__name__] = writer_publication
