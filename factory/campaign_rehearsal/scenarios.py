"""Moved to build/orchestration/campaigns/campaign_rehearsal/scenarios.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.campaign_rehearsal import scenarios

sys.modules[__name__] = scenarios
