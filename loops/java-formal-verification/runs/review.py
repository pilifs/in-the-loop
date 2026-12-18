"""Review Java reports, attributed phase runs and the two proof sweeps locally."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here), str(here.parents[1])]
    import java_runs
    import run_review
    import sweeps

    run_review.main(here.parents[2], java_runs.LOOP, java_runs.catalog,
                    java_runs.compare, (sweeps.EARLIER, sweeps.FOLLOWUP))
