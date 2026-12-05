# Streaming across chunk boundaries and reset

**Commons Codec 1.14 and 1.15 satisfy the registered two-update and restart properties.** The proof covers arbitrary contents of arrays through eight bytes, every admitted cut and every Java int seed. Both calls to `end()` equal the released one-shot hash. C03 also preserves the entire input. Independent clean jobs reopened the exact setup caller, release classes and formulas.

The original registrations cover example 341, two Commons Codec release bindings and two lz4-java release bindings. Each numbered entry and case review below leads to the actual job, exact inputs, caller and independent control.

Both lz4-java releases completed all **262,144 registered JVM histories per release**. The caller used the generated JavaSafe class. It compared the prefix, post-reset empty digest and both final reads with the independent scalar XXH32 oracle and checked both framed input arrays.

The stream reader and Commons IO repair returned the original UTF-16 units and repeated EOF for all 5,578 registered histories. Splitting é between its two bytes exposed the repository’s per-chunk decoder. It returned `fffdfffd` where the stream reader returned `00e9`. Both returned EOF again. The constructed fixture finding reaches the register as `RC-f9513f7408`.

- [Example 341 streaming reader and the deliberately incorrect per-chunk sibling](../../verification/projects/pilifs/in-the-loop/fixtures/341-utf8-reader-and-per-chunk-decoder/review.md)
- [[IO-893] Rebuild the BOM buffer when resetting without a mark](../../verification/projects/apache/commons-io/879/16bcc65a493123dfc1eeba7b3943a69acf03e47c-4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce/assessments/stream-partitions/review.md)
- [Streaming MurmurHash3 across updates and restart](../../verification/projects/apache/commons-codec/releases/af7b94750e2178b8437d9812b28e36ac87a455f2-c89d2af770f05457fbefa5fb4713c888bf177fb2/assessments/stream-partitions/review.md)
- [Streaming XXH32 across every partition through 17 bytes](../../verification/projects/lz4/lz4-java/releases/45639f68a3c46df4ddb17ec28ce05738272e3349-78eae489e8163e4df56735a79dd8ef9c4f4ec056/assessments/stream-partitions/review.md)

## Original claims and methods

| Numbered target and release or fixture | Whole-domain JVM or bounded caller observations | Strict monolith | Additional method and first remaining obligation |
|---|---|---|---|
| 341 · `eof-bom` | 5,578 histories, 0 disagree | open — timed-out | covered on the finite original JVM domain. Native intervals established 0/5,578 selectors. First open [0,1) |
| 341 · `eof-separate` | 5,578 histories, 0 disagree | java.lang.String.<init>(byte[], int, int, java.nio.charset.Charset) at chunks.Decoder.decode:9 | covered on the finite original JVM domain. Native intervals established 3,530/5,578 selectors. First open [3530,5578) |
| 341 · `eof-stream` | 5,578 histories, 0 disagree | open — timed-out | covered on the finite original JVM domain. Native intervals established 46/5,578 selectors. First open [4,12) |
| 341 · `units-bom` | 5,578 histories, 0 disagree | open — timed-out | covered on the finite original JVM domain. Native intervals established 0/5,578 selectors. First open [0,1) |
| 341 · `units-separate` | 5,578 histories, 5448 disagree | violation | refuted on original JVM at selector 3 |
| 341 · `units-stream` | 5,578 histories, 0 disagree | unverifiable — the engine did not finish within the time limit | covered on the finite original JVM domain. Native intervals established 46/5,578 selectors. First open [4,12) |
| 648 · `chunks-1-14` | 990 histories | unverifiable — the engine did not finish within the time limit | bounded caller established by released bytecode transitions. checked transitions and caller, 495 public input shapes with symbolic bytes and seed |
| 648 · `chunks-1-15` | 990 histories | unverifiable — the engine did not finish within the time limit | bounded caller established by released bytecode transitions. checked transitions and caller, 495 public input shapes with symbolic bytes and seed |
| 648 · `resetthree-1-14` | 990 histories | unverifiable — the engine did not finish within the time limit | bounded caller established by released bytecode transitions. checked transitions and caller, 165 public input shapes with symbolic bytes and seed |
| 648 · `resetthree-1-15` | 990 histories | unverifiable — the engine did not finish within the time limit | bounded caller established by released bytecode transitions. checked transitions and caller, 165 public input shapes with symbolic bytes and seed |
| 649 · `history-1-7-1` | 262,144 histories | java.lang.ClassLoader.loadClass(java.lang.String) at net.jpountz.xxhash.XXHashFactory.classInstance:164 | covered on the finite original JVM domain. Native intervals established 0/262,144 selectors. First open [0,1) |
| 649 · `history-1-8-0` | 262,144 histories | java.lang.ClassLoader.loadClass(java.lang.String) at net.jpountz.xxhash.XXHashFactory.classInstance:166 | covered on the finite original JVM domain. Native intervals established 0/262,144 selectors. First open [0,1) |

