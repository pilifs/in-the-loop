---
queue.kind: product
queue.client: codex
queue.model: gpt-6.2-astra
queue.effort: max
queue.session: abaf5e8b-2258-41fb-b177-52fb6a14dcb7
queue.proofMode: as-briefed
queue.setup: claude-opus-5-5
queue.setupEffort: high
queue.generate: none
---

# 05 · Harden first-attempt evidence on original Java pull requests

**Execution brief.** After [04 · First-attempt evidence](pr-first-attempt-evidence-brief.md) lands, test whether an ordinary case worker can choose a discriminating public observation, run it against the prepared parent and fix, and publish a grade another reader can verify. Use a historical jsoup failure, two transfer cases outside 04’s demonstrations and one retained Guava certificate. A work item is complete when its first outcome, any repair, and the evidence for the release decision are reproducible.

**Start gate.** Record the landed 04 product SHA, qualifier version and the accepted writer/publication path from [02](02-event-driven-commits.md) and [03](03-event-driven-commits-hardening.md). Use a separate commissioning family and the supported Brief Workflow with its own setup run. Keep the Transfer-20 registers frozen. All four cases are disclosed commissioning cases. Give their identities and any material shared with other sessions to [09 · Effort and live evaluation](09-merged-pr-effort-and-live-evaluation.md) for its exposure register.

## Required setup and handoff

1. At intake verify the resolved `runsWith.setup` and setup effort. Let the watcher run setup, land the setup record and attach its notes before domain work begins. Save the parent entry, setup run ID, effective model/effort from its actual run record, landed SHA and record digest. Generate the standard five-section record with `python3 jobs/setup.py record REQUEST --into RECORD` using this family's actual request and record paths. List the pin job, resolution/readiness jobs and collected task receipts by ID. [Setup lifecycle][setup] · [Proof Workflow][workflow]
2. Write one setup request listing the three live comparisons below and the Guava archive lookup. Verify the full parent/landed pair for each against the normal resolver and Git history. Recover or build the original library artifacts for both sides through the ordinary setup jobs. Record the JDK, sandbox, build command, lock and readiness IDs, artifact names/digests, ordered classpath and provider for each side. A rebuilt artifact records its source and recipe. A cached artifact must match its pins and role. Request the inputs needed for public callers and the targeted upstream tests separately. For a changed test absent on the parent, retain that disposition and use the cross-revision public caller to observe parent behavior.
3. For Guava, retrieve the archived rule, deployment inventory and receipts for the JDK-flavor JARs by key. Verify both sides from a clean reader. Prepare a private namespace for altered copies used in negative controls. Setup runs build/fetch/test work as jobs, records each withheld input and the responsible decision, and verifies that a member cannot overwrite the family record. Pass neutral pins, ready roles and receipts to the workers. Keep adjudication and expected outcomes with the evaluator.
4. Freeze the available setup receipts, product/qualifier revisions, prior case exposure, effort and cost allowance before the first behavioral submission. An unresolved role remains on its original case and in its denominator. Continue with independently ready cases. No case may silently switch to release binaries, spend its first paid attempt discovering a known missing role or substitute a different PR to improve the tally.

Commons Codec #434 tests configurable alphabet round-tripping. Its evidence and costs stay distinct from the MurmurHash3 and XXH32 checksum cases in [10](in-the-loop-lean-kernel-check-brief.md), [11](in-the-loop-lean-live-hardening-5-brief.md) and [12](proof-follow-ups-brief.md).

## Pinned case roster

Each link compares the landed first parent with the actual landed commit. Short SHAs are shown for scanning. The URLs contain all 40 characters of each SHA.

| Role | Upstream comparison | Why it is here |
| --- | --- | --- |
| Historical failure · jsoup #2615 | `6d8d487efc57 → 1eb02ea3948e`. [PR][js-pr] · [pins][js-pair] | A valid direct parser call previously stopped because the checker demanded that the top-level Jsoup facade load. The original failed job and its frozen registration are available. [Recorded first stop][js-history] |
| Transfer · Commons Codec #434 | `143dd5228c02 → f890da3cb532`. [PR][codec-pr] · [pins][codec-pair] | Both versions can emit the expected encoded text. Decoding those bytes under the configured alphabet distinguishes the consumer-visible change. |
| Transfer · Commons Collections #701 | `a70ffd614602 → e218502f9f82`. [PR][coll-pr] · [pins][coll-pair] | Removing a key through a view iterator can succeed while the multiset still reports the wrong total. The two views and a separate surviving key expose partial fixes. |
| Archived rule · Guava #8850 | `1b402e477ebd → d0eedd30a2c4`. [PR][guava-pr] · [pins][guava-pair] | The archive binds an implementation-specific range-search rule to the JDK `Ints` provider. Reopen it from the normal review publisher and distinguish it from the scalar overload. [Artifact digests][guava-archive] · [Rule and altered bodies][guava-rule] |

