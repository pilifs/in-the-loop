"""Moved to build/landing/service/checkpoint_scripts.py. This file keeps the old name working."""
import sys

from build.landing.service import checkpoint_scripts

sys.modules[__name__] = checkpoint_scripts
