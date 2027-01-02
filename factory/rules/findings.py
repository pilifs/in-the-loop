"""Moved to build/landing/rules/findings.py. This file keeps the old name working."""
import sys

from build.landing.rules import findings

sys.modules[__name__] = findings
