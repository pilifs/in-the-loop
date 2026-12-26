# A collection goes on after its own removal

Round collect-2, 26 December 2026. It follows [collect-1](collect-1-stuck-collection-results.md).

## Git still lists files that are gone

If a held result lies in the checkout, the next collect first takes out every result that no commit has yet, and then writes the others
again. In between it checks that nobody left a result index uncommitted. The queue's watcher saw this at 18:12 UTC: all 34 results came
out cleanly, and the check stopped the same run with “an uncommitted result index needs inspection before collection”. A minute later it
was gone.

We reproduced it with made-up results and the real jj, INK and in-r each on their own. The check asked `git status`. jj lists every new
file in Git's index as soon as it has seen it. Once such a file is gone, Git calls it deleted, until jj looks again. So a new day's index
counted as uncommitted right after its removal.

Nobody recorded what Git listed at 18:12, so this is the likely cause there and not a proven one. It fits: the line's tip was
`d6b2b7b81b0c`, which had no index of 26 December yet, and a look of jj explains why it passed. Which commit the run itself was on is
unknown. The code of the check was the same from then until the repair.

The same cause stops two more runs, both reproduced:

- **The held job isn't among the chosen ones.** Its removed receipt stops the run, with “unrelated uncommitted receipt would enter the
  shared result index”.
- **A removal was cut off after the index was gone.** The next look can't finish it, with “an index has changed since collection”.

## What changed

`uncommitted_results()` in [`jobs/pipeline.py`](../../jobs/pipeline.py) leaves out a file that jj has listed and that neither the commit
nor the checkout has. It asks the commit itself, and only when a listed file is missing. Git's newer status format is no help here: it
says of such a file that the commit has it. All three runs go on now.

What somebody really left still stops the collection: a new index, whether jj has seen it or not, an edited one, one that the commit has
and the checkout has lost, one that was staged and then deleted, and another job's receipt.

## How it was checked

- The three tests of a whole run fail on `35a039f0d151`, each with its own message from above, and pass with the repair. Git is a
  stand-in there. A fourth test asks the real Git about each case.
- Ten deliberate faults are all noticed.
- Three made-up jobs went through the real `submit`, `run` and the keeper's `collect` in a throwaway repository with the real jj. The old
  code took everything out and then stopped with the reported message, and another look of jj cleared it. The repaired code goes on.

The slower tests haven't run on this revision.
