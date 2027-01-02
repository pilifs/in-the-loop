"""Moved to build/orchestration/campaigns/campaign_evidence/audit.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.campaign_evidence import audit

sys.modules[__name__] = audit
