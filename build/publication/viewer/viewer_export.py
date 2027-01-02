#!/usr/bin/env python3
"""CLI wrapper for continuous factory export (build/publication/viewer/viewer_export/)."""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from build.publication.viewer.viewer_export.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
