"""Moved to build/landing/service/claim_review.py. This file keeps the old name working."""
import sys

from build.landing.service import claim_review

sys.modules[__name__] = claim_review
