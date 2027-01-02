"""Moved to build/orchestration/campaigns/campaign_rehearsal/facts.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.campaign_rehearsal import facts

sys.modules[__name__] = facts
