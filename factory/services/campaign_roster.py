"""Moved to build/orchestration/campaigns/campaign_roster.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaign_roster

sys.modules[__name__] = campaign_roster
