"""Moved to build/orchestration/clients/opencode_messages.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import opencode_messages

sys.modules[__name__] = opencode_messages
