# A new job never takes the file of another one

Round ink-12, 27 December 2026. The defect was recorded in [the review of the job queue's guards](escape-k-results.md#two-more-defects-only-recorded).

## What went wrong

A new job is named after the second and the first 40 characters of its title. Two commands wrote a job under such a name without looking
whether it was taken:

- **`resubmit`** refused a taken name only for a row of a batch. Any other job replaced the one that was there, and the command said that
  it wrote a job. If the first new job belonged to a row, the batch still named it as the row's job, though the file held another one.
  [esc-b53e581f89734bd5be5160aa37231cc0](../regressions/esc-b53e581f89734bd5be5160aa37231cc0.json)
- **`resolve`** did the same with the jobs that it writes for readiness requests. Two commands that answer one request at the same time
  give their jobs the same name. in-r showed that an ordinary job with such a title was lost too, and that `--dry-run` promised the
  job. [esc-03c6c817a5aa47cd9826945ac1eac90f](../regressions/esc-03c6c817a5aa47cd9826945ac1eac90f.json)

`submit` is the only other command that uses `new_id` of [`jobs/pipeline.py`](../../jobs/pipeline.py). It adds a digest of the work to
the name and refuses a file that says something else. The functions of that name in `artifacts.py` and `executions.py` add random
characters.

## What changed

Both commands now look under the lock that `submit` already took, over both folder layouts. If the name is taken, nothing is written, not
even a lost request that the job would have brought along. `resubmit` ends with the taken name and says to try again in the next second.
`resolve` lists the request as skipped with the same reason and goes on with the others, and its preview says so too.

A script that submits several jobs with one title again now has to repeat the refused ones.

## How it was checked

- Three new quick tests fail on `9580aaa65675` and pass with the repair. They use jobs, rows of a batch and resolution jobs in every pair, and
  another command that writes while this one waits for the lock.
- Fourteen deliberate faults are all noticed.
- Eight processes submitted eight made-up jobs with one title again at the same time, in a throwaway repository. With the old code all eight said
  that they wrote a job, and seven of the jobs were gone. With the repair one job was written and seven commands were refused. Repeated
  second by second, all eight got their own job.
- Six `resolve` commands answered one request at the same time. With the old code three said that they wrote the job, and one file was there.
  With the repair one said so.

One older test ran `resolve` six times within a second and relied on the replacement. It now clears the jobs between its rounds.

The slower tests haven't run on this revision.

## What stays open

- The look covers one checkout. Two workspaces can still give two jobs the same name, and that only shows when their lines meet.
- Two `resolve` commands that start together but write in different seconds still write two jobs for one request. Nothing is lost.
- Two `submit` commands for the same work in the same second, one of them with `VERIFY_LAYOUT=flat`, can write one name into both layouts.
  in-r reproduced it. Both files stay, and `validate` names them.
