"""Start the same command runner as python3 build."""
import sys
from pathlib import Path

sys.path[0] = str(Path(__file__).resolve().parents[1])

from build.__main__ import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
