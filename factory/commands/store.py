"""Moved to build/commands/store.py. This file keeps the old name working."""
import sys

from build.commands import store

sys.modules[__name__] = store
