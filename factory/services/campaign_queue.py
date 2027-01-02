"""Moved to build/orchestration/campaigns/campaign_queue.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaign_queue

sys.modules[__name__] = campaign_queue
