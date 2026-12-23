"""Moved to factory/briefs/queue_history.py. This file keeps the old name working."""
import sys

from factory.briefs import queue_history

if __name__ == "__main__":
    sys.exit(queue_history.main())
sys.modules[__name__] = queue_history