## Reproduction and cost

Reopen the original UTF-8 claim with `python3 examples/tools/targets/workflow_handoff.py handoff 341 --claim claims/eof.json --markdown`. Use `handoff 648 --markdown` for MurmurHash3 and `handoff 649 --markdown` for XXH32. Reopen the collector bytes and regenerate the per-comparison reviews with `python3 verification/experiments/formal-verification-opportunities/review.py`.

[Every per-arm verdict, exact residual interval and first attempt](../../verification/experiments/formal-verification-opportunities/comparison.json) · [Measured costs, including retries](../../verification/experiments/formal-verification-opportunities/costs.csv) · [Original frozen registration](../../verification/experiments/formal-verification-opportunities/registration.json) · [Exact setup-caller rebinding](../../verification/experiments/formal-verification-opportunities/setup-caller.json)

One CPU, 4 GiB and a 600-second envelope were registered per arm. The cost table reports queue wait, export and setup, JVM or checker invocation, solver calls and seconds when emitted, step CPU and runner-sampled process-tree peak bytes. The whole elapsed column includes pipeline preparation. Runs above 600 whole seconds are marked over budget. The memory measurement column identifies cgroup memory.peak or the fallback RSS measure for each job. OS page-cache temperature and authoring time are unknown. No reusable speed or memory claim is made.

<details><summary>Matched methods on each original release or fixture</summary>

