"""Moved to factory/briefs/single_run.py. This file keeps the old name working."""
import sys

from factory.briefs import single_run

if __name__ == "__main__":
    sys.exit(single_run.main())
sys.modules[__name__] = single_run
