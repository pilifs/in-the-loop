"""Moved to build/observability/job_order.py. This file keeps the old name working."""
import sys

from build.observability import job_order

sys.modules[__name__] = job_order
