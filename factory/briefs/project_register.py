"""Moved to build/orchestration/queue/project_register.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import project_register

sys.modules[__name__] = project_register