## Run the ordinary first attempt

Use the product parent as evaluator and the existing watcher’s case-round mechanism for the live work. Give each transfer worker its own session, PR identity/pins, ordinary workflow instructions and neutral setup handoff. Leave the evaluator’s table below out of case prompts. Use `proofMode=as-briefed` for the evaluator’s case round and `settings.domain.session=fresh` on each worker position, preserving its effective client/model/effort. Record actual exposure through prior reviews, hints, this brief or shared session context. An exposed worker can establish functional behavior. Label its question selection as directed or assisted. If this exact pair already has a review, preserve the original and use the supported successor assessment for fresh execution. An unchanged report returned by deduplication is a receipt-reuse result. [Case rounds, prior reviews and views][rounds]

Before opening the new behavioral outputs, freeze each case’s first registration, public caller, expected changed observation, plausible wrong behavior, independent preservation control, declared finite population where applicable, and first intended job. Run the three fresh callers on the original artifacts through the supported planning, job admission, collection and review paths. Record the first stop even when a preflight correctly withholds a job. If the first registration misses the central question, score that miss, then use the evaluator’s target in a separately labeled directed replay. Setup work, original first attempts, commissioning attempts and repairs retain separate identities and costs.

### Evaluator’s checks

| Case | What to observe and how to score it |
| --- | --- |
| jsoup | Replay the actual q6 first stop using the registered direct `Parser.parseInput` caller and both original JARs. Two open templates at EOF historically left the parent without a body and with one parse error. The fix appended an empty body and reported two errors. For the q9 explicitly closed template/table control, both sides should append the body with zero errors. Verify the loaded `Parser` and `HtmlTreeBuilder` origins and class digests. An unloaded `Jsoup` facade is valid. Record fresh q6 and q9 readbacks. Keep nested-form structure and broader form ownership as separately registered obligations with their own evidence. [Case observations and first stop][js-case] |
| Commons Codec | With a 16-byte alphabet that swaps the ASCII entries for 0 and 1, encode one input byte `0x01`. Both implementations can emit `"10"`. Decode the emitted bytes with the same codec. Predict `0x10` from the parent’s standard decode table and `0x01` from the fix. The ordinary uppercase codec should encode `0x01` as `"01"` and round-trip it on both sides. For finite coverage, use the 256 one-byte inputs with the one frozen swapped alphabet. Compute expected text from the declared mapping and use the original input byte as the independent round-trip oracle. Expect 196 successful parent round trips and 256 on the fix, subject to actual JVM receipts. Record discrepant keys. Duplicate/invalid tables, other alphabets and longer inputs remain separate obligations. |
| Commons Collections | Build a fresh public `HashMultiSet` containing three copies of A and two of B. Exercise `uniqueSet().iterator().remove()` and `entrySet().iterator().remove()` on independent fresh sets after `next()`. Read the key and multiplicity actually returned. Check that the key disappears, the other key keeps its count, and the new total is five minus the removed multiplicity. Also record the agreement between public size and materialized contents. Testing only absence of the removed key admits the stale-size implementation. Keep an untouched traversal/control on both sides and avoid depending on map iteration order. A repair specific to one view leaves the other obligation open. |
| Guava | Qualify the original fix-side array-target certificate for the declared `Ints.indexOf` overload, valid range and least-match property. Preserve the absence of this overload on the parent. Check the independent bounded caller, descriptor, original byte digest, guard, rule version and assumptions in the ordinary JSON and Markdown. In a private successor feed the scalar-overload evidence into the array-target registration. Only the authentic certificate earns the implementation-specific grade. Republish the authentic receipts via the same path with zero new proof jobs. This is review-only reuse. Accept zero new Guava proof-job submissions or starts across both renditions, and keep it out of fresh first-attempt yield. |

## Negative controls and decision

Use private copies of the actual deployments and receipts. Pin their provenance, and verify the original records and family setup hashes afterward.

