"""Moved to build/observability/attempt_history.py. This file keeps the old name working."""
import sys

from build.observability import attempt_history

sys.modules[__name__] = attempt_history
