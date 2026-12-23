"""Moved to factory/services/rehearse_keeper.py. This file keeps the old name working."""
import sys

from factory.services import rehearse_keeper

if __name__ == "__main__":
    sys.exit(rehearse_keeper.main())
sys.modules[__name__] = rehearse_keeper
