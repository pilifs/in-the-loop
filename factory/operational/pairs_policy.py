"""Moved to build/observability/pairs_policy.py. This file keeps the old name working."""
import sys

from build.observability import pairs_policy

sys.modules[__name__] = pairs_policy
