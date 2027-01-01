"""Moved to build/libs/processes.py. This file keeps the old name working."""
import sys

from build.libs import processes

sys.modules[__name__] = processes
