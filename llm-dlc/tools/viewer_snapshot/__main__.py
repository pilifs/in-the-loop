"""python3 llm-dlc/tools/viewer_snapshot COMMAND --out DIRECTORY"""
from pathlib import Path
import sys

folder = Path(__file__).resolve().parents[1]
if folder.parts[-3:] == ("build", "publication", "viewer"):
    folder = folder.parents[2] / "llm-dlc/tools"
sys.path.insert(0, str(folder))

from viewer_snapshot.snapshot_command import main

if __name__ == "__main__":
    raise SystemExit(main())
