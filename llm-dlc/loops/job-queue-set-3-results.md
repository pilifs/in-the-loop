# Job queue corrections and cross-workspace delegation

25 December 2026 · Round set-3 · Starting revision `0948b716276f`

All four queue cases reproduced with invented inputs in temporary folders. These changes affect the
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
remains open. The user made two decisions on 25 December 2026.

* **Accept concurrent direct resolution.** Two direct `resolve` calls can stage duplicate drafts.
  The [keeper](../../build/orchestration/queue/queue_keeping.py) still takes the workspace writer lock, refreshes
  its view and checks the admitted paths.
* **Serialize delegation changes across checkouts.** In a disposable fixture one checkout turned
  delegation off while another was preparing a new grant. The older update enabled it again.
  The [grant writer](../tools/delegation.py) now takes one machine lock after the prompt.
  It refuses a stale confirmation and rechecks the requesting client. The [tests](../tools/test_delegation.py)
  cover revocation during the prompt and a second checkout trying to write during key and grant publication.
  Both checkouts must use the updated commands to share this lock.

The admission change orders cooperating commands. It adds no durable decision history. An older writer
that ignores the lock can still race the final check. The wait controller now records its intent before signaling a wait.
Two callers can still select the same wait. This and competing starts without the writer need
their own evidence before closure.
