# Restructure slow tests

Keep a slow test when it catches a meaningful failure that a faster check misses.
Before changing a group, describe that failure and the observable result that would reveal it.
Work by component so a single fix can remove repeated setup from several cases.

## Decisions

| What we find | What to do |
| --- | --- |
| A duplicate or retired expectation | Identify the faster check or the decision that retired the requirement. Remove only the redundant part. |
| A decision hidden behind processes or storage | Read facts once. Give the production rule plain inputs and check its decision and intended effects in process. |
| Useful but expensive preparation | Use a small, deterministic input or a narrow substitute. Reuse immutable bytes and isolate mutable state. |
| An effect only the real dependency can demonstrate | Keep an independently selectable check for the actual effect. Examples include Git ancestry, concurrent writers, subprocess termination and JVM execution. |
| A failure, unstable result or uncertain overlap | Preserve the first failure and head. Resolve the contract before removing coverage. |

Prefer a concrete fixture or a small interface over an unrestricted mock. Keep the decision under
test real. Share the expectations between the mock and real paths, give each a distinct test
identity and make it clear which ran. Preserve existing guard identities on the real checks.
A mock result cannot certify a real effect. Keep the real path available on demand while we
learn how often it adds information. No recurring schedule or change to the quick threshold.

## A and B · Repair the baseline

The [audit repairs](llm-dlc/loops/slow-audit-results.md) cover timing history, JVM startup,
outdated fixtures and action references, concurrent delivery and historical readers.
A fresh job-start history comparison remains open. The recorded ITL decisions agreed.

## C · Reduce repeated setup

| Stream | Fast path | Real path to preserve |
| --- | --- | --- |
| Job reporting and scheduling | Feed submitted dates and job states to production renderers. Use a small history for missing, failed and completed dependencies. | Check the fields through the commands and freeze the source at the first qualifying Git tree, including a merge. |
| Writer staging and recovery | Supply pinned receipts, retained bytes and patches locally. Exercise conflicts, missing inputs, wrong bytes and recovery. | Check the admitted revision, real export and staged model reuse through the writer. |
| Migration rehearsals | Move a tiny package. Check import identity, references that need edits and refusal of unsafe destinations. | Keep the rehearsal on the actual source tree available before a folder move. |
| Pelican review | Give Pact checks small deterministic inputs where they can avoid rebuilding the prior rounds. | Preserve fresh generation, decoding and reopening with the existing offline responder. |

Keep Java class origins, Pairs journal contention and launcher kill checks on their real
boundaries. Treat the two fixture modes as one delivery per stream. Compare outcomes, count
external calls or setup work avoided and record first-attempt timings with fixture costs.
Compare like scopes and report host or workload differences. Parallel test durations overlap.

## D and E · Follow the evidence

Next, examine review and queue transitions, writer publication, runtime controls and campaign
integration. Start with costly groups that repeatedly prepare the same state. Then review the
remaining older tests in descending order of recurring cost. Prioritize checks linked to previous
defects. Keep uncertain cases until a controlled comparison settles them.

## Stopping point

For each stream, record what the fast path covers, what still needs a real dependency and how
to select each. Verify a real counterexample or an independent negative control. Follow the
[replacement procedure](lib/README.md#replace-a-test-by-a-replay) when retiring tests. Keep the
[test register](lib/README.md#writing-a-test), guard links and replay explanations current.
Run focused checks and one final quick series per delivery. The user decides when to compare
the full slower suite on the integrated line.
