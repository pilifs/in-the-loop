"""Moved to build/orchestration/clients/harness_policy.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import harness_policy

sys.modules[__name__] = harness_policy
