# Streaming across chunk boundaries and reset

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
| 341 · `eof-bom` | 5,578 histories, 0 disagree | open — timed-out | covered on the finite original JVM domain. Native intervals established 46/5,578 selectors. First open [14,18) |
| 341 · `eof-separate` | 5,578 histories, 0 disagree | java.lang.String.<init>(byte[], int, int, java.nio.charset.Charset) at chunks.Decoder.decode:9 | covered on the finite original JVM domain |
| 341 · `eof-stream` | 5,578 histories, 0 disagree | open — timed-out | covered on the finite original JVM domain. Native intervals established 98/5,578 selectors. First open [18,34) |
| 341 · `units-bom` | 5,578 histories, 0 disagree | open — timed-out | covered on the finite original JVM domain. Native intervals established 46/5,578 selectors. First open [14,18) |
| 341 · `units-separate` | 5,578 histories, 5448 disagree | violation | refuted on original JVM at selector 3 |
| 341 · `units-stream` | 5,578 histories, 0 disagree | open — timed-out | covered on the finite original JVM domain. Native intervals established 98/5,578 selectors. First open [14,18) |
| 648 · `chunks-1-14` | 990 histories | unverifiable — the engine did not finish within the time limit | transition certificate recorded; independent exact-class check open. checked transitions and caller, 495 public input shapes with symbolic bytes and seed |
| 648 · `chunks-1-15` | 990 histories | unverifiable — the engine did not finish within the time limit | transition certificate recorded; independent exact-class check open. checked transitions and caller, 495 public input shapes with symbolic bytes and seed |
| 648 · `resetthree-1-14` | 990 histories | unverifiable — the engine did not finish within the time limit | transition certificate recorded; independent exact-class check open. checked transitions and caller, 165 public input shapes with symbolic bytes and seed |
| 648 · `resetthree-1-15` | 990 histories | unverifiable — the engine did not finish within the time limit | transition certificate recorded; independent exact-class check open. checked transitions and caller, 165 public input shapes with symbolic bytes and seed |
| 649 · `history-1-7-1` | 262,144 histories | java.lang.ClassLoader.loadClass(java.lang.String) at net.jpountz.xxhash.XXHashFactory.classInstance:164 | covered on the finite original JVM domain. Native intervals established 0/262,144 selectors. First open [0,1) |
| 649 · `history-1-8-0` | 262,144 histories | java.lang.ClassLoader.loadClass(java.lang.String) at net.jpountz.xxhash.XXHashFactory.classInstance:166 | covered on the finite original JVM domain. Native intervals established 0/262,144 selectors. First open [0,1) |

## Reproduction and cost

Reopen the original UTF-8 claim with `python3 examples/tools/targets/workflow_handoff.py handoff 341 --claim claims/eof.json --markdown`. Use `handoff 648 --markdown` for MurmurHash3 and `handoff 649 --markdown` for XXH32. Reopen the collector bytes and regenerate the per-comparison reviews with `python3 verification/experiments/formal-verification-opportunities/review.py`.

[Every per-arm verdict, exact residual interval and first attempt](../../verification/experiments/formal-verification-opportunities/comparison.json) · [Measured costs, including retries](../../verification/experiments/formal-verification-opportunities/costs.csv) · [Original frozen registration](../../verification/experiments/formal-verification-opportunities/registration.json) · [Exact setup-caller rebinding](../../verification/experiments/formal-verification-opportunities/setup-caller.json)

One CPU, 4 GiB and a 600-second envelope were registered per arm. The cost table reports queue wait, export and setup, JVM or checker invocation, solver calls and seconds when emitted, step CPU and runner-sampled process-tree peak bytes. The whole elapsed column includes pipeline preparation. Runs above 600 whole seconds are marked over budget. OS page-cache temperature and authoring time are unknown. No reusable speed or memory claim is made.

## Controls and first operations

- Codec 1.14 independently loaded the original and each altered archive. Original: `digest 75343a21 reference 75343a21 chunks true reset true`. Stale restart: `digest dc6e6acc reference 75343a21 chunks true reset false`. Corrupted high byte: `digest d804b2f2 reference 75343a21 chunks false reset false`. [Original and altered public calls](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070639-formal-stream-setup-controls-chunks-1-14-900721ed/result.json)
- Codec 1.15 independently loaded the original and each altered archive. Original: `digest 75343a21 reference 75343a21 chunks true reset true`. Stale restart: `digest dc6e6acc reference 75343a21 chunks true reset false`. Corrupted high byte: `digest d804b2f2 reference 75343a21 chunks false reset false`. [Original and altered public calls](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070639-formal-stream-setup-controls-chunks-1-15-0dc2bee4/result.json)
- lz4-java 1.7.1 detected a stale reset at selector 0 and the missing stripe byte at selector 49,152. The false assertion was reached after a normal return. Flipping the factory's own equality check threw before the receiver was returned. [Factory and caller controls](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070248-formal-stream-method-controls-history-1-7-dd271a68/result.json)
- lz4-java 1.8.0 detected a stale reset at selector 0 and the missing stripe byte at selector 49,152. The false assertion was reached after a normal return. Flipping the factory's own equality check threw before the receiver was returned. [Factory and caller controls](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070248-formal-stream-method-controls-history-1-8-71a191ae/result.json)
- The EOF-only control returned correct text on all 5,578 histories and reported another character on all 5,578 subsequent reads. [Second-read control](../../verification/experiments/formal-verification-opportunities/receipts/20261205-070248-formal-stream-method-controls-units-strea-45fff1a5/result.json)

## Prior inputs and first attempts

- UTF-8 reuses the original example 341 source, oracle, JDK 21 classpath and the repair JAR with digest `a9c4200fce16`. Only the BOM subject loads that JAR. The streaming and per-chunk subjects are repository fixtures. The old data already identified 5,448 text mismatches in the per-chunk decoder.
- Codec reuses the 1.14 and 1.15 release JARs, original Incremental source, archived Lean model and kernel receipt. The historical 120-second timeouts belong to 1.15. The first numbered caller class and the setup class differed. Separate registrations retain the two first attempts. The exact setup-class arm requires class digest `2b190de09b60`.
- XXH32 builds on the setup’s digest-checked release JARs and its published empty vector. No prior partition proof was supplied. The authored family has two seeds, 18 lengths and one deterministic payload per length. Arbitrary payloads and seeds are outside it.
- The four offline readiness receipts were ready. The first UTF-8 and XXH32 task jobs nevertheless failed on test-count promises attached to preparation-only steps. The published checker intake uses the offline receipt and release digests. Their original task failures and the earlier Codec setup attempts remain recorded.

[Setup record](../../verification/setups/formal-verification-opportunities/setup-record.json) · [Input lock](../../verification/setups/formal-verification-opportunities/input-lock.json) · [Collector commits and full archived outputs](../../verification/experiments/formal-verification-opportunities/collected.json)

## Stopping point

**Product outcome open.** The phase records finite JVM coverage, checked transition evidence where available, and strict cold-entry results separately. The conditions for promoting an original-scope proof or a matched performance improvement have not all been established.

48 registered job receipts await collection in this snapshot.

The first cold XXH32 operation still requiring semantics is `ClassLoader.loadClass(String)` at `XXHashFactory.classInstance`, line 164 on 1.7.1 and line 166 on 1.8.0. Cold preservation additionally needs the randomized factory self-checks, their throws and the actual per-release selection. The per-claim table retains the first outstanding cut or transition for each attempt. [Product finding](../../verification/findings.md#vf-new-stream-safe-factory-loader-strict-cold-execution-stops-at-the-safe-xxh-factorys-class-lookup)
