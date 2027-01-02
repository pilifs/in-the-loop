"""Moved to build/orchestration/clients/python_limit_start.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import python_limit_start

sys.modules[__name__] = python_limit_start
