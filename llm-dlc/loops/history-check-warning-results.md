# A check of all histories keeps its warning

Round ink-q82, 27 December 2026. The Product Advisor asked for it after reading the code (Q82).

## A warning that nobody saw

An `itl` history has its records and, beside them, files for faster lookups. Those follow from the records and can be made again at any
time. `itl history check` reads the records and compares these files with them. If only the files are wrong, it succeeds and says so on
a second line.

`itl history check --all` printed the first line for each history and dropped the second. With made-up histories it said “Everything is
there and unchanged” in the row of one whose lookup files were wrong. Checking had already set them aside, so a check of that
history alone, right afterwards, had nothing to report either. Both came with `98f67a497e8d` on 24 December.
[esc-d8b0f5b53bf54b27966d30a4992e587e](../regressions/esc-d8b0f5b53bf54b27966d30a4992e587e.json)

## What changed

- **The row** has both now: `1a2b3c4d · The recorded data is there and unchanged: 3 records in 2 groups, 2 payloads, 0 compressed parts ·
  Only the files for faster lookups were wrong. itl tried to set them aside, so that a later command makes them again`.
- **“Everything is there and unchanged”** stands only where nothing was wrong, also in a check of one history.
- **The sentence** no longer promises the repair. `itl` removes one small file that the others depend on. If that fails, each later check
  warns again. Not every command makes the files again: `itl history --json` doesn't, as in-r showed.
- **The help and the [guide](../../engine/cli/README.md#compress-what-is-old)** said that a check fails “if anything is missing or changed”.
  They now say that it looks for damage and missing parts, and that it can't tell what was never recorded, who recorded it, or whether
  somebody rewrote the history.

For sound histories the words stay as they were, since the assignment asks for that. They promise a little more than the help does.

## How it was checked

- The test of the warning fails on `b179311b833a`: the row there ends after the records. It uses one set of made-up histories for the
  single check and another for `--all`.
- Two more tests hold what has to stay. Missing lookup files and those in a copy are no fault. Damaged records fail with exit 2 for one
  history and 1 for all of them, and the rows of the others stay readable.
- The old and the new program ran on equal copies of five made-up histories, one of them compressed. Only the outputs with the
  warning differ. Rows of sound histories, errors, exit codes, JSON, `itl history --all` and `pack --all` are the same.
- Nine deliberate faults are all noticed.

## Found, not repaired

- **A check can blame sound records.** in-r and INK found this independently. If the lookup files are whole but belong to another
  history, the check can stop with “damaged journal: invalid frame length” and exit 2, though the records are sound. It then leaves the
  files where they are, and only the next write clears it. Questions such as `itl show` still get their answer. The fault is in the code
  that verifies a history, which this round leaves alone. [Round ink-13](history-check-sound-records-results.md) repaired it.
  [esc-88ea0e86d0174e28a1a0aac997984c0d](../regressions/esc-88ea0e86d0174e28a1a0aac997984c0d.json)
- **`itl history --all`** drops the second line of its rows too. That line says how much `itl history pack --free` would remove.
