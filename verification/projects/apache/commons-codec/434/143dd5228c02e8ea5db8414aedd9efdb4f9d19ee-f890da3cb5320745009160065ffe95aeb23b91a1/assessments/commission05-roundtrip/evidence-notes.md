# Base16 recovers its own custom-alphabet output on all 256 one-byte inputs

With the ASCII alphabet `1023456789ABCDEF`, input `0x01` produced the two bytes spelling `10` on both revisions. The same codec decoded that exact array to `0x10` on parent `143dd5228c02e8ea5db8414aedd9efdb4f9d19ee` and to `0x01` on landing `f890da3cb5320745009160065ffe95aeb23b91a1`. Reversing the input nibbles reversed the wire spelling and the two readbacks. [Public caller](public/caller/PublicCaller.java) · [Original JVM observations](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/observations.json)

| Claim and public history | Parent | Landing |
|---|---|---|
| RT.1 · same configured writer and reader, input `0x01` | `10` → `0x10` | `10` → `0x01` |
| RT.2 · same history, input `0x10` | `01` → `0x01` | `01` → `0x10` |
| RT.3 · standard uppercase codec, input `0x01` | `01` → `0x01` | `01` → `0x01` |
| RT.4 · configured writer and a fresh identically configured reader, input `0x01` | `10` → `0x10` | `10` → `0x01` |
| RT.6 · fresh standard reader, literal `2F`, before any encode | `0x2F` | `0x2F` |

Every trial above returned exactly one decoded byte. RT.3 controlled the configured histories. RT.6 independently controlled RT.3 with a literal supplied before the reader had seen an input. A second probe ran all seven material JVM histories through the application change plan. Its fourteen side readbacks agreed with the ordinary collector, including both complete RT.keys return strings. [Paired grades and individual receipts](paired-readback-receipt.json) · [Change-plan result](runs/20261210-064739-pr-commons-codec-434-same-array-00e4981f/change-plan/result.json)

## Which bytes round-trip

| Measured on the original JARs | Parent | Landing |
|---|---:|---:|
| Correct two-character spelling | 256 | 256 |
| Recovered the original byte | 196 | 256 |
| Returned a different byte | 60 | 0 |
| Rejected the input or returned a wrong length | 0 | 0 |
| Tuples differing from the pre-registered side oracle | 0 | 0 |
| Selector results disagreeing with their tuple | 0 | 0 |

The parent recovered exactly the inputs whose high and low nibbles were both in `2..15`. Either swapped digit changed the readback. The 60 changed inputs are `0..31`, plus `16h` and `16h+1` for each `h` in `2..15`. The landing recovered every byte in `0..255`. RT.5 established the predicted universal truth value on each side. RT.keys independently compared input, spelling and unsigned readback at every key in order. [Parent tuples](runs/20261210-064739-pr-commons-codec-434-selector-coverage-327be059/parent-same-array.tsv) · [Landed tuples](runs/20261210-064739-pr-commons-codec-434-selector-coverage-327be059/fix-same-array.tsv) · [Reconciliation and changed keys](runs/20261210-064739-pr-commons-codec-434-selector-coverage-327be059/same-array-readbacks.json)

## What the qualifier requires

Each private copy kept the registered guard and source comparison. The job first tried each altered output with the original collector digest. It then described the altered output’s length and digest in a private receipt and called the same `project_selector_domain.attach` entry point. This reached the control and population checks on exactly the altered rows. The original passed through that entry point with its authentic receipt. [Control job and adapter](qualify_same_array_population.py) · [Both grades and first operations for every copy](runs/20261210-064739-pr-commons-codec-434-selector-coverage-327be059/selector-coverage.json)

| Measured selectors, parent / landing | Parent grade | Landing grade | Aggregate | First failing population operation |
|---|---|---|---|---|
| Intact, 256 / 256 | Complete, false | Complete, true | Established | All keys and both controls matched |
| Empty, 0 / 0, both controls kept | Incomplete | Incomplete | Open | The census on each side was missing keys 0 through 255 |
| Landing removed, 256 / 0 | Complete, false | Incomplete | Open | The landing control did not occur exactly once |
| Landing key 255 replaced by a second 254, 256 / 256 | Complete, false | Incomplete | Open | The landing census encountered duplicate key 254 |

