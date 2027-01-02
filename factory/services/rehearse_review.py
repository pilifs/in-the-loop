"""Moved to build/commands/rehearse_review.py. This file keeps the old name working."""
import sys

from build.commands import rehearse_review

sys.modules[__name__] = rehearse_review
