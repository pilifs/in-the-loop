"""Moved to factory/older/evidence_demo.py. This file keeps the old name working."""
import sys

from factory.older import evidence_demo

if __name__ == "__main__":
    sys.exit(evidence_demo.main())
sys.modules[__name__] = evidence_demo
