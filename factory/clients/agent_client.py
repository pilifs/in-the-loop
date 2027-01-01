"""Moved to build/orchestration/clients/agent_client.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import agent_client

sys.modules[__name__] = agent_client
