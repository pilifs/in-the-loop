"""Moved to build/orchestration/campaigns/campaign_return_example.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaign_return_example

sys.modules[__name__] = campaign_return_example
