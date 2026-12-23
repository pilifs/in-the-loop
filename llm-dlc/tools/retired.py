#!/usr/bin/env python3
"""Moved to factory/older/retired.py. This file keeps the old name working."""
import sys

from factory.older import retired

if __name__ == "__main__":
    sys.exit(retired.main())
sys.modules[__name__] = retired
