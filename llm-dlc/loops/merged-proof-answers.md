# Comparing registered answers across checker revisions

**No proof contradicted a JVM refutation.** The merged checker returned 444 proofs,
220 refutations reproduced by a JVM and 112 open answers across 776 checker sides.
Two further sides were for the JVM alone. No registered side was missing.
The comparison flagged 111 proofs using the [criteria for a second look](#proofs-for-a-second-look).
They are included in the 444 and await review.

The [arithmetic](proof-01-arithmetic-results.md) and [stream](proof-03-stateful-io-results.md)
tables now use `merged`, built from `a9502fa5cfe72169edaa4bdd3bcceb716e726f99`.
The 76 successful jobs were recorded by `1b01ba89bb98d86d9818a51e85db29b094e5b1b3` on 26 December 2026.
The measurements identify one checker binary, SHA-256 `13c2c588cc0e98e13a50bfd10a2aeb58e12ad595e1ce4041332eee54b36a4b23`.
The two readings of the results agreed on every verdict.

## What changed

| Latest stored answer | Proof now | Refuted now | Open now | Total |
|---|---:|---:|---:|---:|
| Proof | 414 | 0 | 4 | 418 |
| Refuted | 0 | 213 | 1 | 214 |
| Open | 30 | 7 | 107 | 144 |
| **Total** | **444** | **220** | **112** | **776** |

| Registered work | Entries | Checker sides | JVM alone | Proof | Refuted | Open | Changed |
|---|---:|---:|---:|---:|---:|---:|---:|
| Arithmetic | 132 | 204 | 0 | 125 | 62 | 17 | 2 |
| Stateful I/O | 501 | 572 | 2 | 319 | 158 | 95 | 40 |
| **Total** | **633** | **776** | **2** | **444** | **220** | **112** | **42** |

A side is the parent, the landing or the comparison of a pair of versions.
Five arithmetic entries restate the same check with typed replay. They share their
answers. The 192 arithmetic sides with an additional step-checked measurement
all repeated their stored verdicts and matched the ordinary pass. The twelve
month sides were measured once. The JVM-only sides repeated their observations.

**Why there are two counts of changes.** The latest valid review of ten I4 sides
left them open. Against that review and the remaining stored answers, 734 checker
sides repeated and 42 changed. Against the preceding full passes, 744 repeated and
32 changed. All ten I4 answers returned to their earlier values. The five proofs
depend on the explicit JVM memory premise.

| Group | Change | Sides |
|---|---|---:|
| L1 default charset | Three proofs and one refutation became open | 4 |
| L1 time limit | One proof became open | 1 |
| U4 formatting and loop reasoning | Open to proof, awaiting joint review | 2 |
| B1, B3, B4, U1, U2, U6 and I1 | Open to proof, including 22 matching the earlier trial counts and one I1 timeout | 23 |
| I4, compared with `review-heap` | Five proofs and five JVM-replayed refutations returned | 10 |
| A5 month controls on the parent | Open to refuted, both repeated by a JVM | 2 |

The 42 changes concern checker coverage, known controls and previously measured
results. None establishes a new defect in a project. Seven findings remain open.
The others record the measured change. Closing that comparison does not certify a proof.

## Each changed side

For stateful I/O, `case/position` gives the one-based position within that case's
frozen list of checks. The side selects the parent or the landing. The findings
link to the old and new receipts. The registered text and inputs stay out of this table.

| Side | Stored → merged | Observation | Finding |
|---|---|---|---|
| A5.n-from-any parent | open → refuted | A JVM repeats the refutation of the intentionally false month rule. The earlier run timed out. | [VF-207](../../verification/findings.md#vf-207-a5n-from-any-parent--a-jvm-confirms-the-month-control) |
| A5.n-last-month parent | open → refuted | A JVM repeats the refutation of the intentionally false month rule. The earlier run timed out. | [VF-206](../../verification/findings.md#vf-206-a5n-last-month-parent--a-jvm-confirms-the-month-control) |
| B1/01 landing | open → proof | The old run exhausted the loop bound. The new proof took 5.07 s. All 348 JVM points agree. | [VF-205](../../verification/findings.md#vf-205-b101-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/02 landing | open → proof | The old run exhausted the loop bound. The new proof took 9.10 s. All 2,148 JVM points agree. | [VF-204](../../verification/findings.md#vf-204-b102-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/03 landing | open → proof | The old run timed out after 240 s. The new proof took 100.59 s. All 1,248 JVM points agree. | [VF-203](../../verification/findings.md#vf-203-b103-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/06 landing | open → proof | The old run exhausted the loop bound. The new proof took 8.01 s. All 2,148 JVM points agree. | [VF-202](../../verification/findings.md#vf-202-b106-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/07 landing | open → proof | The old run timed out after 240 s. The new proof took 30.16 s. All 1,248 JVM points agree. | [VF-201](../../verification/findings.md#vf-201-b107-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/11 landing | open → proof | The old run timed out after 240 s. The new proof took 26.50 s. All 1,248 JVM points agree. | [VF-200](../../verification/findings.md#vf-200-b111-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/15 landing | open → proof | The old run timed out after 240 s. The new proof took 10.88 s. All 1,248 JVM points agree. | [VF-199](../../verification/findings.md#vf-199-b115-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/19 landing | open → proof | The old run exhausted the loop bound. The new proof took 1.37 s. All 2,253 JVM points agree. | [VF-198](../../verification/findings.md#vf-198-b119-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/21 landing | open → proof | The old run exhausted the loop bound. The new proof took 3.91 s. All 9,498 JVM points agree. | [VF-197](../../verification/findings.md#vf-197-b121-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/23 landing | open → proof | The old run left a candidate unresolved and exhausted its time for the loop. The new proof took 8.65 s. All 5,448 JVM points agree. | [VF-196](../../verification/findings.md#vf-196-b123-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/25 landing | open → proof | The old run exhausted the loop bound. The new proof took 1.04 s. All 498 JVM points agree. | [VF-195](../../verification/findings.md#vf-195-b125-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/29 landing | open → proof | The old run exhausted the loop bound. The new proof took 0.36 s. All 2,253 JVM points agree. | [VF-194](../../verification/findings.md#vf-194-b129-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/31 landing | open → proof | The old run exhausted the loop bound. The new proof took 0.55 s. All 9,498 JVM points agree. | [VF-193](../../verification/findings.md#vf-193-b131-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/33 landing | open → proof | The old run exhausted the loop bound. The new proof took 1.27 s. All 5,448 JVM points agree. | [VF-192](../../verification/findings.md#vf-192-b133-landing--the-merged-checker-proves-a-previously-open-claim) |
| B1/35 landing | open → proof | The old run exhausted the loop bound. The new proof took 0.28 s. All 498 JVM points agree. | [VF-191](../../verification/findings.md#vf-191-b135-landing--the-merged-checker-proves-a-previously-open-claim) |
| B3/04 landing | open → proof | The old run timed out after 240 s. The new proof took 26.83 s. All 1,848 JVM points agree. | [VF-190](../../verification/findings.md#vf-190-b304-landing--the-merged-checker-proves-a-previously-open-claim) |
| B4/04 landing | open → proof | The old run timed out after 240 s. The new proof took 22.96 s. All 1,248 JVM points agree. | [VF-189](../../verification/findings.md#vf-189-b404-landing--the-merged-checker-proves-a-previously-open-claim) |
| B4/06 landing | open → proof | The old run exhausted the loop bound. The new proof took 26.41 s. All 3,048 JVM points agree. | [VF-188](../../verification/findings.md#vf-188-b406-landing--the-merged-checker-proves-a-previously-open-claim) |
| B4/10 landing | open → proof | The old run timed out after 240 s. The new proof took 13.41 s. All 6,048 JVM points agree. | [VF-187](../../verification/findings.md#vf-187-b410-landing--the-merged-checker-proves-a-previously-open-claim) |
| I1/06 landing | open → proof | The old run timed out after 240 s. The new proof took 86.27 s. All 1,080 JVM points agree. | [VF-186](../../verification/findings.md#vf-186-i106-landing--the-merged-checker-proves-a-previously-open-claim) |
| I4/06 landing | open → proof | The proof returns with the explicit 64 KiB JVM memory premise. All 65,280 JVM points agree. | [VF-185](../../verification/findings.md#vf-185-i406-landing--the-earlier-cpio-proof-returns) |
| I4/06 parent | open → refuted | A JVM reproduces the refutation again. The sweep also fails at 47,208 of 65,280 points. | [VF-184](../../verification/findings.md#vf-184-i406-parent--the-earlier-cpio-refutation-returns) |
| I4/07 landing | open → proof | The proof returns with the explicit 64 KiB JVM memory premise. All 6,800 JVM points agree. | [VF-183](../../verification/findings.md#vf-183-i407-landing--the-earlier-cpio-proof-returns) |
| I4/07 parent | open → refuted | A JVM reproduces the refutation again. The sweep also fails at 233 of 6,800 points. | [VF-182](../../verification/findings.md#vf-182-i407-parent--the-earlier-cpio-refutation-returns) |
| I4/08 landing | open → refuted | A JVM reproduces the refutation again. The sweep also fails at 4,758 of 6,800 points. | [VF-181](../../verification/findings.md#vf-181-i408-landing--the-earlier-cpio-refutation-returns) |
| I4/08 parent | open → proof | The proof returns with the explicit 64 KiB JVM memory premise. All 6,800 JVM points agree. | [VF-180](../../verification/findings.md#vf-180-i408-parent--the-earlier-cpio-proof-returns) |
| I4/09 landing | open → proof | The proof returns with the explicit 64 KiB JVM memory premise. The single JVM point agrees. | [VF-179](../../verification/findings.md#vf-179-i409-landing--the-earlier-cpio-proof-returns) |
| I4/09 parent | open → proof | The proof returns with the explicit 64 KiB JVM memory premise. The single JVM point agrees. | [VF-178](../../verification/findings.md#vf-178-i409-parent--the-earlier-cpio-proof-returns) |
| I4/10 landing | open → refuted | A JVM reproduces the refutation again. The only point in the sweep also fails. | [VF-177](../../verification/findings.md#vf-177-i410-landing--the-earlier-cpio-refutation-returns) |
| I4/10 parent | open → refuted | A JVM reproduces the refutation again. The only point in the sweep also fails. | [VF-176](../../verification/findings.md#vf-176-i410-parent--the-earlier-cpio-refutation-returns) |
| L1/34 landing | proof → open | The checker stops where the builder returns the JVM default charset. All 1,323 JVM points passed. | [VF-212](../../verification/findings.md#vf-212-l134-landing--the-jvm-default-charset-blocks-the-proof) |
| L1/35 landing | proof → open | The checker stops where the builder returns the JVM default charset. All 188 JVM points passed. | [VF-211](../../verification/findings.md#vf-211-l135-landing--the-jvm-default-charset-blocks-the-proof) |
| L1/36 landing | proof → open | The checker stops where the builder returns the JVM default charset. All 12,400 JVM points passed. | [VF-210](../../verification/findings.md#vf-210-l136-landing--the-jvm-default-charset-blocks-the-proof) |
| L1/37 landing | refuted → open | The checker stops where the builder returns the JVM default charset. The JVM still fails at 146 of 188 points. The earlier counterexample stands. | [VF-209](../../verification/findings.md#vf-209-l137-landing--the-jvm-default-charset-blocks-the-refutation) |
| L1/66 landing | proof → open | The earlier proof took 8.30 s. The new run reached 300 s. All 131,248 JVM points passed. | [VF-208](../../verification/findings.md#vf-208-l166-landing--the-proof-now-reaches-the-time-limit) |
| U1/46 landing | open → proof | The old run exhausted the loop bound. The new proof took 0.88 s. All 4,748 JVM points agree. | [VF-175](../../verification/findings.md#vf-175-u146-landing--the-merged-checker-proves-a-previously-open-claim) |
| U2/59 landing | open → proof | The old run exhausted the loop bound. The new proof took 0.73 s. All 4,748 JVM points agree. | [VF-174](../../verification/findings.md#vf-174-u259-landing--the-merged-checker-proves-a-previously-open-claim) |
| U4/15 landing | open → proof | The former stop at `String.format` is gone. The proof also uses a loop summary. All 746 JVM points passed. | [VF-214](../../verification/findings.md#vf-214-u415-landing--a-proof-across-the-formatting-and-loop-rules) |
| U4/16 landing | open → proof | The former stop at `String.format` is gone. The proof also uses a loop summary. All 17,498 JVM points passed. | [VF-213](../../verification/findings.md#vf-213-u416-landing--a-proof-across-the-formatting-and-loop-rules) |
| U6/10 landing | open → proof | The old run exhausted the loop bound. The new proof took 1.20 s. All 17,498 JVM points agree. | [VF-173](../../verification/findings.md#vf-173-u610-landing--the-merged-checker-proves-a-previously-open-claim) |

One further side in U4 remained open. The old checker ran out of time.
The new observation ended with signal 9 and yielded no decodable answer.
The [job receipt](../../verification/results/2026/12/26/20261226-155039-ask-merged-io-u4-65ff409d/result.json) records one memory-limit kill.
The open result is included in the 107 repeated open answers.

## Proofs for a second look

**Arithmetic.** The first six to inspect are A4.8, A4.9 and A4.10 on the parent
and the landing, each over the entire `long` domain. All 26 previously exposed
proofs repeated with and without step checks. Within the 125 arithmetic proofs,
29 record a cycle and 44 meet the conservative long-sum check. Sixteen are in both
sets. This gives 57 distinct proofs for review. A long input may pass the screen
without using a sum, and a sum may leave no counter of its own.

- The 26 previously exposed sides are `A4.8` both, `A4.9` both, `A4.10` both, `A4.6` both, `A4.7` both, `A5.6` fix, `A5.7` fix, `A5.8` both, `A5.9` both, `A5.11` both, `A5.14` both, `A5.15` both, `A5.16` both, `A5.17` both.
- The 29 cycle sides are `A4.8` both, `A4.9` both, `A4.10` both, `A4.4` both, `A4.5` both, `A4.11` fix, `A4.12` fix, `A4.13` fix, `A4.14` fix, `A4.no-advantage-years` fix, `A5.6` fix, `A5.7` fix, `A5.12` both, `A5.13` both, `A5.14` both, `A5.15` both, `A5.16` both, `A5.17` both.
- The 44 possible long-sum sides are `A4.8` both, `A4.9` both, `A4.10` both, `A1.5` fix, `A1.6` fix, `A1.long-count` fix, `A1.long-definition` fix, `A4.6` both, `A4.7` both, `A5.6` fix, `A5.7` fix, `A5.8` both, `A5.9` both, `A5.10` both, `A5.11` both, `A5.14` both, `A5.15` both, `A5.16` both, `A5.17` both, `A6.1` fix, `A6.addition` fix, `A6.classified` fix, `A6.exact` fix, `A6.unordered` fix, `A7.4` both, `A7.5` both, `A7.6` pair, `A7.9` both.

**Stateful I/O.** In 54 proofs a shortcut counter from the arithmetic work occurs
alongside a loop or array summary. There were no such combinations in their
stored proofs. Eight of the 54 were previously open. Every one has at least
20 matching JVM points. The counters show use in one answer. They cannot
establish that a shortcut was necessary. The 22 with `calls_tried` or `quotients`
merit particular attention. A separate 18 of the 54 recorded `arithmetic_answers`.
The other 14 had neither of these two flags.

| Case | Shortcut and loop or array | Of these, with calls tried or quotients | Of these 54, also with a linear arithmetic answer |
|---|---:|---:|---:|
| B1 | 13 | 6 | 7 |
| B3 | 7 | 5 | 2 |
| B4 | 8 | 5 | 3 |
| I1 | 3 | 0 | 0 |
| I2 | 3 | 1 | 0 |
| I3 | 1 | 1 | 0 |
| L1 | 6 | 1 | 4 |
| L2 | 1 | 0 | 0 |
| L3 | 1 | 0 | 0 |
| T1 | 1 | 0 | 0 |
| T2 | 1 | 0 | 0 |
| T3 | 1 | 0 | 0 |
| T4 | 1 | 1 | 0 |
| T5 | 2 | 2 | 0 |
| U1 | 1 | 0 | 0 |
| U2 | 2 | 0 | 1 |
| U3 | 2 | 0 | 1 |
| **Total** | **54** | **22** | **18** |

The two new U4 proofs deserve a separate check. Their earlier obstacle was the
text produced by `String.format`. The formatting rule in `3828286fa7` was on the
arithmetic branch and the loop work in `4afa8eb0a445` was on the stream branch.
Both changes are present in the merged source. Both answers record loop summaries.
The formatting operation has no dedicated counter in this screen, so the two
findings are additional to the 54. Agreement at sampled points cannot establish
the exception and induction conditions for all inputs.

## Random comparisons

For the arithmetic jobs the profile and seed sets, method counts and question
counts match. The 231 seeds produced 304 profile and seed combinations, 30,400
methods and 99,011 questions. No disagreement with the JVM was reported.
Two exclusions were unchanged. The 135 differences below are changes in counts
within samples. They cannot identify a transition for an individual random claim.

| Answer | Stored | Merged |
|---|---:|---:|
| Verified | 50,362 | 51,800 |
| Violation | 43,409 | 44,007 |
| Open | 5,240 | 3,204 |

| Set | Profile and seed combinations | Different counts | Questions | Open before | Open now |
|---|---:|---:|---:|---:|---:|
| random-arrays | 10 | 5 | 3,598 | 24 | 14 |
| random-calendar | 10 | 9 | 3,775 | 239 | 157 |
| random-collections | 10 | 2 | 3,554 | 4 | 6 |
| random-cut | 18 | 14 | 6,618 | 615 | 77 |
| random-cut-pairs | 12 | 5 | 1,200 | 73 | 74 |
| random-divisors | 10 | 10 | 3,990 | 752 | 680 |
| random-edges | 10 | 5 | 3,683 | 93 | 87 |
| random-ends | 20 | 3 | 7,382 | 38 | 39 |
| random-floats | 10 | 0 | 3,385 | 202 | 202 |
| random-identities | 10 | 1 | 3,123 | 31 | 29 |
| random-inputs | 10 | 4 | 3,981 | 109 | 91 |
| random-library | 10 | 5 | 3,677 | 47 | 47 |
| random-loops | 10 | 10 | 7,377 | 1,485 | 190 |
| random-objects | 10 | 1 | 3,655 | 4 | 3 |
| random-pairs-numbers | 36 | 6 | 3,600 | 71 | 74 |
| random-pairs-programs | 18 | 0 | 1,800 | 105 | 105 |
| random-paths | 10 | 8 | 3,988 | 129 | 144 |
| random-plain | 10 | 3 | 3,692 | 31 | 35 |
| random-strings | 10 | 0 | 3,542 | 59 | 59 |
| random-wide | 10 | 4 | 3,642 | 49 | 45 |
| random-years | 10 | 10 | 3,987 | 750 | 739 |
| random-zeros | 40 | 30 | 15,762 | 330 | 307 |
| **Total** | **304** | **135** | **99,011** | **5,240** | **3,204** |

The [program and interpreter job](../../verification/results/2026/12/26/20261226-155039-ask-merged-programs-programs-d2b063af/result.json)
used the same eleven commands as the earlier pass. It executed 97 tests, up from
94. The fifth command executed 29 in place of 26. All other counts matched.
Every step passed with test evidence.

## Evidence and limits

[Comparison procedure](../../verification/experiments/merged-proofs/README.md).
The private comparison keeps the exact keyed answers, JVM replay evidence and
native statistics. The batch maps and the receipts linked in the two campaign
pages identify each current job. Earlier measurements remain as history.

The stored results were read at `248865874476414e6c0ea3a699ba7d31faffd1db`
with one exception. The earlier B3 job for 20 sides is available only in the
local commit `2157a6e54ddf0e8691677f9ec3d7a3653d509573`. It is absent from
the writer line and `develop`. A reader with only `develop` can reconstruct
the new tables but cannot independently reproduce that part of the historical
comparison. No answer was substituted for it.

## The months output

The [first months job](../../verification/jobs/2026/12/26/20261226-155039-ask-merged-months-a5-months-57ccda79.json)
in `9cf25136eb48` ran its step successfully. It failed the output requirement. The
recipe replaced the word `months` twice, changing both the label and `--part months`.
It wrote `A5-merged` where the job promised `A5-months`. No answer in that work
directory counts in this comparison.

The [regression test](../../verification/experiments/merged-proofs/test_prepare.py)
ran on the issued recipe (SHA-256 `197601b3913607c125ca5b84060072501470c67ada3d738f320c2dcb66eee90a`).
It failed on the part argument. The [corrected recipe](../../verification/experiments/merged-proofs/prepare.py)
changes only the positional label. The same test passed with both ordinary and
step-checked tables as controls. An independent check of the 76 expanded commands
found one mismatch before the correction and none afterwards. The other four
manifests stayed byte-identical. The [record](../regressions/esc-e378f154e0314c4a807ed5a0a2b804fa.json)
keeps the first submission and its demonstration.
