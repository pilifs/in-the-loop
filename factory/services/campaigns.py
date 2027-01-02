"""Moved to build/orchestration/campaigns/campaigns.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaigns

sys.modules[__name__] = campaigns
