"""Moved to build/orchestration/campaigns/campaign_restore.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaign_restore

sys.modules[__name__] = campaign_restore
