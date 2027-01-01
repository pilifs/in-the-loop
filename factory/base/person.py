"""Moved to build/libs/person.py. This file keeps the old name working."""
import sys

from build.libs import person

sys.modules[__name__] = person
