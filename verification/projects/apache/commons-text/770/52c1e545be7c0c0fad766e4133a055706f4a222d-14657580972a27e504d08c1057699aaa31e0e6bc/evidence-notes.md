# Inputs, class identity and scope

Both revisions come from Apache Commons Text. The parent is `52c1e545be7c0c0fad766e4133a055706f4a222d` and the landing is `14657580972a27e504d08c1057699aaa31e0e6bc`. The input lock records the Git trees and pins by commit ID. The setup did not hold the signing keys. Maven 3.10.0 built the root module with its Java 8 release setting on Eclipse Temurin 21.0.13+9-LTS. The observation, caller compilation and checker launch use that JDK. [Input lock](../../../../../setups/pr-commons-text-770-f21c1d94a919/input-lock.json) · [Setup record](../../../../../setups/pr-commons-text-770-f21c1d94a919/setup-record.json).

The proof worker rebuilds both original archives in its isolated job because the setup handoff carries their inventories. For each side the classifier task packages its own main and test sources. The main JAR digest also matches the independently prepared caller-runtime inventory. The API and strict singleton caller use that receipt’s Maven runtime order, the main JAR followed by Commons Lang 3.20.0. The fixture consumer loads the tests JAR, its matching main JAR and all 32 test dependencies in Maven order. [Registered paths and digests](public/runtime.json) · [Deployment inventory](original-deployment.json).

The case reuses no earlier behavioral result or caller. The eight histories use this comparison’s caller and adapter. The earlier intake contributed revision identity only. [Earlier-work lookup](../../../../../../llm-dlc/loops/pr-commons-text-770-f21c1d94a919-brief.earlier-work.json).

## Preparation jobs and costs

Elapsed time includes runner preparation. Requested-step time sums the steps in the job receipt. Each task receipt covers the parent and landing.

| Preparation | Elapsed | Requested steps | Evidence |
|---|---:|---:|---|
| pin source trees and tools | 18.0 s | 0.6 s | [Job](../../../../../jobs/2026/12/11/20261211-074705-pr-commons-text-770-pin-b359a6a3.json) · [Measured cost](../../../../../results/2026/12/11/20261211-074705-pr-commons-text-770-pin-b359a6a3/result.json) |
| landed-tests | 168.0 s | 138.6 s | [Job](../../../../../jobs/2026/12/11/20261211-074705-pr-commons-text-770-pr-770-landed-tests-1e39d4c9.json) · [Measured cost](../../../../../results/2026/12/11/20261211-074705-pr-commons-text-770-pr-770-landed-tests-1e39d4c9/result.json) · [Readiness](../../../../../readiness/receipts/2dbc4f53acb654e3de5745339fc31ff275ec4597980724f0b5688db8a439d03f.json) |
| caller-runtime | 119.0 s | 90.7 s | [Job](../../../../../jobs/2026/12/11/20261211-074705-pr-commons-text-770-pr-770-caller-runtim-8b624612.json) · [Measured cost](../../../../../results/2026/12/11/20261211-074705-pr-commons-text-770-pr-770-caller-runtim-8b624612/result.json) · [Readiness](../../../../../readiness/receipts/4ed259a23b008e9c526c54e645aebc5406d77e150193c01a085433f385e28f12.json) |
| attached-test-jar | 116.0 s | 97.9 s | [Job](../../../../../jobs/2026/12/11/20261211-074705-pr-commons-text-770-pr-770-attached-test-211fa331.json) · [Measured cost](../../../../../results/2026/12/11/20261211-074705-pr-commons-text-770-pr-770-attached-test-211fa331/result.json) · [Readiness](../../../../../readiness/receipts/62b8f72e4402c0a199d9f6b17bdd7f2bb7545b337a33a66e4664062aec0b0d2a.json) |

The landed-tests job counted 886 test executions across its steps. The package job skips test execution and retains the original classifier members for downstream callers.

## Provider bytes

The JVM runner checks the Commons Text providers against its class-load log. Starting with the second job, the fixture adapter also checks the defining JUnit archive by name and SHA-256 before reading its arguments. The class digests below identify the uncompressed members of the pinned archives.

| Provider | Archive | Parent member SHA-256 | Landed member SHA-256 |
|---|---|---|---|
| `Arguments.class` | `junit-jupiter-params-5.14.4.jar` | `2f78894fe7e90886f01443c6e24dae477ae3469595b81261b5fce69c94712865` | `2f78894fe7e90886f01443c6e24dae477ae3469595b81261b5fce69c94712865` |
| `DamerauLevenshteinDistance.class` | `commons-text-1.15.1-SNAPSHOT.jar` | `9a158f753f4eabd00623c170dd2c8e75516fbaa19725672c3c2e1df77233e959` | `6892f393138ba8700f52053641d1a34b0457983dfa096bf6f64ff47c5a58a601` |
| `DamerauLevenshteinDistanceTest.class` | `commons-text-1.15.1-SNAPSHOT-tests.jar` | `fb1444a9a3d845b0b8035c8da6c893126c6bb1e93e547c0fab50309912245640` | `08aaaf0e5645ea2c08658c621ab08342a2c5d9500c3990659cbe7a1ef973403f` |
| `SimilarityCharacterInput.class` | `commons-text-1.15.1-SNAPSHOT.jar` | `c3f5ec7860de84da9d82bd448269e31fa01bbb905e757f591a1dbe16f6d7cd77` | `c3f5ec7860de84da9d82bd448269e31fa01bbb905e757f591a1dbe16f6d7cd77` |
| `SimilarityInput.class` | `commons-text-1.15.1-SNAPSHOT.jar` | `49bf18f3abd1bad2852c33989ec3bb7b3484327f9cc213c38aa4c51609534534` | `49bf18f3abd1bad2852c33989ec3bb7b3484327f9cc213c38aa4c51609534534` |

