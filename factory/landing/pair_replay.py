"""Moved to build/landing/pair_replay.py. This file keeps the old name working."""
import sys

from build.landing import pair_replay

sys.modules[__name__] = pair_replay
