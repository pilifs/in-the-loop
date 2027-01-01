"""Moved to build/orchestration/clients/harness_rule.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import harness_rule

sys.modules[__name__] = harness_rule
