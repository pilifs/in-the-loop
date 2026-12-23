"""Moved to factory/landing/writer_ledger.py. This file keeps the old name working."""
import sys

from factory.landing import writer_ledger

sys.modules[__name__] = writer_ledger
