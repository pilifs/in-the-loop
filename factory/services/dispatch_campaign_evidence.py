"""Moved to build/orchestration/campaigns/dispatch_campaign_evidence.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import dispatch_campaign_evidence

sys.modules[__name__] = dispatch_campaign_evidence
