"""Moved to build/orchestration/campaigns/campaign_rehearsal/objective.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.campaign_rehearsal import objective

sys.modules[__name__] = objective
