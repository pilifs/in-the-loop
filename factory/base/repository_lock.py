"""Moved to build/libs/repository_lock.py. This file keeps the old name working."""
import sys

from build.libs import repository_lock

sys.modules[__name__] = repository_lock
