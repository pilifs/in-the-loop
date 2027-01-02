"""Moved to build/commands/evidence_demo.py. This file keeps the old name working."""
import sys

from build.commands import evidence_demo

sys.modules[__name__] = evidence_demo
