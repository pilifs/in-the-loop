#!/usr/bin/env python3
"""Moved to factory/briefs/run_records.py. This file keeps the old name working."""
import sys

from factory.briefs import run_records

if __name__ == "__main__":
    sys.exit(run_records.main(sys.argv[1:]))
sys.modules[__name__] = run_records
