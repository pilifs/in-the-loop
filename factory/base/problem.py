"""Moved to build/libs/problem.py. This file keeps the old name working."""
import sys

from build.libs import problem

sys.modules[__name__] = problem
