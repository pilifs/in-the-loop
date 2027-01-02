"""Moved to build/orchestration/campaigns/campaign_trials.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaign_trials

sys.modules[__name__] = campaign_trials
