"""Moved to build/orchestration/queue/preparation_upgrade.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import preparation_upgrade

sys.modules[__name__] = preparation_upgrade
