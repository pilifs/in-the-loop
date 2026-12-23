"""Moved to factory/briefs/tool_time.py. This file keeps the old name working."""
import sys

from factory.briefs import tool_time

if __name__ == "__main__":
    sys.exit(tool_time.main())
sys.modules[__name__] = tool_time
