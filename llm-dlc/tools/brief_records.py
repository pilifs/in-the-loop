"""Moved to factory/briefs/brief_records.py. This file keeps the old name working."""
import sys

from factory.briefs import brief_records

if __name__ == "__main__":
    sys.exit(brief_records.main())
sys.modules[__name__] = brief_records
