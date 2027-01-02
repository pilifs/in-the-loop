"""Moved to build/orchestration/pairs/rules/pair_mailbox.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import pair_mailbox

sys.modules[__name__] = pair_mailbox
