"""Moved to build/orchestration/clients/agy_client.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import agy_client

sys.modules[__name__] = agy_client
