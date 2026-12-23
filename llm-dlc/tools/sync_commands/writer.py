"""Moved to factory/older/sync_commands/writer.py. Earlier maintenance services require this path before handover."""
import sys

from factory.older.sync_commands import writer

sys.modules[__name__] = writer
