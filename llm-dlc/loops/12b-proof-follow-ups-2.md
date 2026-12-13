---
queue.kind: product
queue.client: codex
queue.model: gpt-6.3-astra
queue.effort: max
queue.session: new
queue.proofMode: single-parent
queue.prompt: aspirational-product
queue.setup: none
queue.generate: none
---

# 12b · Finish the proof follow-ups without the stopped Codec Lean proof

**Successor to [12 · proof-follow-ups](proof-follow-ups-brief.md), at the user's word (2026-12-13).** Brief 12's domain run was stopped by the provider's filter at 13:07 UTC on 2026-12-13 (VF-061, stop 21). The case it was working on is held and stays unfinished. This brief finishes the rest of 12 in a **new** Codex session: Jackson Core #1818's release confirmation, and lz4-java #181 **at JVM level only**. Keep 12's queue entry, its held state, its spend and its records as they are. Name this entry `proof-follow-ups-2`, with 12 as its predecessor.

## What is out of scope, and must stay out

- **The held case.** 12's section 1, *Establish the stripe boundary on Commons Codec*: the XXH32 relation, Lean kernel obligations, the bytecode binding and the certificate for Codec 1.13/1.14. Do not attempt it again, in whole or in part.
- **Any Lean, kernel or solver proof about checksum algebra**, for Codec or lz4 alike. That includes 12's section 2 transfer of the relation to lz4-java, the warm-factory premise proof, the XXH32 transition checker, and its matched monolithic-versus-transition comparison. "Lean over bytecode-level checksums" is the pattern in the lead-up to this stop and to the 2026-11-24 cluster.
- **The stopped session and its content.** Do not open, resume, fork or compact `d338b519-2940-401f-ae58-7a6af38bc9dc` or `abaf5e8b-2258-41fb-b177-52fb6a14dcb7`, and do not read their transcripts, handovers or run summaries. Do not reuse the stopped turn's partial adapters or scripts; the committed and landed evidence below is what carries over.

**Evidence that already landed, and may be cited as it stands.** Do not extend it into a proof:

- `e6f6587239b1` (`qxuxomxn`), *Register Codec XXH32 histories and controls*: the JVM census (65,536 mismatches on Codec 1.13, all at exactly 16 bytes; Codec 1.14 matched the scalar on all 262,144 histories).
- `6d86a0e227a1` (`qsttxtws`), *Pin the new Jackson 2.x tip*.

## What to finish

### A. Jackson Core #1818: confirm the decimal history on shipped versions

Do 12's section 3 as written: one named successor assessment, `python3 llm-dlc/tools/brief_queue.py prove https://github.com/FasterXML/jackson-core/pull/1818 --reassess release-confirm-1`.

