"""Moved to build/commands/case_material.py. This file keeps the old name working."""
import sys

from build.commands import case_material

sys.modules[__name__] = case_material
