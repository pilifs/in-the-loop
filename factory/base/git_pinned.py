"""Moved to build/libs/git_pinned.py. This file keeps the old name working."""
import sys

from build.libs import git_pinned

sys.modules[__name__] = git_pinned