| Original row | Method and trial | Measured result | Whole seconds |
|---|---|---|---:|
| `chunks-1-14` | strict monolith (whole-setup) | [unverifiable](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073811-formal-stream-whole-monolith-chunks-1-14-b69d79f9/result.json) | 589 |
| `chunks-1-14` | released state transitions (setup-class) | [checked transitions and caller, 495 input shapes](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070639-formal-stream-setup-transition-chunks-1-74238272/result.json) | 110 |
| `chunks-1-14` | crossing and restart only (setup-class) | [established](../../verification/experiments/formal-verification-opportunities/receipts/20261205-072043-formal-stream-receiv-pilot-chunks-1-14-se-3a7ddf28/result.json) | 94 |
| `chunks-1-14` | released JVM (setup-class) | [observed, 990 histories](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070639-formal-stream-setup-jvm-chunks-1-14-2716370e/result.json) | 46 |
| `chunks-1-15` | strict monolith (whole-setup) | [unverifiable](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073811-formal-stream-whole-monolith-chunks-1-15-c1f91039/result.json) | 589 |
| `chunks-1-15` | released state transitions (setup-class) | [checked transitions and caller, 495 input shapes](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070639-formal-stream-setup-transition-chunks-1-a5438979/result.json) | 112 |
| `chunks-1-15` | crossing and restart only (setup-class) | [established](../../verification/experiments/formal-verification-opportunities/receipts/20261205-072043-formal-stream-receiv-pilot-chunks-1-15-se-e7c63de2/result.json) | 97 |
| `chunks-1-15` | released JVM (setup-class) | [observed, 990 histories](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070639-formal-stream-setup-jvm-chunks-1-15-280bcc56/result.json) | 48 |
| `resetthree-1-14` | strict monolith (whole-setup) | [unverifiable](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073811-formal-stream-whole-monolith-resetthree-55d71e17/result.json) | 589 |
| `resetthree-1-14` | released state transitions (setup-class) | [checked transitions and caller, 165 input shapes](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070639-formal-stream-setup-transition-resetthre-301056ae/result.json) | 111 |
| `resetthree-1-14` | released JVM (setup-class) | [observed, 990 histories](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070639-formal-stream-setup-jvm-chunks-1-14-2716370e/result.json) | 46 |
| `resetthree-1-15` | strict monolith (whole-setup) | [unverifiable](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073811-formal-stream-whole-monolith-resetthree-2612be60/result.json) | 589 |
| `resetthree-1-15` | released state transitions (setup-class) | [checked transitions and caller, 165 input shapes](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070639-formal-stream-setup-transition-resetthre-ffabdd12/result.json) | 111 |
| `resetthree-1-15` | released JVM (setup-class) | [observed, 990 histories](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070639-formal-stream-setup-jvm-chunks-1-15-280bcc56/result.json) | 48 |
| `history-1-7-1` | strict monolith (first) | [unverifiable](../../verification/experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-monolith-history-1-7-436a0eec/result.json) | 136 |
| `history-1-7-1` | symbolic cut intervals (first) | [open, 0/262144 selectors](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070248-formal-stream-method-ranges-history-1-7-1-10cbc4d4/result.json) | 70 |
| `history-1-7-1` | released JVM (first) | [observed, 262,144 histories](../../verification/experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-history-1-7-1-4916298c/result.json) | 140 |
| `history-1-7-1` | compiled coordinate correspondence (selector-prefix) | [checked selector mapping, 262,144 triples](../../verification/experiments/formal-verification-opportunities/receipts/20261205-075307-formal-stream-compil-mapping-history-1-7-c9a14944/result.json) | 43 |
| `history-1-8-0` | strict monolith (first) | [unverifiable](../../verification/experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-monolith-history-1-8-31318cd4/result.json) | 71 |
| `history-1-8-0` | symbolic cut intervals (first) | [open, 0/262144 selectors](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070248-formal-stream-method-ranges-history-1-8-0-8405141c/result.json) | 86 |
| `history-1-8-0` | released JVM (first) | [observed, 262,144 histories](../../verification/experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-history-1-8-0-1e7d2dff/result.json) | 139 |
| `history-1-8-0` | compiled coordinate correspondence (selector-prefix) | [checked selector mapping, 262,144 triples](../../verification/experiments/formal-verification-opportunities/receipts/20261205-075307-formal-stream-compil-mapping-history-1-8-d63f6a4d/result.json) | 49 |
| `units-stream` | strict monolith (whole-job) | [unverifiable](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073811-formal-stream-whole-monolith-units-strea-c070a35c/result.json) | 589 |
| `units-stream` | symbolic cut intervals (whole-job) | [open, 46/5578 selectors](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073811-formal-stream-whole-ranges-units-stream-851cbb27/result.json) | 587 |
| `units-stream` | released JVM (first) | [observed, 5,578 histories](../../verification/experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-stream-61f616af/result.json) | 141 |
| `eof-stream` | strict monolith (whole-job) | [open](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073811-formal-stream-whole-monolith-eof-stream-6007a47c/result.json) | 590 |
| `eof-stream` | symbolic cut intervals (whole-job) | [open, 46/5578 selectors](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073811-formal-stream-whole-ranges-eof-stream-44ab4e18/result.json) | 587 |
| `eof-stream` | released JVM (first) | [observed, 5,578 histories](../../verification/experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-stream-61f616af/result.json) | 141 |
| `units-bom` | strict monolith (whole-job) | [open](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073811-formal-stream-whole-monolith-units-bom-09530a7a/result.json) | 590 |
| `units-bom` | symbolic cut intervals (whole-job) | [open, 0/5578 selectors](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073811-formal-stream-whole-ranges-units-bom-fec0b0ad/result.json) | 587 |
| `units-bom` | released JVM (first) | [observed, 5,578 histories](../../verification/experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-bom-1c749493/result.json) | 142 |
| `eof-bom` | strict monolith (whole-job) | [open](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073811-formal-stream-whole-monolith-eof-bom-4ccaf887/result.json) | 591 |
| `eof-bom` | symbolic cut intervals (whole-job) | [open, 0/5578 selectors](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073811-formal-stream-whole-ranges-eof-bom-5ecfed2b/result.json) | 587 |
| `eof-bom` | released JVM (first) | [observed, 5,578 histories](../../verification/experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-bom-1c749493/result.json) | 142 |
| `eof-separate` | strict monolith (first) | [unverifiable](../../verification/experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-monolith-eof-separat-7fcafcad/result.json) | 140 |
| `eof-separate` | symbolic cut intervals (isolated-map) | [open, 3530/5578 selectors](../../verification/experiments/formal-verification-opportunities/receipts/20261205-072131-formal-stream-map-re-ranges-eof-separate-75f2e6d7/result.json) | 108 |
| `eof-separate` | released JVM (first) | [observed, 5,578 histories](../../verification/experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-separate-2aa9c4a8/result.json) | 111 |
| `units-separate` | strict monolith (first) | [violation](../../verification/experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-monolith-units-separ-d830088a/result.json) | 69 |
| `units-separate` | released JVM (first) | [observed, 5,578 histories](../../verification/experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-separate-2aa9c4a8/result.json) | 111 |

