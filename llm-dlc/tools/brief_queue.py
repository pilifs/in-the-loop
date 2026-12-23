"""Moved to factory/briefs/brief_queue.py. This file keeps the old name working."""
import sys

from factory.briefs import brief_queue

if __name__ == "__main__":
    sys.exit(brief_queue.command())
sys.modules[__name__] = brief_queue
