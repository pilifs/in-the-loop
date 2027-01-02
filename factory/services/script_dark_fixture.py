"""Moved to build/observability/script_dark_fixture.py. This file keeps the old name working."""
import sys

from build.observability import script_dark_fixture

sys.modules[__name__] = script_dark_fixture
