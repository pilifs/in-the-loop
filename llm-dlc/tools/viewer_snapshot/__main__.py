"""python3 llm-dlc/tools/viewer_snapshot COMMAND --out DIRECTORY"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from viewer_snapshot.snapshot_command import main

if __name__ == "__main__":
    raise SystemExit(main())
