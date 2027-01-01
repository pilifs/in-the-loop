"""Moved to build/orchestration/clients/trial_transport.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import trial_transport

sys.modules[__name__] = trial_transport
