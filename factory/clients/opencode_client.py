"""Moved to build/orchestration/clients/opencode_client.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import opencode_client

sys.modules[__name__] = opencode_client
