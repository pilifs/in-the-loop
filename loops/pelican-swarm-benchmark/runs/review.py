"""Keep the original command for links and saved instructions."""
from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[3] / "projects/pelican-swarm-benchmark/runs/review.py"),
                   run_name="__main__")
