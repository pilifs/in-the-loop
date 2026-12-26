# Journal attribution and backup history

## First observation

[The original finding](../../verification/findings.md#vf-154-itl-why-and-the-backup-miss-some-of-what-the-shared-history-knows) records four separate observations on 24 December 2026. The first report was committed at `9955ddafef6f`, merged at `b0d37317bce7` and numbered at `a5c82edb0565`. It already describes the four failures. Closing the finding later did not establish when they were discovered. The original submitting sessions are unknown.

The reader checks used installed revision `61bfa4b848a5`. This is the 23 December integration of `019e13e8e403`, which combined the reviewed turn lookup with the backup from `969de5f65482`. The merged reader and backup both predate the report. The exact Python checkout used for the initial backup experiment is unknown. The presence-only comparison is in the merged source and in the parent of the first report. The later count-only version in `6434719c4712` reached the line at `a4dc4e1f36a0` after the report. It is a second observation of the same missing prefix check.

The revision comparisons below used only made-up repositories and journals. The test round starts at `a9502fa5cfe7`. No production code, installed service or VF disposition changes.

## Committing turn

VF-154/3. The first lookup originally named an interrupted turn with four calls. The [current guard](../../engine/cli/tests/agents.rs) also failed on the direct parent of the repair, `1244d48c3109`. It found a null call count where the exact committing turn required one. The timing hint can disappear when the Git second changes. Neither answer identifies the committing call. The first historical build omitted a test module and ran no case. The isolated build included the current test sources and their fixture declaration.

The reader changed in `225746ee2c6d`, joined the backup work in `a99cc0454de4` and reached the writer at `cd565e9bed0e` on 25 December. The guard now creates two disposable repositories. In each, two linked checkouts reuse a session and tool ID. The order of the two histories reverses. The receipt identifies one turn from either checkout. Without a receipt a unique active turn is a hint, and two plausible turns leave ownership unresolved. Later activity and a merge cannot move the recorded cutoff.

## Backup prefix

VF-154/4. In a bounded reconstruction the historical `shrunk` functions from `61bfa4b848a5` and `6434719c4712` accepted all three histories following `abc`. The inputs were `abcd`, `abx` and `abxyz`. They used the same invented frames, current archive helpers and 86-byte blocks. Both the fix at `8f3a94725f56` and the current function accepted only the append. The fix reached the writer at `6866c0116807` on 25 December, before the turn lookup.

The [existing replacement fixture](../../factory/test_backup.py) also checks the actual choice of archive. After saving `abc` and accepting `abcd`, change only the fourth entry or change it and append another. The reference digest spans the packed and growing files at bytes 430 and 602 in successive comparisons. Both destinations must retain the exact `abcd` archive, and both replacements must be marked as problems. A check against the original `abc` alone would miss both.