- Shadow the claim-relevant parser or codec class with different bytes for the same name, or substitute an independently compiled caller with the same name and a different digest. Choose a control whose visible output still matches. The applicable preflight or qualifier identifies the mismatching provider/digest or stale work key. A positively graded result for the affected claim fails the gate. Show the unaltered control still passes.
- From the Codec result, derive an empty population, a missing side and a 256-row set made by substituting a duplicate for one missing key. Each must lose finite-domain qualification. The complete run may earn a finite JVM conclusion for its frozen one-byte domain. Report the checker’s strict verdict separately.
- Inspect the actual named-test reports for each side where setup promised test execution. A preparation step with zero tests is legitimate. Retain counts and reasons for missing tests, skips and executed failures on the parent. An all-skipped or absent test cannot earn test-backed agreement.
- Repeat publication using the identical collected receipts. A clean reader must recover one coherent review generation with consistent grades in both formats and the same input hashes. Count new job submissions and starts. A renderer or qualifier repair gets a separate revision and labeled replay.

## Stopping point

Deliver one results page and its machine-readable case rows. For the **three live assignments**, show assigned, ready, preflight-admitted, first plan addressing the central question, first caller reaching the target, useful first result with a passing preservation control, and published paired result. Show the **two transfer cases** separately from the disclosed jsoup reassessment and the **one archive-only control**. Include both original SHAs, actual caller/provider hashes, setup and job IDs, review generation, evidence strength, exposure, interventions, measured spend/time, unknown charges and the exact resume action per blocker. Link any generic repair and show the before/after outcome without changing the original score.

**Functional gate.** Pass when all three live comparisons publish the witnessed central behavior and independent control on the original artifacts, the Guava positive and negative controls receive their proper grades, the false inputs fail qualification, and identical receipt replay starts zero extra jobs.

**First-attempt gate.** Report the fraction out of two fixed transfer assignments whose first independently registered caller reached the changed behavior on both sides, distinguished the plausible wrong implementation and passed its preservation control. Mark 2/2 confirmed for these cases, 1/2 partial, and 0/2 unconfirmed. Show the count of workers with adequate independence evidence. A directed registration, exposed answer or repaired attempt retains functional credit and earns zero independent first-attempt credit. Mark independent question choice unassessable where exposure is unknown. A missed or repaired route stays unqualified for independent first-attempt use until a comparable fresh registration succeeds. Pass that condition to 07 with the route and blocker. State each gate separately. A wrong positive or missing required observation keeps its capability open. A budget or environment stop produces a resumable, incomplete result. Hand [07 · Continuous merged-PR verification](in-the-loop-continuous-merged-pr-verification-brief.md) the passing capability versions, unresolved blockers and evidence handles for intake. Hand 09 the exposure register and cohort boundaries.

[setup]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/.claude/skills/orchestrate-run/setup.md#L5-L52
[workflow]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/llm-dlc/project-proof.md#L1-L30
[rounds]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/llm-dlc/project-proof.md#L33-L69
[js-case]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/verification/projects/jhy/jsoup/2615/6d8d487efc573b132df4e12b94f0f0eea1d31451-1eb02ea3948ea7bc2aaac4019f615736f266828f/evidence-notes.md
[js-pr]: https://github.com/jhy/jsoup/pull/2615
[js-pair]: https://github.com/jhy/jsoup/compare/6d8d487efc573b132df4e12b94f0f0eea1d31451...1eb02ea3948ea7bc2aaac4019f615736f266828f
[js-history]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/verification/experiments/java-pr-proof-transfer-20/reviews/08.md
[codec-pr]: https://github.com/apache/commons-codec/pull/434
[codec-pair]: https://github.com/apache/commons-codec/compare/143dd5228c02e8ea5db8414aedd9efdb4f9d19ee...f890da3cb5320745009160065ffe95aeb23b91a1
[coll-pr]: https://github.com/apache/commons-collections/pull/701
[coll-pair]: https://github.com/apache/commons-collections/compare/a70ffd614602fa07d2429d76f77abcd1816d0be9...e218502f9f82237404bbce8e8ba5f81ffb467198
[guava-pr]: https://github.com/google/guava/pull/8850
[guava-pair]: https://github.com/google/guava/compare/1b402e477ebdc9b032cd1761882480a93d75224b...d0eedd30a2c4f3ac140aefff77444cd2a4beae1c
[guava-archive]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/verification/experiments/java-pr-proof-transfer-20/assurance/pins.json
[guava-rule]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/verification/experiments/java-pr-proof-transfer-20/assurance/README.md
