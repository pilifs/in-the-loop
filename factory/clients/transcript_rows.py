"""Moved to build/orchestration/clients/transcript_rows.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import transcript_rows

sys.modules[__name__] = transcript_rows
