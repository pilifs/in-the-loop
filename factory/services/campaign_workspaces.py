"""Moved to build/orchestration/campaigns/campaign_workspaces.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaign_workspaces

sys.modules[__name__] = campaign_workspaces
