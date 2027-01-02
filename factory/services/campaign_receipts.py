"""Moved to build/orchestration/campaigns/campaign_receipts.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaign_receipts

sys.modules[__name__] = campaign_receipts
