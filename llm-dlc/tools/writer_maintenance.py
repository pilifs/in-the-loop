"""Moved to factory/landing/writer_maintenance.py. Earlier maintenance services require this path before handover."""
import sys

from factory.landing import writer_maintenance

sys.modules[__name__] = writer_maintenance
