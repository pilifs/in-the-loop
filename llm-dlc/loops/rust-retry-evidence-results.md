# A guard says when a Rust test passed only on retry

Round ink-q134, 27 December 2026. It repairs [esc-cbca58481e7f458e966d502bf2ffe357](../regressions/esc-cbca58481e7f458e966d502bf2ffe357.json).

## What went wrong

`factory test guards` and `factory test compare` read a run's receipt and say what became of each guard. For a Rust test that failed and
passed when repeated they should say `retry-only`. Two answers were wrong:

- **A real recovery was `incomplete`.** The Rust harness repeats each failed case alone and saves no plan for that. The reader wanted a
  plan for every attempt that passed.
- **A retry with a plan was `retry-only` without its first failure.** This needs a damaged or contradictory receipt. The reader only asked
  whether the first attempt had passed, not whether it had failed.

Neither ever counted as `matched`. No misjudged real run is known, and no real receipt was read.

## What changed

Only the reader, [`guard_evidence.py`](../../lib/tools/guard_evidence.py). It takes what the harness does save about a retry. `retry-only`
now needs all of this:

- one complete first attempt with its plan, in which the case failed, and which ended with 101 after a failed assertion. If its command
  names cases, they are those of the plan
- one retry with number 2 for this case. A second record that names the case makes it `ambiguous`, also if it has no result
- the same profile and folder, and the command of the first attempt with `--exact` and this case alone
- a clean end with this case alone, and in both attempts counts and an end that fit the results

Whatever is missing or contradicts that stays unresolved. For Python the saved plan still counts, and the first failure is needed as well.
What `matched` needs is the same as before. So are the harness, its retries and the receipts.

The receipt has the path of the executable, not its content. The reader can tell that a retry used the same path, no more.

## Before and after

The real harness and receipt writer recorded made-up runs of one test binary with three guards. Only the processes were stand-ins. Both
commands gave the same answers.

| Run | Harness | Before | After |
|---|---|---|---|
| All pass at first | `clean-pass` | matched · matched · matched | the same |
| A and B fail, both pass again | `verified-retry`, A and B | incomplete · incomplete · incomplete | **retry-only · retry-only** · incomplete |
| A and B fail, only B passes again | `failed/incomplete`, B | mismatch · incomplete · incomplete | mismatch · **retry-only** · incomplete |
| The same, the retry of A is killed | `failed/incomplete`, B | mismatch · incomplete · incomplete | mismatch · **retry-only** · incomplete |

C passes in a binary that failed, which proves nothing by itself. These receipts were edited afterwards, from the run in which both pass again:

| Edited | Before | After |
|---|---|---|
| No first attempt, a plan on the retry of A | **retry-only** · incomplete | incomplete · incomplete |
| Another executable and a plan for A | **retry-only** · incomplete | incomplete · retry-only |
| Another profile and a plan for A | **retry-only** · incomplete | incomplete · retry-only |
| The retry of A twice | ambiguous · incomplete | ambiguous · retry-only |

## How it was checked

- One new test compares the reader with the classification of the harness, one goes through edited receipts. Both fail on `036075e72624`.
- Deliberate faults in the reader are all noticed.

## Found, not repaired

The Python runner repeats all failed cases of a file in one process. If one of them passes and another fails again, the runner counts the
first as recovered and the reader says `incomplete`. That is on the safe side. [esc-590ebfaf4cff4d2eb908a9bb67d65daa](../regressions/esc-590ebfaf4cff4d2eb908a9bb67d65daa.json)
