# When the receipt lands first

**Keep the current boundary.** A collector can recover an index entry without a separate job file.
That does not establish what was requested, which checks a published viewer made, or whether a prior
index disagreed. Retain the original evidence for those questions. This comparison changes no reader.

## Four readings of one history

The [disposable comparison](../../jobs/test_receipt_evidence.py) starts with an invented, schema-valid
v2 specification and a matching v2 receipt. It supplies the specification as a separate file only in
the indicated cases. An independently specified expected row supplies the saved index. Only the
deliberately circular control gives the viewer an index rebuilt from the same receipt.

| Evidence at the selected commit | Collector | Audit | Private reconstruction | Viewer job history |
| --- | --- | --- | --- | --- |
| Receipt, matching saved row, no separate job | Builds row | Missing job | Refuses set | Passed, embedded specification, complete |
| Receipt alone | Builds row | Missing job and row | Refuses set | Quarantined, partial |
| Earlier indexed batch plus new early receipt | Builds both | Missing new job and row | Refuses set | Keeps earlier job, omits new job, partial |
| Early receipt, wrong saved status, source or result path | Builds original row | Missing job and stale row | Refuses set | Disagreement quarantined, partial |
| Index alone | Empty result list | Orphan row | Zero receipts | No job or attempt, partial |
| Separate job and index, no receipt | Empty result list | Orphan row | Zero receipts | Job with unknown status, partial |
| Matching separate job and receipt, no row | Builds row | Missing row | Complete | Passed, unindexed, partial |
| Matching job, receipt and row | Builds row | Agrees | Complete | Passed, separate specification, complete |
| Separate job differs from the recorded job, matching row | Same row | Specification drift | Complete | Identity conflict, partial |
| Embedded command altered without updating its digest, original job and row | Same row | Agrees on the fields checked | Complete | Identity conflict, partial |
| Unsupported receipt format, matching job and row | Same row | Agrees on the fields checked | Refuses malformed receipt | Unsupported input omitted, partial |
| Equal flat and daily copies | Uses flat | Notes duplicate | Complete | One job, duplicate recorded |
| Later divergent copy of job or receipt | Uses flat | Duplicate identity | Refuses set | Both copies quarantined, partial |

The [collector](../../jobs/pipeline.py) builds [rows](../../jobs/records.py) from the receipt.
The [audit](../../jobs/audit.py) columns cover its specification, receipt and index checks only.
The [private projection](../../jobs/result-inventory.md) reports completeness of the derived file set.
It checks for a separate job identity but does not compare its full content to the embedded job.
The [viewer](../tools/viewer_snapshot/job_history.py) checks identity, embedded content and the sorted
specification digest. Its early v2 exception also requires index evidence of status, source and result
path. “Complete” here is the viewer's coverage for these inputs. It proves neither actual execution nor
what was published at an earlier time.

The same checks work for a receipt in its daily folder and a specification in the flat layout.
After a conflicting specification, a later matching one restores the ordinary answer. Reopening the
original frozen prefix and commit gives the original embedded answer. Later corrections do not change it.

## What the observation adds

The fixture freezes [landing relay](../../factory/landing/landing_relay.py) answers before recording
observations in its disposable ITL journal. It checks the recorder, the exact `CommitLanded` event,
its descriptor, checked revision and Git tree. A separate fixture observer records the
[existing rule's](../../factory/services/dark_box.py) `JobReceiptObserved` decision with the landing
as input. The observation says which job, line and receipt SHA-256 it concerns. Its reason here is
`job-passed`. That is the [attention rule's](../../jobs/job_attention.py) classification of these
bytes. Neither the rule nor the digest supplies an independent account of the command.

Moving identical bytes from the flat layout to the daily layout retains the job, digest and reason
but changes the landing and result path. The independently selected tree supplies the path and bytes.
After matching the digest, the reader can recover the recorded status, source ID and embedded specification.
Neither tree has a saved index or separate job. The observation cannot establish prior publication, the
existence of the named source commit or that a submitter approved this specification.

## Decisions for the owners

| Guarantee | Recommendation |
| --- | --- |
| Private receipt lookup | A fresh public index could cease to be a prerequisite for locating admitted bytes. Require an authorized, verified landing, an unambiguous path and matching observation for an observation-backed claim. Leave a missing observation unknown. |
| Specification and execution | Keep the independently recorded job and attempt evidence. Two different commands with recomputed embedded digests have the same saved row. Quarantine a conflict even when that row matches. |
| Audit reconciliation | Keep the saved comparison input and missing-job discrepancy. Recomputing a stale row from the receipt made all three contradictions disappear and changed viewer coverage from partial to complete. |
| Public history | Keep a previously published snapshot and its input identity to answer what was visible then. Retain the current index requirement for the embedded exception pending an approved independent replacement. A newly generated row cannot corroborate its source. |
| Missing or withheld inputs | Keep the selection incomplete for a missing admission or unknown clearance. A held selection returns no documents. Never infer permission from a digest or fill gaps with another revision. |

## Repeat

Use a disposable home, state, data, configuration, scratch, archive and archive list cache. Seed only
the permitted [timing baseline](../../lib/README.md#how-changed-tests-are-selected) in the isolated
cache. Preview with `python3 lib/tools/test_costs.py run jobs/test_receipt_evidence.py --dry-run`,
then use `python3 factory test run jobs/test_receipt_evidence.py` if the quick selection is safe.
Check that all eight cases actually ran. A missing local ITL client or a time-filtered case leaves
the corresponding evidence open. The example uses invented Git objects and isolated journals only.
It makes no claim about any individual live receipt or the cause of a missing job file.
