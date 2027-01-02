"""Moved to build/landing/service/writer_recovery.py. This file keeps the old name working."""
import sys

from build.landing.service import writer_recovery

sys.modules[__name__] = writer_recovery
