# What the latest proof runs left open, and what to prove next

**For the planner.** This is a handoff of results and open leads, not a list of pull requests. Plan one run that does the most for the product. Treat everything below as a starting point. Check it against the repository as it stands now, and choose, order, defer or decline with a reason. The run that carries out your brief is proof-heavy. It works on Codex Astra 6.2 at max effort, after an Opus setup phase that prepares what your brief names through jobs. For each piece of work, name:
- the claim;
- the oracle or control that could refute it;
- the released bytes it is checked on;
- what setup must hand over;
- what a reader of the published review will learn.

**Handoff · 5 December 2026.** Two runs finished today with results that point somewhere specific. The formal-verification run proved a released Java stream API on its bytecode, with a kernel-checked algebra, and left two clear gaps. The 20-PR proof-transfer study showed where the Proof Workflow loses cases, and listed proof gaps by case. The review-defect register now lists what published reviews found wrong upstream, and some of those regressions are strong enough to confirm on released versions. My first pick is the next formal round. My second is confirming the strongest upstream regressions, because they turn existing evidence into reports a maintainer can act on.

## 1. The next formal round: keep the route that worked, find a new one where it stopped

**What worked.** `formal-verification-opportunities-brief` proved both registered MurmurHash3 callers on Commons Codec 1.14 and 1.15. For every byte array up to eight bytes, every admitted cut and every `int` seed, two updates give the released one-shot hash, and a restart followed by three updates does too. That covers 495 two-update and 165 restart shapes per release. A bytecode transition checker ran over the released mutator and an independent one-shot implementation, and the pinned Lean kernel accepted the 12 reference identities. An independent audit rejected 14 altered evidence sets. [Results](formal-verification-opportunities-brief-results.md)

**Where it stopped:**
- **UTF-8 chunk boundaries (example 341).** The streaming reader and the repaired Commons IO BOM reader returned the expected text on all 5,578 histories, and the deliberately wrong decoder corrupted 5,448. The symbolic interval route still leaves a residual on every full positive claim. The first open selectors are 4 (`f09f9880`) for the stream claims, 0 for the BOM claims, and 3530 for `eof-separate`. The archived strict scalar proofs cover selectors 4–11, and the cumulative strict decisions stand at 98/5,578 (stream), 46/5,578 (BOM) and 3,530/5,578 (separate). The interval route needs a new idea, not more budget. Candidates to weigh: an algebraic decoder-state invariant like the Codec route, an equivalence-class reduction over byte classes, or a proof that splits at the decoder's carry state.
- **lz4-java 1.7.1 and 1.8.0 XXH32 streams.** All 262,144 histories per release matched an independent XXH32. The strict proof from a cold factory stopped at `ClassLoader.loadClass`. The safe factory's cold start took about 134–186 ms in profiling. Decide whether a warm-start proof, a modelled class-loading boundary or a different entry point gives an honest strict claim.

**Where else the route may transfer.** The working pattern is a released streaming API, a one-shot oracle in the same artifact, and an algebra a kernel can check. Look for other streaming hashes, checksums or codecs in libraries this repository already pins, and say which one gives the most new evidence for the least new machinery.

**The class-identity lesson.** The run found that the numbered target and setup compiled the same caller source to different class files, and registered the second identity separately. Keep that check in any new comparison.

## 2. The study's per-case proof gaps

From `java-pr-proof-transfer-20` ([results](java-pr-proof-transfer-20-brief-results.md), *Remaining gaps*). Each has a review under `verification/experiments/java-pr-proof-transfer-20/reviews/`:
- **Agrona #385 (review 16):** the rejection-state guarantee needs evidence for all source overloads and the receiver state at the rejection boundary.
- **H2 #4572 (review 19):** the pre-force extent ordering needs an observed physical sequence, and a storage model for any crash claim. H2's original setup produced no usable JARs, and a build-only task in the study supplied them.
- **Spring #37234's timing and transport (review 01):** the neutral common driver stopped at timing and transport observation.
- **Jackson Core parser and ownership, Commons Imaging allocator (reviews 03, 04, 11):** safe controls kept their broader obligations open.
- **Theorem assumptions (reviews 13, 15 and the Guava review):**
  - the signed abbreviation fixes a string and width;
  - the concat theorem trusts the general JDK copy contract;
  - the Guava theorem uses the matched JRE method, valid bounds and sequential array semantics.

  Say which assumptions can be discharged and which belong in the review's scope.

