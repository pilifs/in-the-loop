"""Moved to build/orchestration/campaigns/rules/campaign_integration.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.rules import campaign_integration

sys.modules[__name__] = campaign_integration
