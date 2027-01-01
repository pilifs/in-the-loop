"""Moved to build/orchestration/queue/writer_attention.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import writer_attention

sys.modules[__name__] = writer_attention
