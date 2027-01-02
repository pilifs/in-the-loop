"""Moved to build/orchestration/campaigns/rules/campaign_branches.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns.rules import campaign_branches

sys.modules[__name__] = campaign_branches
