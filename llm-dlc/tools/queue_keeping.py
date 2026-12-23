"""Moved to factory/briefs/queue_keeping.py. Earlier maintenance services require this path before handover."""
import sys

from factory.briefs import queue_keeping

sys.modules[__name__] = queue_keeping
