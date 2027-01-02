"""Moved to build/landing/campaign_line.py. This file keeps the old name working."""
import sys

from build.landing import campaign_line

sys.modules[__name__] = campaign_line