All three altered outputs also failed the outer collector integrity check. After the private copies were discarded, the job rechecked the original collector outputs, setup records, source files, runtime, compiled caller and provider class hashes. All matched their before-control values. [Original and rechecked identities](runs/20261210-064739-pr-commons-codec-434-selector-coverage-327be059/selector-coverage.json)

## Strict checker and scope

RT.strict replayed inputs `1, 16, 47, 255` in that order. The public predicate returned `false, false, true, true` on the parent and `true, true, true, true` on the landing. The native checker found a parent violation and shrank it to `u=0`. Its interpreter reproduced it, and the independent original-JVM tuple for 0 was `11` → 17. The project worker kept the strict parent grade open at independent qualification of that checker candidate. [Parent native receipt](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/native-parent.json) · [Parent tuples](runs/20261210-064739-pr-commons-codec-434-selector-coverage-327be059/parent-same-array.tsv)

On the landing, the first checker limit was the unwinding of `java.util.Arrays.fill` at line 3287, program counter 5. The registered unwind was 32 and the loop needed 71 iterations. The proposed violation at `u=10` failed interpreter replay. On the original JAR the codec emitted `1A` and recovered 10. The native result was unverifiable and the published strict grade is open. The finite original-JVM result covers the specified alphabet, one-byte inputs and the pinned deployment. Other alphabets, invalid tables, longer messages, streams, String calls and other JVMs retain separate obligations. [Landed native receipt](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/native-fix.json) · [First operations for RT.strict](runs/20261210-064739-pr-commons-codec-434-review-61cef2c9/execution.json)

## Inputs, first attempts and handoff

The frozen routing assigned the executable work to shipped `Base16.java`. The release note records CODEC-341. The landed repository tests add the swapped-table round-trip, duplicate-entry and short-table rejections, and lowercase recovery. The setup job counted 31 parent and 35 landed upstream tests. The caller used the root module’s one original JAR per side on Temurin 21.0.13+9-LTS. Compile, observation and checker roles were bound before the first job. Its 526 ordinary JVM histories each loaded the registered caller, `Base16`, `Base16$Builder` and `BaseNCodec`. [Routing and pinned blobs](routing.json) · [Setup and task receipt](handoff.json) · [Original deployment](original-deployment.json) · [Source and class digests](first-attempt.json)

This evaluator-directed reassessment reused the setup, JARs and readiness receipt available at repository revision `ea44ef3932f503aefa28276bc13446ba216c7ce4`. The directed question came from `verification/experiments/first-attempt-evidence-hardening/codec-roundtrip.md` at `ad42ec08d223c7eee00f97f8abc1a1a8dda24265`. Example 552 supplied the precedent for a positional spelling oracle. The predecessor’s binary table and separately constructed decoder input cover a different history. The Java caller and its exact ASCII fixture were written for this case. The independent probe and change-plan driver came from `verification/experiments/java-pr-fast-follow` at the paired job’s source revision. [Earlier assessment](../commission05-first/review.md) · [Registration and reuse record](first-attempt.json) · [Paired source and grades](paired-readback-receipt.json)

The first preflight refused an ordinary deployment selector on the native-only claim. Plan revision 2 bound that claim through the checker route before any measurement. The original first job, the first local publication and both prior plan versions are retained. Each of the three collector jobs started once. Their receipts give the build and measurement times, CPU, peak memory and source revisions. Preparation CPU, local publishing CPU and monetary charges are unknown. [Preflight refusal](first-registration-stop.json) · [First local publication](first-local-publication.json) · [Collector handoff and costs](collector-handoff.json) · [Repeat deliveries](publication-receipts.json)

## Stopping point

The two verification questions in the generated plan have measured answers. Register candidate `RC-c7cfb71270` is answered by the complete JVM population. Candidate `RC-56aa1ddde0` is answered by the separate native receipts and their first open operations. The result requires no maintainer judgment about API intent. [Per-comparison review and candidates](review.json)