Reactor #4440's cancellation and concurrent schedules (review 18) belong to the concurrency library brief (below), not here.

## 3. Confirm the strongest upstream regressions

**Registered and ready to confirm.** VF-065 entries 30–32 come from Jackson Core reviews. To confirm each, reproduce on the current branch tip and the latest release, check the tracker and later commits, and check intent where the entry says so:
- **#1818:** after an exact decimal read, `getLongValue()` turns 9007199254740993 into ...992, and turns 2⁶³ into `Long.MAX_VALUE` where the parent signalled overflow.
- **#1693 and #1695:** masking by self-suppression when a stream throws the same exception twice, with a recycler or the original write failure lost on the merge.
- **#1693 cleanup gaps:** two of them, intent open.

**From the register.** `verification/review-candidates.md` (rendered by `review_candidates.py`) lists 80 candidates from 53 reviews. 61 are unclassified, and 25 of those are regression candidates on a merged revision. JUnit #6281's `q1`/`q2` may be a real finding nobody has looked at, since its merge didn't record `after` where the plan predicted. Choose the candidates most likely to be real, released defects. Confirm them on the published versions, record each classification with `review_candidates.py classify`, and prepare a minimal public-API reproduction for each confirmed defect as a VF-065 entry. VF-113 owns the classification of the rest, and this run may take part of it.

**Cheap observations that settle open questions:**
- **Maven #12744:** observe the emitted profile on both revisions, since the review's own next step is "inspect actual emitted profile".
- **Micronaut #14581:** explain why the merged revision threw `RuntimeException` in all three caller claims (more likely the harness).
- **Commons Imaging #551:** show both readings of the 24-byte allowance with their consequences, for the maintainers to choose between.

## 4. Sort the stock JBMC reports that don't reproduce

VF-065's *Candidates to sort*:
- 26 of stock JBMC's 100 reported target failures in the beyond-JBMC campaign did not reproduce on the original JVM;
- stock JBMC reported `ffffffff` as a hexadecimal round-trip failure on Guava 33.4.8-jre that the released JAR doesn't show.

These are candidate defects in a real-world tool. Sort each into the drafted `llm-dlc/loops/jbmc-upstream.md`, or dismiss it as a harness or profile artefact, with evidence. [Campaign results](beyond-jbmc-java-change-verification-campaign-results.md)

## Ownership and constraints

- **Leave to their owners:**
  - concurrency proof machinery and Reactor, Kafka and Netty schedules (`in-the-loop-concurrency-proof-library`);
  - the Kafka campaign (`apache-kafka-30-pr-project-affinity`);
  - continuous intake (`in-the-loop-continuous-merged-pr-verific`);
  - the workflow's first-attempt fixes and the reassessment of Spring #37234, jsoup #2595 and Resilience4j #2510 (`pr-first-attempt-evidence`);
  - the queued single-PR cases Commons Lang #1519 and Reactor #4440.
- **Protected records:** the study's frozen first-attempt ledger (batch `ad6115c77bb8…`) may be read, never rerun or rewritten. Add new work as named successor assessments.
- **The user's preferences:**
  - advance the product rather than add evaluation rigour, so no sealing, blinding, independent graders or external evaluators;
  - one model per run;
  - nothing outward-facing, because an agent prepares reports and the user files them.
- **Setup** goes through jobs (`/run-setup`), and proofs go through the queue's jobs.
