"""Moved to build/orchestration/campaigns/rules/campaigns.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.rules import campaigns

sys.modules[__name__] = campaigns
