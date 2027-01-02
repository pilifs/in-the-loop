"""Moved to build/landing/service/writer_migration.py. This file keeps the old name working."""
import sys

from build.landing.service import writer_migration

sys.modules[__name__] = writer_migration
