# JUnit #6261 · Recovery of the first store review

On parent `12f007f531867169baefe4483b7d7e5dd15acc77`, a creator calling `computeIfAbsent` again for its own unfinished key waited on its own task. On landed revision `2805ce8946de27fb24add53fd842efcd9efd2940`, the inner call threw before waiting and the same precondition violation escaped the outer call. A different thread waiting for the creator received the published object on both revisions. Both directed orders of the public returns were observed. [Review](review.md) · [Caller observations](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/observations.json)

Three remaining-defect claims reached the register individually. A key with a throwing display method still defeats the expected recursion diagnostic. Replacing a key inside its creator installs the new value before the parent waits or the fix throws. Two creators can still wait on each other on both revisions, outside the PR’s same-thread guarantee. Whether a rejected put should roll back is the maintainer question. The two schedule questions retain their own candidates and remain open on both revisions. In each first exploration the unregistered effect of `MethodHandle.linkToSpecial` stopped the checker at instruction 11 of `DirectMethodHandle$Holder.invokeSpecial`. [Findings and grades](review.json) · [First operation and four receipts](evidence-notes.md#open-schedule-obligations)

## First receipt and interrupted publication

The first job ran the original engine and Commons deployment with the public caller, debugger observer and scenarios registered in `schedule-cover-1` at repository commit `e568ed1133eb9161a39d45a2aac6267186264858`. The two registrations have identical claim rows and role requirements. The recovery collected that attempt alone and used zero new proof jobs. The later job supplied the predecessor retained at its original address. [Registration in force for the job](../schedule-cover-1/plan-revisions/1.plan.json) · [Predecessor](../schedule-cover-1/review.md) · [Inputs and archive occurrences](recovery/provenance.json)

| Evidence | SHA-256 |
|---|---|
| Registration revision 1 | `9a1089e1097ec660370556acae5d79ac66ce4db752ea192c27a4d304c156fe2c` |
| First passed job receipt | `750b93a9578d7d368ab9fb8154ec7e088b36c024a7b8fec485875c26f46b8749` |
| Frozen input identity, both invocations | `a2ba04e969d4e01deb8d1b2ca89ccceca310f63a5b3ad92b8c53f370f9ebc037` |
| Prepared output manifest, both invocations | `5a74c5d0b7363bbb7c509edc0ffd3c092757607c567e1a4f8fdf8eeb50aa00ff` |
| Original finite observations | `66c07d3afb65cb114a73085a2d93719e9caa2972dfb1405666aca445fcef43a7` |

The standard publisher reopened the frozen input in each of two processes. After the first had verified every prepared file, its controller killed it with `SIGKILL` at the barrier before installation. Three separate pre-install reads saw the identical 32-file unpublished case. A fourth reader saw all 42 prepared members after retry and checked all 23 review references. Each of the 39 job outputs matched its original digest and size. The generation contains 26 matched finite grades and four open schedule grades. [Input snapshot](recovery/frozen-input.json) · [Output manifest](recovery/prepared.json) · [First process, retry and reader samples](recovery/interruption.json)

The archive contains the original Markdown and JSON at their historical paths, including the historical registration and the linked evidence. The successor identifies itself separately so the queue and candidate register can locate this delivery. Its claims, side grades, attempts, findings and first checker stop match the archived report. During local preparation of the successor page, the first attempt to link its questions looked up `statement` on a question finding and raised `KeyError`. Reading the registered `question` field completed the page before the writer submission. [Original generation](recovery/first-generation.tar.gz) · [Successor file digests](recovery/publication-files.json)

## JUnit reached staging develop during Pulsar’s pending transfer

The staging scope was `writer03-two-pr-02`. The producer and watcher used the ordinary writer with a local bare Git remote, archive and served-object directory. Immediately before JUnit’s submission and again before its landing, the reader found Pulsar on develop and its authorized public transfer pending with zero tries. The watcher received the producer’s baseline-parent commit and integrated it with Pulsar as a two-parent merge. Its one landing attempt checked Pulsar as the current base and was accepted. [Staging interval, submissions, attempts and cuts](staging/interval.json)

| Staging identity | Full commit |
|---|---|
| Baseline main and selected JUnit producer parent | `75e9b60ade37470ae308a766cc6bcf273fc92a42` |
| Pulsar landing A and first parent of B | `9c8a67a403b44417da936e3c3db93d6ce9787933` |
| Original JUnit producer and second parent of B | `4255801ce0803842dd18169a97218c390b7c1967` |
| JUnit checkpoint B on develop | `f48f2e0caab94aa0a6d303f9d46f24860f9c35dd` |

At 22:02:03 UTC the fresh checkout confirmed both parents’ ancestry, baseline main, and the absence of both release tags. It read the JUnit cut from the producer binding and found it unserved. At 22:02:21 a separate reader verified the entire review at B against its publication manifest. Samples bracketing that read found the single A-specific promotion order, its transfer still pending, and zero JUnit promotion orders. The ledger counted two accepted case landings, two case preparations and four supporting test-fixture preparations. Pulsar and JUnit contributed distinct sessions and distinct cuts. [Contemporaneous readers, refs, orders and write counts](staging/interval.json)

Pulsar’s tree had a clean covering default run, `5dfd9200294f4796bf0666c04081e98f`. At the interval read, JUnit’s tree `50dd617e571f9095dec5133fb39c17e6bc18c508` still required its own covering default run for promotion. The 233 tests selected for this assessment passed. Settlement of A and any later separately authorized promotion of B belong to the parent experiment. [Coverage and exact target trees](staging/interval.json)

## Reopening the evidence

Run from the repository root to replay the interruption in a new private directory and verify the checkpoint from the local staging remote.

```bash
case_dir=verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/writer03-original-review
private_dir=$(mktemp -d "$TMPDIR/junit-review.XXXXXXXX")
python3 "$case_dir/recovery/recover.py" "$private_dir/replay"
python3 "$case_dir/recovery/readback.py" \
  --repository "$HOME/.cache/in-the-loop/rehearsals/writer03-two-pr-02/remote.git" \
  --commit f48f2e0caab94aa0a6d303f9d46f24860f9c35dd
```