</details>

## What remains at the UTF-8 guard

- `units-stream` first leaves selector 4 open, word bytes `f09f9880`, mask 0. The interval ends before 12. The original JVM returned units `d83dde00` and second EOF `true`. See the exact residual intervals and checker output in the linked method row.
- `eof-stream` first leaves selector 4 open, word bytes `f09f9880`, mask 0. The interval ends before 12. The original JVM returned units `d83dde00` and second EOF `true`. See the exact residual intervals and checker output in the linked method row.
- `units-bom` first leaves selector 0 open, word bytes `empty`, mask 0. The interval ends before 1. The original JVM returned units `empty` and second EOF `true`. See the exact residual intervals and checker output in the linked method row.
- `eof-bom` first leaves selector 0 open, word bytes `empty`, mask 0. The interval ends before 1. The original JVM returned units `empty` and second EOF `true`. See the exact residual intervals and checker output in the linked method row.
- `eof-separate` first leaves selector 3530 open, word bytes `f09f9880f09f9880f09f9880`, mask 0. The interval ends before 5578. The original JVM returned units `d83dde00d83dde00d83dde00` and second EOF `true`. See the exact residual intervals and checker output in the linked method row.

The archived strict scalar proofs still cover selectors 4 through 11 on their verified original bindings. Including them and all checked leaves from earlier attempts gives a separate cumulative view. Each attempt keeps its own cost and checker identity.

- `units-stream` retains 98/5,578 strict selector decisions. The first residual is selector 14, word bytes `41c3a9`, mask 0. [Historical scalar proof](../../examples/341-utf8-chunk-boundaries/records/native-selectors/stream/20261120T220835Z-b4d41ec7/tasks/four-byte-units-stream/result.json)
- `eof-stream` retains 98/5,578 strict selector decisions. The first residual is selector 18, word bytes `41f09f9880`, mask 0. [Historical scalar proof](../../examples/341-utf8-chunk-boundaries/records/native-selectors/stream/20261120T220835Z-b4d41ec7/tasks/four-byte-eof-stream/result.json)
- `units-bom` retains 46/5,578 strict selector decisions. The first residual is selector 14, word bytes `41c3a9`, mask 0. [Historical scalar proof](../../examples/341-utf8-chunk-boundaries/records/native-selectors/bom/20261120T220835Z-ad684965/tasks/four-byte-units-bom/result.json)
- `eof-bom` retains 46/5,578 strict selector decisions. The first residual is selector 14, word bytes `41c3a9`, mask 0. [Historical scalar proof](../../examples/341-utf8-chunk-boundaries/records/native-selectors/bom/20261120T220835Z-ad684965/tasks/four-byte-eof-bom/result.json)
- `eof-separate` retains 3,530/5,578 strict selector decisions. The first residual is selector 3530, word bytes `f09f9880f09f9880f09f9880`, mask 0. [Historical scalar proof](../../examples/341-utf8-chunk-boundaries/records/native-selectors/separate/20261120T220835Z-adf4f36a/tasks/four-byte-eof-separate/result.json)

## Controls and first operations

