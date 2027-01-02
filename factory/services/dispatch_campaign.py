"""Moved to build/orchestration/campaigns/dispatch_campaign.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import dispatch_campaign

sys.modules[__name__] = dispatch_campaign
