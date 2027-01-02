"""Moved to build/orchestration/campaigns/campaign_evidence/boundaries.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.campaign_evidence import boundaries

sys.modules[__name__] = boundaries
