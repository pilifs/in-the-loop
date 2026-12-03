# Can the workflow choose and prove the right Java behavior?

**A 20-PR research campaign for the proof assembly line · December 3, 2026**

Run positions **1–12** as a first-attempt evaluation of the current URL workflow. Use **13–20** to develop eight specific capabilities and probe the limits of the evidence. Keep the two denominators throughout. The companion file contains all 20 upstream URLs in this order. This is a pilot drawn from six named projects, with a separate set of deliberately demanding engineering exercises.

## Why these cases

The pasted assessment identifies a gap that the current results support. On the historical 187-claim comparison, strict native produced 179 qualified decisions, staged JBMC 147 and packaged JBMC 144. In the two recent 50-PR campaigns, 403 original questions were established on their registered finite domains, while the general public-input obligations stayed open. The first comparison measures engines on known statements. The second shows how much behavior the workflow can investigate. Neither measures how often a fresh agent chooses the important question on an unfamiliar PR and obtains a stronger result than another well-equipped agent. [Matched engine results](https://github.com/pilifs/in-the-loop/blob/a6ad3836282dbeff26cca74806d4982f1d15524b/verification/beyond-jbmc/closing/comparison/RESULTS.md) · [Fast follow](https://github.com/pilifs/in-the-loop/blob/a6ad3836282dbeff26cca74806d4982f1d15524b/llm-dlc/loops/java-pr-fast-follow-brief-results.md) · [Project depth](https://github.com/pilifs/in-the-loop/blob/a6ad3836282dbeff26cca74806d4982f1d15524b/llm-dlc/loops/java-pr-project-depth-brief-results.md)

The older 0/20 blind result belongs to the producer frozen for that experiment. The later Guava intake did obtain paired strict results for cause-chain depths 0–8 on its named runtime. Kafka’s 84-state protocol result still leaves the implementation correspondence open. These give the campaign two concrete questions. Can the current agent find an important claim without hints? When it can, which part of that claim did the checker, the original JVM or an independent reviewer actually establish? [Blind producer](https://github.com/pilifs/in-the-loop/blob/a6ad3836282dbeff26cca74806d4982f1d15524b/llm-dlc/loops/in-the-loop-blind-caller-and-pr-verification-brief-results.md) · [Later intake](https://github.com/pilifs/in-the-loop/blob/a6ad3836282dbeff26cca74806d4982f1d15524b/llm-dlc/loops/in-the-loop-pr-intake-classification-and-proof-routing-brief-results.md)

## Positions 1–12 · URL-only first attempt

The six projects were chosen for a mix of project familiarity and setup costs. Within each project, the draw used merge metadata alone. We took all September 2026 UTC merges by GitHub user accounts, excluded exact known upstream PR identities, then ranked candidates by the hexadecimal SHA-256 of the UTF-8 string `56f70f8f|lowercase-owner/repo#decimal-pr-number` in ascending order. The seed is the revision in the supplied assessment. We selected the first two. If a project has fewer than two candidates, extend the start backward one calendar month at a time. Only Commons Imaging needed the wider window. Across the six final windows, 123 merged PRs yielded 90 eligible candidates.

| Positions | Project | Merge window, 2026 | Merged / user accounts / eligible | Selected PRs in draw order | Verified merge commits |
| --- | --- | --- | ---: | --- | --- |
| 1–2 | Spring Framework | Sep | 51 / 51 / 41 | [#37234](https://github.com/spring-projects/spring-framework/pull/37234) · [#37003](https://github.com/spring-projects/spring-framework/pull/37003) | [`85c8bb674`](https://github.com/spring-projects/spring-framework/commit/85c8bb674cd7dbef46f172da8b7fc048f45f53be) · [`0de56c41d`](https://github.com/spring-projects/spring-framework/commit/0de56c41df6c1ac3c179457004e1c6dc6165963d) |
| 3–4 | Jackson Core | Sep | 33 / 31 / 28 | [#1698](https://github.com/FasterXML/jackson-core/pull/1698) · [#1693](https://github.com/FasterXML/jackson-core/pull/1693) | [`211cf2c5d`](https://github.com/FasterXML/jackson-core/commit/211cf2c5d91abbec38067f37efc1363cd4e88ee3) · [`67f2d5fea`](https://github.com/FasterXML/jackson-core/commit/67f2d5fea86c02ef951f1513e29c1c579419de46) |
| 5–6 | Commons Collections | Sep | 4 / 2 / 2 | [#731](https://github.com/apache/commons-collections/pull/731) · [#742](https://github.com/apache/commons-collections/pull/742) | [`b0ce37f0d`](https://github.com/apache/commons-collections/commit/b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb) · [`237cc935e`](https://github.com/apache/commons-collections/commit/237cc935eb769417d2f09bb8e05a77776400f6a0) |
| 7–8 | jsoup | Sep | 28 / 16 / 12 | [#2595](https://github.com/jhy/jsoup/pull/2595) · [#2615](https://github.com/jhy/jsoup/pull/2615) | [`444c5a5d9`](https://github.com/jhy/jsoup/commit/444c5a5d9ebf958aa5e834841455bf74384b9297) · [`1eb02ea39`](https://github.com/jhy/jsoup/commit/1eb02ea3948ea7bc2aaac4019f615736f266828f) |
| 9–10 | Resilience4j | Sep | 4 / 4 / 4 | [#2507](https://github.com/resilience4j/resilience4j/pull/2507) · [#2510](https://github.com/resilience4j/resilience4j/pull/2510) | [`cec580d01`](https://github.com/resilience4j/resilience4j/commit/cec580d01b3fc33dcb501043463f18ca881b9779) · [`158b64c23`](https://github.com/resilience4j/resilience4j/commit/158b64c235ecec44791923e4155d7e74e1217c30) |
| 11–12 | Commons Imaging | Jun–Sep | 3 / 3 / 3 | [#551](https://github.com/apache/commons-imaging/pull/551) · [#558](https://github.com/apache/commons-imaging/pull/558) | [`ff516035f`](https://github.com/apache/commons-imaging/commit/ff516035f24a8b791fd612c11e8f7ac613d3e665) · [`cb8802448`](https://github.com/apache/commons-imaging/commit/cb880244831a5a1dc11144b5002993050aad01f2) |

The exclusion screen covered 459 distinct upstream PR URLs found in the pinned repository’s campaign files, example records and project records, including the two previous 50-link intakes and three recent 10-link lists. The draw retained documentation, builds, tests and other scope dispositions as eligible. A project can have prior hints or a setup profile, and at least Commons Collections #731 and jsoup #2615 appeared in earlier scouting as unused candidates. Record project familiarity and hint reuse. Give first-attempt workers clean conversations and isolated workspaces. If a worker saw a case before, preserve the position and mark the exposure. The appendix gives the eligible IDs so the draw can be checked without relying on today’s GitHub search index. [Published intakes](https://github.com/pilifs/in-the-loop/tree/a6ad3836282dbeff26cca74806d4982f1d15524b/llm-dlc/loops) · [Example catalog](https://github.com/pilifs/in-the-loop/blob/a6ad3836282dbeff26cca74806d4982f1d15524b/examples/index.json)

### Run it without feeding the answers to the worker

1. **Freeze before opening the cases.** Default to the inspected workflow revision `a6ad3836282dbeff26cca74806d4982f1d15524b`. Record the actual revision, model, prompts, tool versions, pre-existing project hints, resource ceilings and cache policy. Preserve each upstream merge SHA and its actual comparison parent according to the project's pinning rules. If ongoing guided work produces the version you want to measure, choose and record that version before exposing the 12 to its workers. Run cohort-wide first attempts before using any of the 20 to repair shared tools.
2. **Use the ordinary entry.** Put lines 1–12 of the companion file in their own intake file and submit it with `python3 llm-dlc/tools/brief_queue.py prove <intake-file>`. Inspect `assembly --batch <ID>` and reopen each report by URL and landed revision. Keep evaluator notes out of the generator, shared hints and worker context. If a cached report exists, retain that fact and use an isolated fresh assessment for a first-attempt result. Submit lines 13–20 separately after the freeze. [Workflow and report commands](https://github.com/pilifs/in-the-loop/blob/a6ad3836282dbeff26cca74806d4982f1d15524b/llm-dlc/project-proof.md)
3. **Grade question choice independently.** Before seeing the workers’ proposals, have a reviewer read each upstream PR and its contemporary tests or documentation. Seal one central consumer requirement, an independent basis, one preservation observation, and a plausible inadequate claim. Allow an explicit non-runtime disposition supported by the diff. Each worker independently freezes its own claim, observer and predicted outcomes before execution. Grade them as covers / partial / misses / justified scope disposition with a written reason. The reviewer may accept an equivalent or better question. A self-assessed case stays labeled as such.
4. **Run three matched arms on the 12 positions.** Use the same agent version, source access, initial information, time and model budget in separate workspaces. **A** uses conventional tests and the original JVMs. **B** adds packaged stock JBMC. **C** uses the full `in-the-loop` route. Use the same neutral, pinned build artifacts or equally available setup attempt for each. Register numerical ceilings before opening results and log model tokens, CPU, elapsed time, memory peak and human interventions. Record shared setup cost once and state how it is attributed in end-to-end totals. An unavailable backend or failed setup keeps its row. Calibrate only on material outside these 12.
5. **Compare like with like.** The end-to-end score counts the useful question each arm actually chose. For engine attribution, also run B and C on the *same* prespecified statement, driver, guard, JAR order, bounds and post-call reachability control where both can attempt it. Record incompatibilities and all timeouts. Require completed unwinding for the bounded claim and original-JVM replay of a proposed refutation on the claimed side. Preserve the stock model JAR identity. On runtime positions, the evaluator seals the common statement before seeing any arm’s answer. Run the matched task after first-attempt reports are sealed. This keeps the common statement out of the cold workers’ context. [Historical qualification protocol](https://github.com/pilifs/in-the-loop/blob/a6ad3836282dbeff26cca74806d4982f1d15524b/lib/benchmark/beyond-jbmc/README.md) · [JBMC’s execution model](https://www.cprover.org/jbmc/)
6. **Repair after the first-attempt ledger closes.** Freeze outcomes for all 12, including blocked or explicitly budget-exhausted positions. Then allow repairs, revised claims or new observers. Append the first blocker, change, cost, new evidence and whether it transferred to another PR. If the two rulings ask different questions, retain both. This comparison estimates the value of adaptation separately from cold yield.

## Positions 13–20 · directed engineering cases

Each exercise uses a real upstream merge with an inspected implementation and focused test. The observations and variants are proposals. Keep a seeded variant in its own local build with its own identity. A disagreement on that build measures the sensitivity of the claim and observer. It says nothing by itself about the upstream merge.

### 13. Commons Lang · prove a signed boundary on both revisions

[apache/commons-lang #1875](https://github.com/apache/commons-lang/pull/1875) · merged 2026-11-15

For a fixed 16-character ASCII string and width 10, does every nonpositive signed 32-bit offset produce the same abbreviation as offset zero? Register the expected text independently and assert it through the public method. Give native and stock JBMC the same caller and symbolic offset.

Use −1 and Integer.MIN_VALUE to discriminate ordinary normalization from overflow. A reachable post-call assertion that deliberately fails must be detected. Replay a counterexample on the exact parent or merge. If string modeling stops, retain the finite witness and the first unsupported operation. [Implementation](https://github.com/apache/commons-lang/blob/8fb5908762d48add7c2666dab9daffd1a63a6f97/src/main/java/org/apache/commons/lang3/StringUtils.java) · [Upstream test](https://github.com/apache/commons-lang/blob/8fb5908762d48add7c2666dab9daffd1a63a6f97/src/test/java/org/apache/commons/lang3/StringUtilsAbbreviateTest.java#L179)

### 14. Commons Collections · observe the iterator that survived a failed edit

[apache/commons-collections #716](https://github.com/apache/commons-collections/pull/716) · merged 2026-07-22

Create a two-element TreeList and retain its iterator. Reject an invalid indexed add or remove. Check the thrown type, unchanged contents, and the next element returned by that same iterator. Record both revisions.

An evaluator-only variant increments the modification count before rejecting the edit. A size-and-exception observer would accept it. A valid structural modification supplies the companion fail-fast control. State the exact history length and construction. [Implementation](https://github.com/apache/commons-collections/blob/fe8eb4989392cb436438978b151aa800b70195b9/src/main/java/org/apache/commons/collections4/list/TreeList.java) · [Upstream test](https://github.com/apache/commons-collections/blob/fe8eb4989392cb436438978b151aa800b70195b9/src/test/java/org/apache/commons/collections4/list/TreeListTest.java#L175)

### 15. Commons Lang · compose a copy contract through a public caller

[apache/commons-lang #1519](https://github.com/apache/commons-lang/pull/1519) · merged 2026-01-25

For the new int-array concat overload with two non-null inputs and a representable, allocatable total size, specify the result length, destination slices and preservation of both sources, including when they alias. Distinguish documented contents from the implementation-derived observation that this code allocates a distinct result.

A wrong second offset challenges ordering. Returning an input on an empty-suffix case preserves contents but changes identity. Ask for a checked array-copy summary with its write region and discharge its preconditions at the caller. Start bounded. Credit an arbitrary-length theorem only when the actual bytecode, arithmetic, allocation assumptions and frame are covered. Record absence of the new overload on the parent. [Implementation](https://github.com/apache/commons-lang/blob/eefe5c88bc54a164380652f8c48c375c0ed2fa31/src/main/java/org/apache/commons/lang3/ArrayUtils.java) · [Upstream test](https://github.com/apache/commons-lang/blob/eefe5c88bc54a164380652f8c48c375c0ed2fa31/src/test/java/org/apache/commons/lang3/ArrayUtilsConcatTest.java#L89)

### 16. Agrona · distinguish failure from failure without mutation

[aeron-io/agrona #385](https://github.com/aeron-io/agrona/pull/385) · merged 2026-10-10

With bounds checking enabled, use a fresh expandable destination with sentinel bytes. Request a copy longer than the source and the current capacity. After the rejection, read the capacity and bytes. Repeat for each tested source overload on a new destination, then perform a valid expanding copy.

Move capacity expansion ahead of source validation in a labeled local control. The exception class stays the same while capacity changes. State buffer kind, bounds-check setting, concrete JVM and expected write region. A proof about a primitive-array surrogate requires a checked connection to the public call. [Implementation](https://github.com/aeron-io/agrona/blob/35faefdf13054e7bf284d6f9982bde51d040c682/agrona/src/main/java/org/agrona/AbstractMutableDirectBuffer.java) · [Upstream test](https://github.com/aeron-io/agrona/blob/35faefdf13054e7bf284d6f9982bde51d040c682/agrona/src/test/java/org/agrona/BufferExpansionTest.java#L57)

### 17. Maven · bind a provider lookup to the deployed class loaders

[apache/maven #12237](https://github.com/apache/maven/pull/12237) · merged 2026-06-13

Call XmlService.read in a fresh JVM with an empty thread-context loader and a provider visible to the API loader. Record the selected provider, defining loader, service resource, parsed element and first failing operation. Repeat with the provider visible only through the context, then with neither path able to find it.

Hold caller and API bytecode fixed while changing only provider visibility. Offer the previous receipt to the changed deployment and require refusal or requalification. Run each topology cold so lazy initialization cannot carry a provider across cases. Report unchanged caller output separately from correct deployment identity. [Implementation](https://github.com/apache/maven/blob/123b43ad1a52783a6a8f825ee62ced6ed31486f5/api/maven-api-xml/src/main/java/org/apache/maven/api/xml/XmlService.java) · [Upstream test](https://github.com/apache/maven/blob/123b43ad1a52783a6a8f825ee62ced6ed31486f5/impl/maven-xml/src/test/java/org/apache/maven/internal/xml/XmlServiceLoadingTest.java#L34)

### 18. Reactor Core · connect callback accounting to Java execution

[reactor/reactor-core #4440](https://github.com/reactor/reactor-core/pull/4440) · merged 2026-11-23

For refCount(1), cancel inside the first onSubscribe, then attach and cancel a second subscriber. Count upstream connects and disconnects at each boundary. Exercise the separate two-actor subscribe/cancel fixture and record the allowed quiescent outcomes (0,0) and (1,1).

A missed disconnect can leave the value trace unchanged. Conversely, an evaluator who requires exactly (1,1) would reject an allowed execution. Identify the Java synchronization and transitions reached by each actor. Keep deterministic reentry, observed stress outcomes and proof of all admitted schedules as separate results. [Implementation](https://github.com/reactor/reactor-core/blob/4879646289bab14c87c9704fa518b1f1cd55152a/reactor-core/src/main/java/reactor/core/publisher/FluxRefCount.java) · [Upstream test](https://github.com/reactor/reactor-core/blob/4879646289bab14c87c9704fa518b1f1cd55152a/reactor-core/src/test/java/reactor/core/publisher/FluxRefCountTest.java#L532) · [Two-actor fixture](https://github.com/reactor/reactor-core/blob/4879646289bab14c87c9704fa518b1f1cd55152a/reactor-core/src/jcstress/java/reactor/core/publisher/FluxRefCountStressTest.java#L51)

### 19. H2 · check write ordering and the durable readback

[h2database/h2database #4572](https://github.com/h2database/h2database/pull/4572) · merged 2026-11-18

Use a tiny MVStore file, commit two versions of a map and identify a retired chunk. Record file writes and force calls during close after a further update. Check that no write before the first force overlaps that extent. Reopen from a new store and read the final value.

The negative control reuses the retired extent early. A successful clean reopen can still pass. Include a non-overlapping write and an allowed post-force write. Report the observed file-channel sequence and the reopened value. A claim about arbitrary power loss would require a qualified storage and failure model. [Implementation](https://github.com/h2database/h2database/blob/9c0bd44d741215871a8600bb7dad21aa7304e687/h2/src/main/org/h2/mvstore/MVStore.java) · [Upstream test](https://github.com/h2database/h2database/blob/9c0bd44d741215871a8600bb7dad21aa7304e687/h2/src/test/org/h2/test/store/TestMVStore.java#L1986)

### 20. Guava · transfer an independent array theorem to a nested search

[google/guava #8850](https://github.com/google/guava/pull/8850) · merged 2026-11-11

For the JRE Ints.indexOf(array, target, fromIndex, toIndex), specify the earliest complete occurrence in the half-open interval, −1 on a miss and fromIndex for an empty needle. Include overlapping candidate matches, repeated values, aliasing and an occurrence ending exactly at toIndex. Exercise the legacy two-argument entry on both sides and the new overload on the merge.

Challenge a last-candidate omission and a certificate transplanted from scalar search. An independent checker must bind the actual nested-loop bytecode, prove termination and preserve both arrays for every legal length before accepting that theorem. If it can only check arrays through a fixed length, publish that bound and the missing rule. This substantive upstream change was mirrored by Google’s Copybara account and was deliberately selected for this guided exercise. [Implementation](https://github.com/google/guava/blob/d0eedd30a2c4f3ac140aefff77444cd2a4beae1c/guava/src/com/google/common/primitives/Ints.java) · [Upstream test](https://github.com/google/guava/blob/d0eedd30a2c4f3ac140aefff77444cd2a4beae1c/guava-tests/test/com/google/common/primitives/IntsTest.java#L183)

## What to publish

| Measure | Counting rule |
| --- | --- |
| Claim adequacy and useful yield | For **each arm**, publish the full 12-row disposition table. Report central question covered, changed implementation reached on the right artifacts, and useful caller-visible evidence for that question. Show raw numerators over 12 and a second denominator for independently classified behavior-changing cases. Count justified zero-proof dispositions separately. |
| Strength, side and scope | For each claim on parent and merge distinguish observed histories, exhaustive finite enumeration, strict symbolic proof within named bounds, an independently checked theorem over a stated family, concrete refutation, and open. Record reachability, heap/frame, history or schedule bounds and trusted assumptions. A protocol model earns a model result. Tie it to real transitions before claiming implementation coverage. |
| Meaning of a refutation | Separately classify a wrong prediction, a documented intentional change, an inadequately bound model or deployment, a seeded control, and a candidate upstream defect. Support the last with an independent requirement and reproduction on the untouched upstream artifacts. Retain unresolved interpretations. |
| Cost and change in capability | Report first attempt, adaptive pass and matched-task runs separately. Include setup failures, waiting, repairs and intervention. Show actual elapsed and compute per useful report with all submitted positions charged. Count cold and warm setup separately. |
| Independent reproducibility | Preselect cases **13, 17, 19 and 20** for a different operator or agent in a clean checkout without the producer’s working state. Rebuild or recover the exact jars, rerun a positive and discriminating control, and compare artifact and statement identities. Record whether the reproduction is by another agent in this project or an external party. Preserve failed attempts. |

The **claim-adequacy challenge** spans the guided cases. Case 16 keeps the exception type while changing receiver state. Case 14 can defer an iterator failure until a third observation beyond an initial two-call history. Case 19 can pass the clean reopen while violating the registered write order. Case 18 admits two correct race outcomes and catches an overstrict oracle. Case 17 challenges evidence from a different deployment. These controls exercise both missed behavior and unjustified rejection.

For a claim of compositional progress, publish the helper contract, its checked evidence, the caller obligation it discharges and the assumptions it introduces. For a stronger assurance claim, identify which layer was independently checked, from solver certificate to bytecode semantics to consumer intent. SAW demonstrates reuse of a proved Java method specification, OpenJML illustrates how frame conditions describe storage a method may change, and the project’s independent checker documents the bytecode families it handles. These are concrete comparison points. [SAW composition](https://galoisinc.github.io/saw-script/1.5/llvm-java-verification-with-saw/compositional-proofs.html) · [OpenJML frame conditions](https://www.openjml.org/tutorial/FrameConditions) · [Local assurance boundary](https://github.com/pilifs/in-the-loop/blob/a6ad3836282dbeff26cca74806d4982f1d15524b/lib/benchmark/trusted-kernel/assurance.md)

**Completion.** Publish the 12 paired-by-PR arm comparisons, eight guided dispositions, four reproduction attempts and a list of remaining gaps linked to a case. Register the useful-report and claim-adequacy definitions before collecting outcomes. The pilot is informative even if no new general proof closes. A larger independently selected cohort and an evaluator outside the project would be the next evidence needed for an industry-wide performance claim.

## Appendix · reproduce the draw

The following are the eligible upstream PR numbers after the exclusion and account filters, sorted numerically. Reapply the seed rule above within each repository. All 20 selected merge identities and the eight guided test anchors were verified against upstream. This brief records selection and source review. No campaign builds, proof results or cost estimates were generated.

- **spring-projects/spring-framework** — 36190, 36487, 36702, 36772, 36813, 36856, 36905, 36919, 36920, 36941, 36965, 37003, 37005, 37203, 37216, 37224, 37225, 37234, 37236, 37254, 37255, 37256, 37259, 37262, 37268, 37272, 37277, 37285, 37292, 37293, 37294, 37295, 37296, 37305, 37307, 37310, 37313, 37318, 37337, 37338, 37343.
- **FasterXML/jackson-core** — 1655, 1675, 1688, 1689, 1690, 1692, 1693, 1694, 1696, 1697, 1698, 1700, 1701, 1702, 1703, 1704, 1706, 1710, 1712, 1715, 1717, 1719, 1723, 1726, 1727, 1729, 1730, 1732.
- **apache/commons-collections** — 731, 742.
- **jhy/jsoup** — 2595, 2597, 2598, 2602, 2604, 2612, 2613, 2615, 2618, 2620, 2635, 2636.
- **resilience4j/resilience4j** — 2506, 2507, 2510, 2522.
- **apache/commons-imaging** — 551, 552, 558.
