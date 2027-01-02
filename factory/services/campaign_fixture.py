"""Moved to build/orchestration/campaigns/campaign_fixture.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaign_fixture

sys.modules[__name__] = campaign_fixture
