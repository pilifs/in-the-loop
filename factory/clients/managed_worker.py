"""Moved to build/orchestration/clients/managed_worker.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import managed_worker

sys.modules[__name__] = managed_worker
