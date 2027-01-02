"""Moved to build/landing/prune_workspaces.py. This file keeps the old name working."""
import sys

from build.landing import prune_workspaces

sys.modules[__name__] = prune_workspaces
