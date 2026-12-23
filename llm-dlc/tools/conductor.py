#!/usr/bin/env python3
"""Moved to factory/briefs/conductor.py. This file keeps the old name working."""
import sys

from factory.briefs import conductor

if __name__ == "__main__":
    sys.exit(conductor.main(sys.argv[1:]))
sys.modules[__name__] = conductor
