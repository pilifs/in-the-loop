"""Moved to build/orchestration/clients/turn_recording.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import turn_recording

sys.modules[__name__] = turn_recording
