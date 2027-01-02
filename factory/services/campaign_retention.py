"""Moved to build/orchestration/campaigns/campaign_retention.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaign_retention

sys.modules[__name__] = campaign_retention
