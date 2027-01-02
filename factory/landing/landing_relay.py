"""Moved to build/landing/landing_relay.py. This file keeps the old name working."""
import sys

from build.landing import landing_relay

sys.modules[__name__] = landing_relay
