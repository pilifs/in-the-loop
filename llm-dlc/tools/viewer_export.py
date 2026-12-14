#!/usr/bin/env python3
"""CLI wrapper for continuous factory export (llm-dlc/tools/viewer_export/)."""

import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from viewer_export.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
