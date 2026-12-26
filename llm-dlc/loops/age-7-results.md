# Journal attribution and backup history

## First observation

[The original finding](../../verification/findings.md#vf-154-itl-why-and-the-backup-miss-some-of-what-the-shared-history-knows) records four separate observations on 24 December 2026. The first report was committed at `9955ddafef6f`, merged at `b0d37317bce7` and numbered at `a5c82edb0565`. It already describes the four failures. Closing the finding later did not establish when they were discovered. The original submitting sessions are unknown.

The reader checks used installed revision `61bfa4b848a5`. This is the 23 December integration of `019e13e8e403`, which combined the reviewed turn lookup with the backup from `969de5f65482`. The merged reader and backup both predate the report. The exact Python checkout used for the initial backup experiment is unknown. The presence-only comparison is in the merged source and in the parent of the first report. The later count-only version in `6434719c4712` reached the line at `a4dc4e1f36a0` after the report. It is a second observation of the same missing prefix check.

The shared landing and queued call lookups were in submitted revision `7d7f7b3682d7`, merged at `6f9a7c2a5a77` on 23 December. Both `report.rs` and `shared.rs` are unchanged between that submission and the installed reader. The turn lookup, backup comparison, Git fallback and queue lookup each have a separate cause and control. The four observations therefore count independently. The initial report also reproduced the first three observations on a build of `d8067176704f` plus review edits. The exact build is unknown. It reports no separate reader trial on `6434719c4712`. The later reproduction of points 1 and 2 on `471939673256` is dated 25 December. These are additional sightings. The comparisons made here are test evidence.

Both tests for points 1 and 2 passed on `f885426614c7` with the fixtures shipped in that revision. Their expanded controls first appeared at `f3771e5d6f59`. The revision comparisons below used only made-up repositories and journals. The test round starts at `a9502fa5cfe7`. No production code, installed service or VF disposition changes.

## Committing turn

VF-154/3. The first lookup originally named an interrupted turn with four calls. The [current guard](../../engine/cli/tests/agents.rs) also failed on the direct parent of the repair, `1244d48c3109`. It found a null call count where the exact committing turn required one. The timing hint can disappear when the Git second changes. Neither answer identifies the committing call. The first historical build omitted a test module and ran no case. The isolated build included the current test sources and their fixture declaration.

The reader changed in `225746ee2c6d`, joined the backup work in `a99cc0454de4` and reached the writer at `cd565e9bed0e` on 25 December. For that fix the isolated comparison stopped after checking the caller receipt. It passed from both checkouts in both orders. Later versions added the v2 tools report and the unresolved tie check.

The guard now creates two disposable repositories. In each, two linked checkouts reuse a session and tool ID. The order of the two histories reverses. The receipt identifies one turn from either checkout. Without a receipt a unique active turn is a hint, and two plausible turns leave ownership unresolved. Later activity and a merge cannot move the recorded cutoff.

## Backup prefix

VF-154/4. In a bounded reconstruction the historical `shrunk` functions from `61bfa4b848a5` and `6434719c4712` accepted all three histories following `abc`. The inputs were `abcd`, `abx` and `abxyz`. They used the same invented frames, current archive helpers and 86-byte blocks. Both the fix at `8f3a94725f56` and the current function accepted only the append. The fix reached the writer at `6866c0116807` on 25 December, before the turn lookup.

The [existing replacement fixture](../../factory/test_backup.py) also checks the actual choice of archive. After saving `abc` and accepting `abcd`, change only the fourth entry or change it and append another. The reference digest spans the packed and growing files at bytes 430 and 602 in successive comparisons. Both destinations must retain the exact `abcd` archive, and both replacements must be marked as problems. A check against the original `abc` alone would miss both.

## Shared landing

VF-154/1. A full ID named in the shared landing was absent from Git and local history. The [reader test](../../engine/cli/tests/work.rs) on `471939673256` stopped with unavailable Git history where it expected success. The repair at `f885426614c7` on 25 December returned the preparation and landing. The Git field must exist and be null. A gap must name that commit, Git and the missing object. An unrelated full ID and an abbreviation still fail.

The expanded test on that first repair passed those checks and then failed the later control for a damaged local detail. It masked the storage error with the Git error. The reviewed revision `f3771e5d6f59` passed the complete test, including the damaged detail. It reached the writer at `a4b024602566` on 25 December together with the pending call repair.

## Pending call

VF-154/2. The [linked checkout test](../../engine/cli/tests/agents.rs) failed first on `471939673256` when a hook in a different repository used the same IDs. The reader offered that unrelated call for inspection. Removing only the two foreign hook inputs in a disposable copy of the test exposed the original failure. The unchanged historical reader said that none of the journals had the call while it waited in the linked checkout.

The repair at `f885426614c7` added remote queue lookup. With a preceding service event naming the same agent, the expanded check still found a missing-call warning. The reviewed revision `f3771e5d6f59` passed with both controls present. The foreign event leaves one unresolved call without a journal. Its state becomes pending only in the producer’s queue. Two reads from the sibling leave that queue byte-identical. After the producer’s stop hook the same call ID is recorded once in that producer’s journal. The saved pending answer remains unchanged.
