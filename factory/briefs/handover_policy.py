"""Moved to build/orchestration/queue/handover_policy.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import handover_policy

sys.modules[__name__] = handover_policy
