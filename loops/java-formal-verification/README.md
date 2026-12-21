# Java formal verification

[Review past commissions, evidence and phase history](runs/README.md)

[Start a Java review](../../llm-dlc/project-proof.md) · [Follow a claim to a verdict](#follow-a-claim-to-a-verdict) · [Explore the examples](../../examples/README.md)

[Commons Pool #452](pool-status.md) examines what happens when a reviewer receives the governing rule alongside a requested record.

## Follow a claim to a verdict

For a stopped campaign, [follow the assignment through the sweeps](runs/README.md#reopen-a-held-assignment).
For a specific PR, [reopen its project review offline](../../llm-dlc/project-proof.md#reopen-an-existing-review)
or [find a numbered example](../../examples/README.md#find-an-example).
Check [which records the example uses](../../examples/README.md#follow-the-evidence).
For a checker task you can [open one revision’s history](../../examples/README.md#reopen-a-target-task) offline.
To interpret a stopped attempt [match the verdict to the receipt](../../lib/README.md#proof-output).
Check [failed replay](../../lib/README.md#when-a-replay-cannot-run) or
[exhausted unwinding and retries](../../llm-dlc/project-proof.md#exhausted-unwinding-and-retries)
before changing any bound.

After a reset, which bytes can the caller of a byte-order-mark stream still read?
In [Commons IO example 338](../../examples/338-commons-io-bom-reset/README.md) the wrapper can read ahead of its delegate.

1. Open the [registered question](../../examples/338-commons-io-bom-reset/claims/bytes.json).
   Its 36 histories vary the payload, mark, inclusion policy and reset mode.
   Compare the [independent expectations](../../examples/338-commons-io-bom-reset/controls/table.json)
   with the caller's observations, including the read at end of stream.
2. Check which revisions, classes, JDK and ordered dependencies actually ran.
   A [setup receipt](../../llm-dlc/project-proof.md) can identify several JARs without establishing their launch order.
3. On the [parent](../../examples/338-commons-io-bom-reset/receipts/bytes-parent/20261120T195050Z-e78d3bc3/result.json)
   the checker found `code=13`. Replay on the JVM confirmed the violation.
   The [fix](../../examples/338-commons-io-bom-reset/receipts/bytes-fix/20261120T195057Z-abe53116/result.json)
   establishes the projected claim for all 36 selectors, under the registered bounds.
4. Check [qualification](../../examples/tools/targets/qualification.py) before reporting the outcome.
   A wrong binding, a weaker adapter or failed controls can leave the original claim open.
   Preserve a stopped attempt. Retry the frozen claim after repairing preparation.
   Give changed bounds, startup assumptions or a different claim their own scope.

A process can succeed while a negative control fails as expected.
A finite observation covers only the recorded inputs, sequence and environment.
For the route and evidence formats, see [target checks](../../examples/tools/targets/README.md)
and [the evidence guide](../../examples/README.md#follow-the-evidence).

## Which refutations does a review protect?

Run from the repository root with Python 3.11 or later. These commands read checked-in evidence and need no Git history, agents, model checker or running service.

```sh
python3 loops/java-formal-verification/protection.py
python3 loops/java-formal-verification/protection.py --scope budget --json
python3 loops/java-formal-verification/protection.py --scope attempt
```

[The cohort](cohort.json) pins the December reviews at `ebf94a96cfab18021d36fa80e2e4c081254b45d7`.
The default asks both readers about **all 13** historical refutations.
Each has enough evidence for six, sharing just two. Switching from budget to attempt order loses four and adds four.
Maven #12744's `drop`, `matching` and `flatten-1/keep` are outside both.
A narrower request can be complete for its six. A missing receipt makes the corresponding question incomplete even within that request.

[The adapter](protection.py) identifies a question by upstream project and PR, parent and fix, optional assessment and local question ID.
A path locates a record. It contributes no workspace prefix to the identity.
Budget coverage checks each linked setup and measurement receipt against the frozen projection.
Attempt coverage follows both sides, named controls and target receipts through the multi-attempt [citation reader](../../engine/python/review_order.py).
Both check the pinned review. The two views answer different evidence questions. Neither reruns a JVM or establishes a new verdict.

[Follow one question through the writer](writer.md) with `python3 -ISB loops/java-formal-verification/writer_evidence.py`.
The checkout report links visible receipts to specifications and batch histories.
It shows where the evidence for a submitting turn ends.

## Reproduce the policy comparison

With the [built itl binary](../../engine/cli/README.md) on PATH, run `python3 loops/java-formal-verification/compare_policy.py`.
This extra historical control uses the existing local December import or reconstructs it from full Git history using the recorded source matches.
The original proposal admits 1,376 edits. Hold purpose and estimate groups together and protect known passing jobs from crossing their deadlines.

| Additional protection | Changed requests | Linked questions reopened |
|---|---:|---:|
| Six linked budget refutations | 890 | 375 |
| Also cited attempt jobs and the two Maven measurements | 857 | 299 |

The [comparison](compare_policy.py) checks both answers against the original factory reader and the product graph.
Keeping those jobs does not add missing links to the historical review.
The live timeout rule is unchanged.

## Move one responsibility at a time

Start new Java projections and fixtures here. Keep the existing [verifier](../../lib/README.md), [job system](../../jobs/README.md), [project records](../../verification/projects/) and [watcher](../../llm-dlc/README.md) in place.
The legacy factory adapters under [engine/python](../../engine/python/README.md) and [loop_review](../../llm-dlc/tools/loop_review/README.md) still serve historical callers.
Use the installed client for generic decisions. Pin the old and new answers before moving a reader.
Keep the independent checker and the single-file `itl python .` distribution working through any split.
A new cohort needs a new inventory, explicit exclusions and verified links.

## Verify one submission away from its workspace

[The disposable pipeline test](test_job_packet.py) submits a small two-question fixture to the existing pipeline.
It captures a private packet while the original Git objects are available, deletes the source repository and runs the receiver with an empty PATH and home, using only Python's standard library.
The fixture exercises evidence transport. It does not assert a new Java verdict.

Use [job_packet.capture](job_packet.py) with a root, collected result path, new private destination and a mapping from stable question ID to `([required source paths], collected output path)`.
It checks the exact job revision, ordered inputs, job declaration, turn when present, and output pins.
Review the disclosure first. The packet contains the job and collector receipt, selected file bytes, **commit metadata and tree listings including sibling names**.
Use only for small, explicitly permitted materials and keep the manifest digest independently.
The recipient runs `python3 job_packet.py DIRECTORY SHA256` on a copy with the trusted reader.
The reader verifies Git membership, lengths, digests, receipt and per-question support without executing a command from the packet.
The sender is responsible for naming all dependencies. This format authenticates the supplied material relative to the pin and makes no independent claim about the truth of the worker observation.

A missing or corrupt file withdraws the support that needs it. A lost receipt affects every question.
The two Maven #12744 job descriptions match the collected specification under the pipeline's canonical digest.
Their source commits are outside the pinned public ancestry. The public copies support a checked reconstruction under an explicit assumption, with unknown turns.
They cannot supply the missing Git origin. A [runner mapping](../../llm-dlc/tools/loop_review/runner_map.py) describes runner code only.
