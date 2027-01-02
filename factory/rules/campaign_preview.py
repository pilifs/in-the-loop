"""Moved to build/orchestration/campaigns/rules/campaign_preview.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.rules import campaign_preview

sys.modules[__name__] = campaign_preview
