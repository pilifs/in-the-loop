"""Moved to build/orchestration/campaigns/campaign_admission.py. This file keeps the old name working."""
import sys

from build.orchestration.campaigns import campaign_admission

sys.modules[__name__] = campaign_admission