## Scope of the distance check

The finite evidence concerns the specified BMP strings, two distinct singleton String tokens and the selected archive rows. It leaves arbitrary sequences, thresholds, element types and other observation JVMs open. The minimum for `CA → ABC` under unrestricted edits is exactly two. A swap followed by insertion achieves it. A single insertion, the only one-step way to increase length, preserves the original order of C and A. The maintainers’ choice between unrestricted distance and optimal string alignment determines how to classify a score of three.

The first plan revision asked the classifier build for a module-derived runtime closure. Admission stopped before measurement. The second revision uses the explicit receipt-derived API path alongside the packaged-test path. [First refusal](module-route-refusal.txt) · [Classifier receipt](../../../../../readiness/receipts/62b8f72e4402c0a199d9f6b17bdd7f2bb7545b337a33a66e4664062aec0b0d2a.json) · [Plan revision](plan-revisions/2.json).

## What callers observed on the first attempt

Both revisions returned **3** for `new DamerauLevenshteinDistance().apply("CA", "ABC")`. The unrestricted minimum is **2**, by transposing C and A and then inserting B. The unchanged ASCII control returned 1 for one swap. The maintainer question remains whether the public contract promises unrestricted distance or optimal string alignment. The choice determines whether this result on both revisions is a defect. [Observation receipt](runs/20261211-074705-pr-commons-text-770-review-98eafa0b/observations.json)

| Claim and caller input | Parent | Landing |
|---|---|---|
| 770.1 · Swap 你好 to 好你 at threshold 1 | −1 | 1 |
| 770.2 · On the same receiver, compare 你好 to itself after the swap | −1 after −1 | 0 after 1 |
| 770.3 · Swap ab to ba at threshold 1 | 1 | 1 |
| 770.4 · Two distinct singleton String objects with value tile, unlimited | 1 | 0 |
| 770.5 · CA to ABC, unlimited | 3 | 3 |
| 770.6 · Limited fixture rows with a non-ASCII left input, in stream order | Empty | (café,café,1,0), (你好,你好,1,0), (naïve,naïve,1,0), (caféè,cafèé,1,1), (你好,好你,1,1) |
| 770.7 · First limited and unlimited fixture rows | ("",test,10,4) and ("",test,4) | Same two rows |
| 770.8 · Substitute b for a, unlimited | 1 | 1 |

On Temurin 21.0.13+9-LTS, repeated boxing produced distinct objects for both 你 and 好 on each revision. The generic singleton exercises value equality independently of that JVM behavior. The scope for arbitrary inputs remains open. [Ordered runtime](runs/20261211-074705-pr-commons-text-770-review-98eafa0b/runtime.json) · [Matched histories](runs/20261211-074705-pr-commons-text-770-review-98eafa0b/observations.json)

The strict checker tested whether the singleton score was zero with selector 0, unwind 32 and maximum array length 96. The parent produced a violation with witness 0 and JVM readback false. The landing produced a verified candidate and JVM readback true. The execution receipt leaves independent qualification of each native candidate open. [Parent first attempt](runs/20261211-074705-pr-commons-text-770-review-98eafa0b/native-parent.json) · [Landing first attempt](runs/20261211-074705-pr-commons-text-770-review-98eafa0b/native-fix.json) · [First operations still open](runs/20261211-074705-pr-commons-text-770-review-98eafa0b/execution.json)

The first job passed in 294 seconds elapsed, with 87.9 CPU-seconds and a peak of 973,811,712 bytes. Publication first stopped when it tried to bind the JUnit Arguments provider to a project-built archive. The observed provider was in the prepared junit-jupiter-params dependency. Plan revision 3 puts the defining-archive digest check inside the fixture reader. The rerun uses the original classpath and eight registered predictions. [First job receipt](../../../../../results/2026/12/11/20261211-074705-pr-commons-text-770-review-98eafa0b/result.json) · [Plan revision 3](plan-revisions/3.json)

## The repeated singleton and fixture observations

The second job returned the same score or ordered fixture rows on all sixteen revision-specific calls, including 3 for the unlimited `CA → ABC` call on each revision. It validated the JUnit dependency from inside the fixture adapter. The checker again produced a parent violation and a landed verification candidate for `equalSingleton(0)`. The independent JVM readbacks were false and true respectively. All five outputs match the collector’s SHA-256 inventory. The job took 80 seconds elapsed, with 91.3 CPU-seconds and a peak of 939,499,520 bytes. [Job receipt](../../../../../results/2026/12/11/20261211-074705-pr-commons-text-770-review-389e1cb0/result.json) · [Scores, fixtures and open checker operations](runs/20261211-074705-pr-commons-text-770-review-389e1cb0/execution.json)

Publication of that job first stopped at `successful attempts disagree on ('q4', 'fix')`. Its execution receipt contains two rows for that claim on each revision. One records the integer score. The other records the first operation needed to qualify the Boolean checker result. The publisher requires a single evidence kind per claim and revision. Plan revision 4 assigned the existing zero-score predicate its own ID. Admission then asked for a public caller trial for that ID because it named a public deployment explicitly. Revision 5 uses the strict worker’s registered pins classpath for the predicate and preserves each of the eight public trials. The selector, caller, JVM inputs, bounds, unchanged substitution control and hypotheses remain those of the first attempt. [Publication input](runs/20261211-074705-pr-commons-text-770-review-389e1cb0/execution.json) · [Separate predicate registration](plan-revisions/4.json) · [Strict deployment registration](plan-revisions/5.json)
