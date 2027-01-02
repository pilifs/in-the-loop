"""Moved to build/orchestration/campaigns/campaign_integration.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaign_integration

sys.modules[__name__] = campaign_integration
