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

The JVM runner checks the defining archive of each required provider from its class-load log. The class digests below identify the uncompressed members of the pinned archives.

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
