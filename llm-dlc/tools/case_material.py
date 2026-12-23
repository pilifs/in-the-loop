"""Moved to factory/older/case_material.py. This file keeps the old name working."""
import sys

from factory.older import case_material

if __name__ == "__main__":
    sys.exit(case_material.main())
sys.modules[__name__] = case_material
