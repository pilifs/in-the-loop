# Four job queue corrections

25 December 2026 · Round set-3 · Starting revision `0948b716276f`

All four cases reproduced with invented inputs in temporary folders. These changes affect the
[job runner](../../jobs/pipeline.py). Keep automatic cleanup off. No queue or run-loop action is needed
to enable the corrections after the runner's normal code handover.

| Case | Before | Check after the change |
|---|---|---|
| [Storage plan](../../jobs/test_storage.py) | A second allocation could not take the writer lock during owner checks or either filesystem walk. | The allocation finished at all three points. The plan kept its original rows and recorded one event. Release and purge still check the current generation and holds under lock. |
| [Dry runs](../../jobs/test_job_attempt_events.py) | A resolver said it wrote a file and requested a commit. A two-row manifest reported two writes. Neither created a job. | Both previews say what they would write and return `dryRun: true`. The keeper can still read `written` and `skipped`. |
| [Collection](../../jobs/test_view.py) | An interrupted write left three bytes in the checkout. A retry treated them as a local edit. | The old file survived and the retry installed the whole output with mode 0751. A local link stays intact as a conflict. A hard kill can leave an ignored temporary file beside the destination. |
| [Admission](../../jobs/test_disk_admission.py) | An older resume removed a second stop with the same timestamp and nudged the runner. | Both commands lock the same sidecar. A replacement during the read survives and the stale resume sends no nudge. A malformed mark can still be cleared explicitly. |

## Stop reason encoding

The [first review](../regressions/esc-564b3b140dbf4032b4ef85a71d441736.json) found a stop that failed
with a non-UTF-8 argument. On `ae1d5418ba54`, an ordinary reason survived but a filesystem byte
raised `UnicodeEncodeError` before the stop was in place. Keeping the original JSON escaping
restored both cases. The regression test checks the mark and the reason returned by resume.

## What remains in VF-121

The [finding](../../verification/findings.md#vf-121-every-change-to-shared-state-should-be-queued-recorded-and-serialised-source-grants-person-commands-and-the-trace-trailer-still-are-not)
remains open. The following recommendations come from reading the command paths.

* **Accept a single direct resolver at a time as an operating limit.** The [keeper](../../factory/briefs/queue_keeping.py)
  takes the workspace writer lock, refreshes its view and checks the admitted paths. Direct `resolve` calls
  stage drafts. Two callers can both see an unanswered request and stage duplicate work. Use the keeper
  for concurrent automation. If concurrent direct submissions are required, serialize the read and write too.
* **Keep cross-workspace delegation open.** Each checkout has its own [operation lock](../../factory/older/sync.py).
  Both can read and replace the same [machine grant](../tools/delegation.py). An older update can overwrite a
  revocation or lose a grant history entry. Atomic file replacement and a locked decision log do not order
  those changes. A shared lock should cover the grant read, validation and update after any human prompt.

The admission change orders cooperating commands. It adds no durable decision history. An older writer
that ignores the lock can still race the final check. Competing starts without the writer and interrupted
wait termination need their own evidence before closure.