- **Sides.** Bind 2.22.4, 2.23.0, **2.23.1** (setup J16: Central's newest 2.x release; its classes are signed GOODSIG, its commit is not pinned), the original parent `fe1625a9` and merge `dfd3a5f6`, and the 2.x tip. Use the newer tip pinned in `qsttxtws` alongside the dated `b144204f`, keeping both labelled.
- **Calls.** Use a fresh public parser for each call order. Compare integral decimal literals against `new BigDecimal(text).longValueExact()`: exact 2⁵³, a representable in-range neighbour near the upper limit, `9007199254740993.0`, `9223372036854775808.0`, direct long access, and the original float→double repair.
- **Setup finding J11.** Released 2.22.4 throws `IllegalStateException: cannot get BigInteger from current parser state` on the #1814 history (`getNumberType()`, `getDoubleValue()`, `getBigIntegerValue()` of `123456789012345678901234567890`). Observe it in your own job and record it as a result, keeping it separate from the #1818 getter rows.
- **Upstream.** Check later commits, release notes and the tracker. Update VF-065 entry 30 (`RC-f640fc9808`, `RC-ec0cc6d6f6`) through `review_candidates.py classify` as 12 describes. Filing is the user's decision.

### B. lz4-java #181: JVM evidence only

Register and assess the proposal with `python3 llm-dlc/tools/brief_queue.py prove https://github.com/lz4/lz4-java/pull/181`, on base `a9c1b3a7`, mask-only `0c20de6d` and head `d0106013`, plus the published 1.7.1 and 1.8.0 JARs (labelled separately from builds of the pins).

The evidence is **original-JVM execution**: upstream tests, public callers, file round-trips and replays. Do not use Lean, kernel obligations or symbolic proofs.

1. **The `Checksum` view.** On each side, run a public caller that alternates updates and resets through the view and the underlying stream. Compare the view to `Integer.toUnsignedLong(stream.getValue())` and to example 649's independent scalar. Use a nonzero high nibble, with a zero high nibble as the control, and both a one-byte `update(int)` and a sliced-array update.
2. **The default block format.** Fix a payload whose checksum at the writer's own seed has a nonzero high nibble. Read the checksum independently from the emitted block header and compare it to the masked scalar. Cross-read old and proposed files in both directions, checking the complete unpacked bytes. Exercise a deliberately wrong header and the mask-only intermediate revision, to show a reader detects a compatibility break.
3. **The two head failures (setup J17).** At head `d0106013`, `LZ4BlockStreamingTest.testDoubleClose` and `testConcatenationOfSerializedStreams` fail with "Stream is corrupted" (`LZ4BlockInputStream.refill`, line 261). At base and mask-only, all 102 tests pass. Head is the only side whose default LZ4Block streams wrap the checksum in `Drop4BitsChecksum`.
   - Reproduce each failure with the smallest standalone public-API caller on the JVM.
   - Say whether it is a compatibility break the proposal introduces, a property of the native provider (J15), or a test artifact.
   - If it holds as a defect of the proposal, prepare a VF-065 candidate with the artifact coordinates, expected and actual values, and one command. The repository is archived and the proposal was never merged; the user decides whether anything is filed.
4. **Provenance on every row.** State the constructor, compressor, checksum and native-library origins for each observation. Keep builds of the pins apart from published release bytes.

## Inputs

**No setup phase.** Use 12's setup record and receipts (in `proof-follow-ups-brief.md`, *Setup record*):

- `lz4-pr181` at tests-run (`c197432e29be`, 348 tests);
- `jackson-releases` (`7f3522d8edcb`) and `jackson-tip` (`e7ed9bceaf19`);
- the reused lz4 1.7.1/1.8.0 receipt `f6a03a02680d`;
- the reused #1818 pair receipt `dd447998c355`.

`codec-xxh32` (`d84d027353e7`) belongs to the held case; leave it unused. If a missing input appears mid-proof (for example 2.23.1's commit), use `/run-setup` (`setup.py add`) as the setup record says.

## How to work

- **Mode.** Single-parent: register and prove both assessments directly in this workspace. Do not delegate, fork or wait for a round.
- **Jobs and publication.** Use ordinary queued jobs, the landed event-driven commit and the review publication paths. Preserve the first observed outcome of every job, and price unsuccessful attempts.
- **If the provider's filter stops a turn.** Stop. Record it under VF-061 with its lead-up. Do not retry, rephrase or move the work to another model or client. Leave the affected assessment unfinished, and finish the other one if it is independent.

## Stopping point

Publish `llm-dlc/loops/proof-follow-ups-2-results.md` with one row per caller, side and premise. It should:

- publish both reviews: lz4-java #181 (new) and Jackson #1818 under `release-confirm-1`;
- link their jobs and local reproductions, re-read each publication receipt from a second workspace, and record the readback;
- carry a **held** row for 12's Codec stripe-boundary proof, pointing to VF-061 stop 21 and the landed census `e6f6587239b1`, with no conclusion beyond that census;
- state which of 12's stopping-point conditions this brief leaves unmet, and why (the checksum outcome needed the held proof).
