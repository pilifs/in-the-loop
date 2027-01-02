"""Moved to build/orchestration/pairs/selection_fixture.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import selection_fixture

sys.modules[__name__] = selection_fixture
