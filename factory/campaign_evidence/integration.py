"""Moved to build/orchestration/campaigns/campaign_evidence/integration.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.campaign_evidence import integration

sys.modules[__name__] = integration
