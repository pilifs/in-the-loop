"""Moved to build/orchestration/runs/launch_look.py. This file keeps the old name working."""
import sys

from build.orchestration.runs import launch_look

sys.modules[__name__] = launch_look
