"""Moved to build/orchestration/campaigns/campaign_return_card.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaign_return_card

sys.modules[__name__] = campaign_return_card
