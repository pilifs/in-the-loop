"""Moved to build/landing/service/writer_backlog.py. This file keeps the old name working."""
import sys

from build.landing.service import writer_backlog

sys.modules[__name__] = writer_backlog
