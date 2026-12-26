# A collection goes on after its own removal

Round collect-2, 26 December 2026. It follows [collect-1](collect-1-stuck-collection-results.md).

## Git still lists files that are gone

If a held result lies in the checkout, the next collect first takes out every result that no commit has yet, and then writes the others
again. In between it checks that nobody left a result index uncommitted. At 18:12 UTC all 34 results came out cleanly, and this check
stopped the same run with “an uncommitted result index needs inspection before collection”. A minute later it was gone.

The check asked `git status`. jj lists every new file in Git's index as soon as it has seen it. Once such a file is gone, Git calls it
deleted, until jj looks again. So the index of 26 December, which no commit had yet, counted as uncommitted right after its removal.

The same cause has a second face. If the held job isn't among the chosen ones, its removed receipt stops the run, with “unrelated
uncommitted receipt would enter the shared result index”.

## What changed

`uncommitted_results()` in [`jobs/pipeline.py`](../../jobs/pipeline.py) leaves out a file that neither the commit nor the checkout has.
It asks the commit itself, and only when a listed file is missing. Git's newer status format is no help here: it says of such a file that
the commit has it.

The removal uses the same function. If one is cut off after the index is gone, the next look can now finish it without waiting for jj.

What somebody really left still stops the collection: a new index, whether jj has seen it or not, an edited one, one that the commit has
and the checkout has lost, and another job's receipt.

## How it was checked

- The two tests of a whole collect fail on `35a039f0d151`, each with its own message from above, and pass with the repair. Git is a
  stand-in there. A third test asks the real Git about each case.
- Nine deliberate faults are all noticed.
- Three made-up jobs went through the real `submit`, `run` and the keeper's `collect` in a throwaway repository with the real jj. The old
  code took everything out and then stopped with the reported message, and another look of jj cleared it. The repaired code goes on.

The slower tests haven't run on this revision.
