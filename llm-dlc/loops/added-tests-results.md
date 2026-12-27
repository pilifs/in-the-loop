# What did the second quick run add?

Round ink-q131, 27 December 2026. `python3 factory test added FIRST SECOND` compares the Python tests that two saved runs exercised.
[How to read the answer](../../lib/README.md#recover-from-a-failed-check)

## Why

Two quick runs of one change can draw different tests at equal totals. A reviewer's run once drew
[a test that the worker's run had left out](../regressions/esc-7a3f4bbccf804822845717b959d8138c.json), and it failed.
`test failures` can't show that, since it only follows failures of the first run. It stays as it was and still opens later
attempts only for files with a first failure.

## Worked comparison

The real runner ran two made-up test files twice. Each run left out one test of the first file. Both say three tests exercised.

| Test | First run, `clean-pass` | Second run, `verified-retry` | Answer |
|---|---|---|---|
| `test_resubmits` | case absent | failed, passed on retry | new failure, only the second run exercised it |
| `test_resolves` | passed | case absent | only first |
| `test_pins`, `test_holds` | passed | passed | both |
| `test_moves` | skipped | skipped | skipped or absent in both |

By hand this takes both receipts and their five attempts, a comparison of the names file by file, and a look at whether each
missing name means a left-out test or a lost record. Two runs with the same selection add nothing.

## What never counts as added

- A test whose other side is missing, unreadable, contradictory or part of an unfinished run. It is `open`, and its failure is only maybe new.
- A skipped test, or one that was planned and got no result.
- A test because one of the same name ran in another file. That one is a test of its own, so it can be an addition itself.

Results that an attempt recorded before it was cut off do count. Changed tiers and trees are shown and don't change the groups.

## How it was checked

- Eight new tests on made-up receipts. They swap a test at equal totals, let the new one fail and pass on retry, and cover a namesake, a skip,
  a sibling's retry, changed inputs, many kinds of gaps, summaries that name a failure alone or against
  the attempt, and the files that are opened.
- The six tests of `test failures` pass unchanged. One of them counts what it reads.
- Deliberate faults are all noticed.

Rust tests and saved replays are outside the comparison, and the answer names them if a run had any.
