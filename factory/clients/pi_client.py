"""Moved to build/orchestration/clients/pi_client.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import pi_client

sys.modules[__name__] = pi_client
