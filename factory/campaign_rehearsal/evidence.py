"""Moved to build/orchestration/campaigns/campaign_rehearsal/evidence.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.campaign_rehearsal import evidence

sys.modules[__name__] = evidence
