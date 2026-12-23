# Review the proof backlog

[proof_backlog.py](tools/proof_backlog.py) reads the checkout and prints an inventory. Use it before
choosing a historical proof to retry or an observed history to generalize. It starts no jobs, makes no
network calls and changes no evidence, review or queue entry. Run it in a checkout with its local jj
history available for the acceptance checks.

```sh
python3 llm-dlc/tools/proof_backlog.py
python3 llm-dlc/tools/proof_backlog.py --collection targets --open
python3 llm-dlc/tools/proof_backlog.py --disposition replay
python3 llm-dlc/tools/proof_backlog.py --candidate tests-run
python3 llm-dlc/tools/proof_backlog.py --example 341 --claim eof-separate --json
python3 llm-dlc/tools/proof_backlog.py --search 'jackson-core #1772' --json
python3 llm-dlc/tools/proof_backlog.py --collection projects --open --disposition protected
```

The default view summarizes the four collections. Filters combine by intersection and print a Markdown
list with links relative to the repository root. Use `--list` to see every registration.
`--json` returns `proof-backlog/v1`. Only `rows` is filtered. The full `summary`, `pendingReviews`,
`cataloguedTargets`, `protections` and `issues` stay available even on a search with no matches.
A diagnostic makes the inventory incomplete and the exit status nonzero. Errors reading the hold
register stop the report. A well-formed historical refusal, stale receipt or unfulfilled proof is a
valid record.

## How to read a row

Each row identifies its source, question, evidence files, historical open flag, proposed disposition
and reason. Follow the source and evidence links before planning work. An ID locates a record in
this checkout. Compare the complete bindings when comparing snapshots. Counts are per collection.
One change can appear in several collections and one assessment can replace or refine only some
questions in another.

| Collection | One row | What to inspect |
|---|---|---|
| `targets` | A proof task in a numbered target | Registration, input key, revisions, artifact sources, route receipts and execution bindings, accepted separate answer, campaign results, finite and formal answers |
| `projects` | A claim of a reported review, including its assessment | Pinned comparison, domain, control, sides, paired and qualified evidence, open fields, setup and later assessments |
| `observations` | A public or recorded comparison question | History, registered prediction, grades per deployment and side, evidence and reviews of the same pins |
| `casebook` | A property in the historical three-engine matrix | Work item, measurement, release unit, profile dispositions and first problems |

`--open` selects historical explicit open records, even if a later record decides the question.
For targets this means an unresolved route result without an accepted separate answer. Tasks with
no current route receipt have `routeClass` set to `no answer`. They can already have a separate
campaign proof. For projects the flag is the union of open side kinds, conclusions, outcomes,
application statuses, formal conclusions, claim verdicts, paired statuses and qualified verdicts.
For comparisons it covers open or unassessed observations. For the casebook it covers properties
with no qualified decision or conflicting profile decisions.

## Picking the next action

| Disposition | How to use it |
|---|---|
| `decided` | Read the answer within its recorded scope and method. This includes counterexamples. |
| `conditional` | Inspect the added premise and decide whether it can be discharged. |
| `replay` | A documented capability change justifies considering the unchanged registration again. |
| `capability` | Investigate the first missing operation, coverage or proof obligation. |
| `strengthen` | Consider a separate, more general property. Retain the observed history as a control. |
| `setup` | Check the original inputs, deployment or readiness first. |
| `clarify` | Review intent, a contradicted prediction or the named control. |
| `control` | Keep the positive or negative control and its expected behavior. |
| `protected` | Check the recorded hold or prior owner. No retry is authorized by this report. |
| `reconcile` | Follow the linked evidence and check missing scope, identity or qualification before deciding. |

The dispositions are planning advice. `decided` alone gives no formal proof count. Read the evidence
class and each side's answer. In particular, a refuted parent and established fix can be the intended
change. A classification never changes the historical assessment. Confirm current ownership, live
holds and artifact availability before a [separate reassessment](project-proof.md#classify-and-reassess-a-pinned-change).

## Evidence checks and limits

- [Numbered targets](tools/backlog_targets.py) use the same projection as [changes.py](../factory/landing/changes.py)
  and the ordinary [claim history](../examples/tools/targets/claim_history.py) requirements. A
  refutation needs a reproduced JVM witness. Finite, selector, original-witness and stream readers
  check the evidence kept with each target. Array induction, monitor and reduction contracts stay
  separate. If only a collector archive holds a result, use the example's full handoff to investigate
  it. The inventory does not fetch missing payloads.
- [Campaign joins](tools/backlog_campaigns.py) check specific records for startup, Spring/data, Java
  semantics, domain proofs, receiver discovery and streaming. Conditional companions retain their own
  keys, bounds and premises. A matching method name or an incomplete selector partition supplies a lead.
  In example 370 the finite JVM configuration succeeded and a different startup separator refuted the
  unrestricted question. Both results remain visible.
- [Project reviews](tools/backlog_projects.py) must agree with the comparison and any pinned plan digest.
  Evidence links are checked for presence. Later questions sharing the pins, role, ID, statement and
  domain are suggestions for inspection. [Cross-record checks](tools/backlog_links.py) compare the
  strict PR experiments with their registrations, collector outputs, JVM controls and deployments.
  A changed archive requires further review even when the new experiment qualified. The reader
  also links previous sweep records, review candidates and committed ownership decisions. A batch
  hold protects the original assessment. A recorded operator stop protects the pinned comparison.
- A generalization candidate needs a single reported review, a matching intent and its **named**
  control on both sides, and consistent setup and job receipts. The reader checks lock and job hashes,
  JDK, readiness and recorded test counts. `--candidate builds` keeps build-only preparation separate.
  A different control can pass while the named one fails, as in [Jackson Databind #6462](../verification/projects/fasterxml/jackson-databind/6462/03bfcb7481207dc53e6d09be6389bad77576f0e4-1019408ac599fe3a283791a64fad6f2f5cb58b3c/review.md).
- [Observation and casebook readers](tools/backlog_observations.py) check registered inputs and referenced
  digests where supplied. The competition entries supply source digests and only a path to the receipt.
  Their receipt presence is checked. Historical profile answers describe the measured checker builds.
  The inventory does not launch the original JVM, requalify every historical result or inspect live caches.