- Codec 1.14 independently loaded the original and each altered archive. Original: `digest 75343a21 reference 75343a21 chunks true reset true`. Stale restart: `digest dc6e6acc reference 75343a21 chunks true reset false`. Corrupted high byte: `digest d804b2f2 reference 75343a21 chunks false reset false`. [Original and altered public calls](../../verification/experiments/formal-verification-opportunities/receipts/20261205-071653-formal-stream-clean-controls-chunks-1-14-38f9b604/result.json)
- Codec 1.15 independently loaded the original and each altered archive. Original: `digest 75343a21 reference 75343a21 chunks true reset true`. Stale restart: `digest dc6e6acc reference 75343a21 chunks true reset false`. Corrupted high byte: `digest d804b2f2 reference 75343a21 chunks false reset false`. [Original and altered public calls](../../verification/experiments/formal-verification-opportunities/receipts/20261205-071653-formal-stream-clean-controls-chunks-1-15-7fa0f0fe/result.json)
- lz4-java 1.7.1 detected a stale reset at selector 0 and the missing stripe byte at selector 49,152. The false assertion was reached after a normal return. Flipping the factory's own equality check threw before the receiver was returned. The cold safe factory took 133.729 ms in the profiling launch, and the subsequent single stripe history took 18.693 ms. Factory startup was 3.57% of the separately measured census JVM invocation. This sample supplies no basis for a shared-startup performance claim. [Factory and caller controls](../../verification/experiments/formal-verification-opportunities/receipts/20261205-071653-formal-stream-clean-controls-history-1-7-fa1ad843/result.json)
- lz4-java 1.8.0 detected a stale reset at selector 0 and the missing stripe byte at selector 49,152. The false assertion was reached after a normal return. Flipping the factory's own equality check threw before the receiver was returned. The cold safe factory took 186.169 ms in the profiling launch, and the subsequent single stripe history took 22.973 ms. Factory startup was 5.62% of the separately measured census JVM invocation. This sample supplies no basis for a shared-startup performance claim. [Factory and caller controls](../../verification/experiments/formal-verification-opportunities/receipts/20261205-071653-formal-stream-clean-controls-history-1-8-f7f1e8e1/result.json)
- The EOF-only control returned correct text on all 5,578 histories and reported another character on all 5,578 subsequent reads. [Second-read control](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070248-formal-stream-method-controls-units-strea-45fff1a5/result.json)

## What the receiver proof checks

The class-file interpreter executes the released mutator and the independent static one-shot implementation, including their transitively called helpers. A receiver prestate binds the 32-bit accumulator, count modulo 2³², ordered live bytes and allocated buffer identity. Dead cells may retain old bytes. The proof checks empty updates, partial buffers, completion across a call, direct blocks, tails, bounds, repeated nonmutating finalization and the caller’s original guard exits. C03 also binds the caller’s explicit whole-array frame. C04 registers restart and two digest reads.

The finite shape enumeration leaves every payload byte and seed symbolic. JVM allocation and bootstrap classes in the prepared JDK, bounded byte-array clone and checked arraycopy, fixed-width arithmetic, the pinned solver and the Lean kernel are the trusted boundary. The archived SMT input and solver output identify each universal equality. The standalone pilot receipts record crossing and restart independently of the comparison at the public caller.

- Kernel confirm-setup · open. [Original attempt](../../verification/experiments/formal-verification-opportunities/receipts/20261205-071653-formal-stream-clean-kernel-chunks-1-15-5565e9fd/result.json)
- Kernel kernel-identity · open. [Original attempt](../../verification/experiments/formal-verification-opportunities/receipts/20261205-074448-formal-stream-kernel-kernel-chunks-1-15-22aca63e/result.json)
- Kernel kernel-congruence · established. [Original attempt](../../verification/experiments/formal-verification-opportunities/receipts/20261205-081430-formal-stream-kernel-kernel-chunks-1-15-af3f598a/result.json)

## Prior inputs and first attempts

- UTF-8 reuses the original example 341 source, oracle, JDK 21 classpath and the repair JAR with digest `a9c4200fce16`. Only the BOM subject loads that JAR. The streaming and per-chunk subjects are repository fixtures. The old data already identified 5,448 text mismatches in the per-chunk decoder.
- Codec reuses the 1.14 and 1.15 release JARs, original Incremental source, archived Lean model and kernel receipt. The historical 120-second timeouts belong to 1.15. The first numbered caller class and the setup class differed. The release-pair target also keeps the first single-side packets in each collector’s numbered-replay archive, with their actual oracle and JVM diagnostics. Separate registrations retain the two first attempts. The exact setup-class arm requires class digest `2b190de09b60`.
- XXH32 builds on the setup’s digest-checked release JARs and its published empty vector. No prior partition proof was supplied. The authored family has two seeds, 18 lengths and one deterministic payload per length. Arbitrary payloads and seeds are outside it.
- The four offline readiness receipts were ready. The first UTF-8 and XXH32 task jobs nevertheless failed on test-count promises attached to preparation-only steps. The published checker intake uses the offline receipt and release digests. The original task failures and earlier Codec setup attempts remain recorded. The Codec JAR signatures were verified. The Git commits and lz4 tags have the signature statuses in the lock and are identified here by their exact IDs.

