#!/usr/bin/env python3
"""Moved to factory/landing/prune_workspaces.py. This file keeps the old name working."""
import sys

from factory.landing import prune_workspaces

if __name__ == "__main__":
    sys.exit(prune_workspaces.start())
sys.modules[__name__] = prune_workspaces
