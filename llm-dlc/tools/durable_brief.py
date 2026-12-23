"""Moved to factory/briefs/durable_brief.py. This file keeps the old name working."""
import sys

from factory.briefs import durable_brief

sys.modules[__name__] = durable_brief
