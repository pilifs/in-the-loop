"""Moved to build/orchestration/campaigns/campaign_evidence/records.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.campaign_evidence import records

sys.modules[__name__] = records
