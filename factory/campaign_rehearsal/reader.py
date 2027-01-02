"""Moved to build/orchestration/campaigns/campaign_rehearsal/reader.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.campaign_rehearsal import reader

sys.modules[__name__] = reader
