"""Moved to build/landing/service/writer_service.py. This file keeps the old name working."""
import sys

from build.landing.service import writer_service

sys.modules[__name__] = writer_service
