## What I set out to do, the approach I took, and what worked

X4, Resilience4j #2506: caller histories on both original bulkhead archives, and the stretch claim (X4.6, with its
mutant control X4.7) given to the frozen library as it is. One leg, one plan revision, one job: 20 of 20 observations
as registered, X4.6 open at its first stop. Numbers: `evidence-notes.md`, `first-attempt.json`.

- Every predicted line was written from the source before anything ran (a Python mirror of the caller's line
  grammar), with the frozen summary kept as each line's head. The first harness run then matched all of them.
- Gates are breakpoints at method entries (`tryGrant`, `CompletableFuture.cancel`, `completeExceptionally`), armed
  for one actor and one hit. `thisObject()` says which request, with no bytecode index and no local-variable table.
- The mutant is compiled by the caller, in its own JVM, from the fix's pinned source kept as a fixture (held to its
  git blob id), with an unchanged recompilation as a control. Digests were stable between my probe and the job.
- Reading the sibling paths of the drain gave seven more claims, registered in the same revision as the first job.

## Major snags

- **The frozen plan named a numbered target nobody wrote** (`route.kind: numbered-target`, asset `target/`, a task
  name on every claim). Solved in revision 1: a public comparison under `public/`, as the round's other cases have,
  with the reason in its `why`. 20 minutes. Search `numbered-target`; commit `xuxqswmowokq`.
- **The publisher has no word for a side on which the entry does not exist.** An unmeasured parent side comes out
  "open: prepare and run the registered claim". Half solved: the job reads the parent archive and writes each such
  claim a parent row that says the entry is absent. The review's head still says "nothing says yet what the other
  revision does". 15 minutes. Search `parent_rows`, `one-side`.
- **A second row for a claim that already has a finite one is refused** ("successful attempts disagree"), so X4.7's
  route-level half is carried by X4.6's open row. Read in `project_review.py` before the job; no cost.
- **W1's timeout task sits behind a JDK wrapper** (`Executors.newSingleThreadScheduledExecutor`). Solved: the second
  JVM is started with `--add-opens java.base/java.util.concurrent=ALL-UNNAMED` and the fixture takes the earlier of
  the two queued tasks. 20 minutes. Search `firstScheduled`.
- **`classpath.py lay` wants the receipt's bundle**, `~/.cache/in-the-loop/readiness/bundles/RECEIPT_KEY`, not the
  work folder's `view-1`. 5 minutes. Search `lay exit`.

## What to reuse

- `public/caller/GatedHandoff.java`: `Session` (one hook method for ordinary stops, one-shot entry gates, private
  reads at a gate), `scheduled`, and `compiled`/`subjects` for a diagnostic class built from a source fixture.
- `public/caller/PermitHistories.java`: `Run`, a trail of `step[snapshot]` checkpoints under a summary head.
- `public/adapter/permit_handoff_coverage.py`: several actors' paths, registered steps in execution order (`walk`).
- `public/adapter/review_permit_handoff.py`: `parent_rows`, for claims registered on one side only.

## What I would tell the next fork, and open questions

- Read the frozen plan's `route` before anything else, and a question's `omit` for a side a history cannot run on.
- Nothing under `public/`, `plan.json` or `comparison.json` may change between `project-job` and the result. Notes
  and the story are outside the work key; publish once more after the notes are final, so the review binds them.
- Open: whether X4 owes the strict checker's own stop (unwind 32, array bound 96), which no case of this round ran;
  whether the holder's first registered step or the entry's first instruction is the stop to rank.
