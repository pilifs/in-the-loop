"""Moved to build/commands/file_checks.py. This file keeps the old name working."""
import sys

from build.commands import file_checks

sys.modules[__name__] = file_checks
