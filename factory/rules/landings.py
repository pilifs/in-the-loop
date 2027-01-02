"""Moved to build/landing/rules/landings.py. This file keeps the old name working."""
import sys

from build.landing.rules import landings

sys.modules[__name__] = landings
