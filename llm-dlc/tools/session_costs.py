"""Moved to factory/briefs/session_costs.py. This file keeps the old name working."""
import sys

from factory.briefs import session_costs

if __name__ == "__main__":
    sys.exit(session_costs.main())
sys.modules[__name__] = session_costs
