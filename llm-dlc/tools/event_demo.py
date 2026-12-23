"""Moved to factory/older/event_demo.py. This file keeps the old name working."""
import sys

from factory.older import event_demo

if __name__ == "__main__":
    sys.exit(event_demo.main())
sys.modules[__name__] = event_demo
