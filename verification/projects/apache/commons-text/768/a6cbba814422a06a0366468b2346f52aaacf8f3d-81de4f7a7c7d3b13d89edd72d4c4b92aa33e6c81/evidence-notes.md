# Matcher window and packaged regression evidence

## Scope and preparation

Parent `a6cbba814422a06a0366468b2346f52aaacf8f3d` and landing `81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81` are the single-parent aggregate comparison. Both commits were pinned by ID. The setup lacked their signing keys. Maven 3.10.0 built each root module with its own POM, sources and Java 8 release target on Temurin 21.0.13+9-LTS. Caller compilation, observation and checker launch use the locked Temurin JDK. [Input lock](../../../../../setups/pr-commons-text-768-6142adec02c9/input-lock.json) · [Setup record](../../../../../setups/pr-commons-text-768-6142adec02c9/setup-record.json).

The proof job rebuilds each side because the setup returned inventories. Each side’s classifier task produces its matching main and tests archives from that revision. Its main JAR digest agrees with the separate caller-runtime inventory. The matcher uses the main JAR followed by Commons Lang 3.20.0. The packaged consumer uses the tests JAR, the same build’s main JAR and the 32 test-scope dependencies in Maven order. [Registered classpaths and archive digests](public/runtime.json) · [Producer and deployment binding](original-deployment.json).

The six brief claims and additional controls use callers written for this pair. No earlier matcher measurement or caller fixture was reused. Setup adapted the classifier build step from Commons Text #770. Its other revisions supplied no archive to this comparison. [Earlier work](../../../../../../llm-dlc/loops/pr-commons-text-768-6142adec02c9-brief.earlier-work.json).

| Preparation | Elapsed | Requested steps | Producer and receipt |
|---|---:|---:|---|
| Pinned trees and toolchains | 16.0 s | 0.6 s | [Job](../../../../../jobs/2026/12/11/20261211-111155-pr-commons-text-768-pin-81ff5c92.json) · [Cost and result](../../../../../results/2026/12/11/20261211-111155-pr-commons-text-768-pin-81ff5c92/result.json) |
| landed-tests | 172.0 s | 129.8 s | [Job](../../../../../jobs/2026/12/11/20261211-111155-pr-commons-text-768-pr-768-landed-tests-195f852b.json) · [Cost and result](../../../../../results/2026/12/11/20261211-111155-pr-commons-text-768-pr-768-landed-tests-195f852b/result.json) · [Readiness](../../../../../readiness/receipts/5d25dcc988e8dfe4d49c2d510bb5005938fe3df18ca91fbf8a11f079199710fa.json) |
| caller-runtime | 124.0 s | 89.5 s | [Job](../../../../../jobs/2026/12/11/20261211-111155-pr-commons-text-768-pr-768-caller-runtim-2f639b3c.json) · [Cost and result](../../../../../results/2026/12/11/20261211-111155-pr-commons-text-768-pr-768-caller-runtim-2f639b3c/result.json) · [Readiness](../../../../../readiness/receipts/46e359015d6289ca1d039ebbb3798bcf0a297068a5b0e78ec723baf8531fc01c.json) |
| attached-test-jar | 116.0 s | 98.3 s | [Job](../../../../../jobs/2026/12/11/20261211-111155-pr-commons-text-768-pr-768-attached-test-a596572e.json) · [Cost and result](../../../../../results/2026/12/11/20261211-111155-pr-commons-text-768-pr-768-attached-test-a596572e/result.json) · [Readiness](../../../../../readiness/receipts/bc39f23399165bbbfa2ddc052fb35bcd6e50bd10148643dc0ae7f535ab631aaf.json) |

The landed-tests receipt reports four executions of the added regression suite. The parent build had no such suite. The separate archive invocation checks one named method as a downstream consumer.

## Class identity

The classifier producer recorded SHA-256 over each uncompressed class member. The runtime manifest binds each project JAR by digest. The JVM runner checks the defining archive for the registered call providers. The archive caller checks the regression and its nested matcher against the factory test’s defining archive. The archive control reads the named entry without initializing it.

| Class member | Defining archive | Parent SHA-256 | Landing SHA-256 |
|---|---|---|---|
| `matcher/StringMatcher.class` | main | `1b10a539ed1641a211ae19fff6cf386ef8c5f908f56d69e57602f8eafcf779c4` | `5cc91b2b925ac277a388cdf4b79350139731b3e66b5b2dee952f94ee7a744c7f` |
| `StringSubstitutor.class` | main | `ca0aec6cce04566434734de729a6a0ad54fc8eacac4d71869f88d4ce1f151298` | `ca0aec6cce04566434734de729a6a0ad54fc8eacac4d71869f88d4ce1f151298` |
| `TextStringBuilder.class` | main | `dd751dcf82f8a7fed3910afd4ef5ea4cc684bad7df03a9e59c1c4571b518ab8f` | `dd751dcf82f8a7fed3910afd4ef5ea4cc684bad7df03a9e59c1c4571b518ab8f` |
| `matcher/StringMatcherFactoryTest.class` | tests | `4e3bab32b295763ee7f053c53152b2b5f15493fdb60e0d536f680b16607c6596` | `4e3bab32b295763ee7f053c53152b2b5f15493fdb60e0d536f680b16607c6596` |
| `matcher/StringMatcherTest.class` | tests | `absent` | `0eae418b826364d7c54c95c1813f7453e945e311e24b5af672ab1249b7569a9c` |
| `matcher/StringMatcherTest$RecordingMatcher.class` | tests | `absent` | `256cf2750c9fed60579a9d51580902e91dd16bbfabfd80ebc2ab5313ed87716a` |
| `matcher/StringMatcherOnCharArrayTest.class` | tests | `fae6fe174612cd9e03a0c4cc7fa58a15d4bf9c17ef28a36db8fdf86433534157` | `fae6fe174612cd9e03a0c4cc7fa58a15d4bf9c17ef28a36db8fdf86433534157` |
| `org/apache/commons/lang3/CharSequenceUtils.class` | commons-lang3-3.20.0.jar | `503f50174541048a9d104aa84e08663b0307d941ebe9d06867985c6307dd0ddb` | `503f50174541048a9d104aa84e08663b0307d941ebe9d06867985c6307dd0ddb` |
| `org/junit/jupiter/api/Assertions.class` | junit-jupiter-api-5.14.4.jar | `b81985a8758b0006fb07b8736eda1b4d70a652e456e8b8204dedcf2a2e515aa9` | `b81985a8758b0006fb07b8736eda1b4d70a652e456e8b8204dedcf2a2e515aa9` |

The dependency rows identify members of the pinned dependency JARs. Only the landing runs the packaged regression and its assertions.

The finite histories cover the named inputs on this JVM. Arbitrary CharSequence implementations, window bounds, substitution expressions and other JVMs remain open. The exterior-read claim concerns calls to the original sequence’s charAt. Its array matcher never examines the buffer. The maintainer’s interpretation of the access rule determines whether those reads violate the public contract.
