"""Open the public live report or compare two scripted editorial rehearsals offline."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here), str(here.parents[2] / "loops")]
    import pelican_runs
    import run_review

    run_review.main(here.parents[2], "pelican-swarm-benchmark", pelican_runs.catalog,
                    pelican_runs.compare, ("cover-only", "cover-and-title"))
