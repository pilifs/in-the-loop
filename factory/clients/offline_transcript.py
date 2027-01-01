"""Moved to build/orchestration/clients/offline_transcript.py. This file keeps the old name working."""
import sys

from build.orchestration.clients import offline_transcript

sys.modules[__name__] = offline_transcript
