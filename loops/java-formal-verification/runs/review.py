"""Review Java reports, attributed phase runs and the two proof sweeps locally."""
from functools import partial
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here), str(here.parents[1])]
    import java_runs
    import queue_reader
    import run_review
    import sweeps

    run_review.main(here.parents[2], java_runs.LOOP, partial(java_runs.catalog, queue=queue_reader.history),
                    partial(java_runs.compare, queue=queue_reader.history), (sweeps.EARLIER, sweeps.FOLLOWUP))