[Setup record](../../verification/setups/formal-verification-opportunities/setup-record.json) · [Input lock](../../verification/setups/formal-verification-opportunities/input-lock.json) · [Collector commits and full archived outputs](../../verification/experiments/formal-verification-opportunities/collected.json)


[Original UTF-8 classpaths and census](../../examples/341-utf8-chunk-boundaries/records/partitions.json) · [Earlier Codec 1.15 checker rows](../../verification/beyond-jbmc/qualified/C03-C04/results.json.gz) · [Original Lean kernel receipt](../../verification/beyond-jbmc/assurance/codec-sequence/receipt.json)

## Retained failed jobs

Each first attempt has its original collector packet. The repaired range observer disabled JVM performance counters. The final public replay validates both releases through one structured oracle. The first clean audit withheld the open kernel bridge; the next started before the collector committed the corrected kernel result. The successful audit instead takes 27 committed input packets by digest.

- [20261205-070248-formal-stream-method-ranges-eof-separate-10b8a12e](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070248-formal-stream-method-ranges-eof-separate-10b8a12e/result.json) · ranges eof-separate
- [20261205-072638-formal-stream-number-replay-chunks-1-14-63fcf1a3](../../verification/experiments/formal-verification-opportunities/receipts/20261205-072638-formal-stream-number-replay-chunks-1-14-63fcf1a3/result.json) · Execute original numbered replay
- [20261205-072638-formal-stream-number-replay-chunks-1-15-ff1d96d7](../../verification/experiments/formal-verification-opportunities/receipts/20261205-072638-formal-stream-number-replay-chunks-1-15-ff1d96d7/result.json) · Execute original numbered replay
- [20261205-072638-formal-stream-number-replay-history-1-7-1-ff3b6820](../../verification/experiments/formal-verification-opportunities/receipts/20261205-072638-formal-stream-number-replay-history-1-7-1-ff3b6820/result.json) · Execute original numbered replay
- [20261205-072638-formal-stream-number-replay-history-1-8-0-380a57f1](../../verification/experiments/formal-verification-opportunities/receipts/20261205-072638-formal-stream-number-replay-history-1-8-0-380a57f1/result.json) · Execute original numbered replay
- [20261205-073258-formal-stream-struct-replay-history-1-8-0-6efca521](../../verification/experiments/formal-verification-opportunities/receipts/20261205-073258-formal-stream-struct-replay-history-1-8-0-6efca521/result.json) · Execute original numbered replay
- [20261205-074448-formal-stream-indepe-reopen-955294de](../../verification/experiments/formal-verification-opportunities/receipts/20261205-074448-formal-stream-indepe-reopen-955294de/result.json) · Independently qualify both bindings and replay the falsifiers
- [20261205-081430-formal-stream-audit-reopen-7b69c0a6](../../verification/experiments/formal-verification-opportunities/receipts/20261205-081430-formal-stream-audit-reopen-7b69c0a6/result.json) · Independently qualify both bindings and replay the falsifiers

## Stopping point

**Product outcome reached for the bounded caller.** A fresh proof of the exact setup caller agrees with its independently reproduced release transition proof on `chunks-1-14`, `chunks-1-15`, `resetthree-1-14`, `resetthree-1-15`. The independent controls, stale-evidence challenges and fresh XXH32 comparison are linked above.

[Independent clean reopen, source and wrong-implementation challenges](../../verification/experiments/formal-verification-opportunities/clean-audit.json) · [Collector for the clean audit](../../verification/experiments/formal-verification-opportunities/clean-audit-source.json)

The clean audit verified 14 refusals, checked the original boot class bytes in the JDK module image, and read the generated receiver, its superclasses and utility class origins on both XXH32 releases.

The first cold XXH32 operation still requiring semantics is `ClassLoader.loadClass(String)` at `XXHashFactory.classInstance`, line 164 on 1.7.1 and line 166 on 1.8.0. Cold preservation additionally needs the randomized factory self-checks, their throws and the actual per-release selection. The per-claim table retains the first outstanding cut or transition for each attempt. [Product finding](../../verification/findings.md#vf-new-stream-safe-factory-loader-strict-cold-execution-stops-at-the-safe-xxh-factorys-class-lookup)
