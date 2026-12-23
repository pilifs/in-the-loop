"""Moved to factory/landing/writer_workspace.py. This file keeps the old name working."""
import sys

from factory.landing import writer_workspace

sys.modules[__name__] = writer_workspace
