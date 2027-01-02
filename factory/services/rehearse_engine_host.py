"""Moved to build/commands/rehearse_engine_host.py. This file keeps the old name working."""
import sys

from build.commands import rehearse_engine_host

sys.modules[__name__] = rehearse_engine_host
