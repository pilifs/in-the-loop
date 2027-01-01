"""Moved to projects/pelican-swarm-benchmark/runs/review.py. This file keeps the old name working."""
from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[3] / "projects/pelican-swarm-benchmark/runs/review.py"),
                   run_name="__main__")
