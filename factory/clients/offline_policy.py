"""Moved to build/orchestration/clients/offline_policy.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import offline_policy

sys.modules[__name__] = offline_policy
