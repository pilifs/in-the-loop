# Addressing both members of a JSON Pointer collision

## Domain and independent control

The fixture maps the literal keys `~1` and `/` to distinct Java Strings, `literal` and `slash`. The two direct getters identify those members independently of pointer parsing. Claim 1078.7 reads the getters in that order and then queries `"/~1"` on the same receiver. Together with 1078.1, this distinguishes a repair that selects each member independently from one that sends both pointers to the same member. Each history starts with a fresh six-member document. The results apply to the registered histories on Temurin 1.8.0_512. Arbitrary tokens, multi-token paths, arrays and other JVMs remain outside this comparison. [Caller](public/caller/PublicCaller.java) · [Registered alternatives and falsifiers](plan.json)

## Fixture and setup provenance

The root fixture and six original histories come from the recovered-handoff caller at proof-repository commit `ccc236d29008c9a507babe83da825440210b7335`, on the same two upstream revisions. This assessment adds the direct-getter and escaped-slash history and compiles its own caller. The earlier job’s readbacks belong to that assessment. [Earlier caller](../recovered-handoff/public/caller/PublicCaller.java) · [Earlier review](../recovered-handoff/review.md)

Case `pr-1078` supplies root-module builds at first parent `4f822e02928307e8388699f43c9579a510baea32` and merge `b55c69e65034e0531f643ae5670d645b15a1f721`. Both use Maven 3.10.0, Temurin 1.8.0_512 and the root POM at blob `127f9c017af8e2484abfdea45ed670fb2a5e2372`. The lock pins the source trees and tool trees by digest. The commits are identified by their Git IDs. Their signing key was unavailable to setup. The caller-runtime producer was `20261211-074740-pr-json-java-1078-88-pr-1078-caller-runti-e93bf814`. Its collector-bound inventories for both sides are embedded in this assessment’s handoff. The separate landed-tests receipt records 69 executions across both pins of `JSONPointerTest`, with zero failures or skips. [Input lock](../../../../../../../setups/pr-json-java-1078-88baa33522f2/input-lock.json) · [Setup record](../../../../../../../setups/pr-json-java-1078-88baa33522f2/setup-record.json) · [Inventories](handoff.json) · [Offline test receipt](../../../../../../../readiness/receipts/f68b381744d190673960c859397684b477697796fb311e0728b6b9e7e1520def.json)

The receipt selects one JAR per side, `json-20260814.jar`, with no additional runtime dependencies. For registration, javac compiled the caller against the retained parent archive from the offline readiness run (SHA-256 `16f6bd73c7c256b8e10eca3e7d93be5a0b1f06a22fe9fa199dfcce244d2f6e95`). Its member inventory agrees with the setup producer. The public-comparison worker rebuilds the module in its closed readiness environment to populate the job’s own classpath. It compiles the caller against the rebuilt parent with debug information and parameter names and uses the same caller bytes on both sides. The launch order is the caller classes directory followed by the side’s root JAR. [Receipt-derived order](receipt-classpath.json) · [Build and launch registration](original-deployment.json) · [Caller deployment](public/runtime.json)

## First JVM observations

The first attempt matched all fourteen registered readbacks. The parent returned `slash` for both `"/~01"` and `"/~1"`. The merge returned `literal` and `slash` respectively, while both literal getters kept their values. All three alternate entry points changed together. Both revisions still lost the literal member on fragment round-trip and selected the space member for `"#/a+b"`. [Observations and loaded origins](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/observations.json)

Each rebuilt module matched the producer’s 43 entries by name and uncompressed contents. The JVM loaded the three project classes below from the side’s rebuilt JAR and `PublicCaller` from the separate classes directory. [Execution](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/execution.json) · [Measured archive identities](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/fresh-builds.json) · [Measured classpath](runs/20261211-193247-pr-json-java-1078-8f-review-be39cbd2/runtime.json)

| SHA-256 | Parent | Merge |
|---|---|---|
| Setup producer JAR | `b1cb80219d783f23c5741f9c5ab6ab1784912b34162bde0c8386d07123e99313` | `4b3215fedc228d108f5dc6027587ad2b4dba1fb3532de358fd269897ea26d9cc` |
| JAR loaded by the caller | `51263ecee572f59e484a900f9862d7a7ac5dd54a63553a1697481c244d9b52cd` | `8032dd9054e5e21171abc48b05dc55479de46cc6cdbfc82275e48c5b391160ef` |
| `PublicCaller` | `c67c7f5d8bdc24d6d971ac0f0bc3d183e5665cf2cc832929dd1c5e778626097f` | `c67c7f5d8bdc24d6d971ac0f0bc3d183e5665cf2cc832929dd1c5e778626097f` |
| `org.json.JSONObject` | `03a2c39c6b37e6bc6b15f20e118c758a3f89177a7d988cfb83bfb39e3ebe9f91` | `03a2c39c6b37e6bc6b15f20e118c758a3f89177a7d988cfb83bfb39e3ebe9f91` |
| `org.json.JSONPointer` | `4ce23bbab1611a24b3b9f2e1b6a2c6c692094db8d860cfecf7fbd16df6e01552` | `dce30430c05f72f889e1d7882fc06382c3484712067d26c9b410559d9f56e860` |
| `org.json.JSONPointer$Builder` | `1c8f3b0bacf4bf620b900f677dd9c979c8b345f76c66a5bd0914ba973f2be259` | `1c8f3b0bacf4bf620b900f677dd9c979c8b345f76c66a5bd0914ba973f2be259` |

## Upstream test coverage

The landing adds `escapeSequencesInObjectKeys`, `builderPreservesLiteralTokens` and `tokenListPreservesLiteralTokens`. They assert the distinct leaves `tilde one` and `tilde zero` for the literal keys `~1` and `~0` through string and fragment queries, the builder, and the list constructor. The parent test blob contains none of these methods. The public slash-preservation control checks an additional observable on the collision fixture. [Pinned test blobs](routing.json)

## Strict caller-entry proof remains open

On both revisions the first strict attempt stopped at `java.util.HashSet.<init>(java.util.Collection)` in `org.json.JSONObject.<clinit>` at line 152, before the query. At unwind 32 and maximum array length 96 the independent JVM returned false on the parent and true on the landing for literal-member selection. The earlier checker recorded `unverifiable` on both sides. [First parent receipt](../recovered-handoff/runs/20261211-111305-pr-json-java-1078-bf-review-53599c3c/native-parent.json) · [First landing receipt](../recovered-handoff/runs/20261211-111305-pr-json-java-1078-bf-review-53599c3c/native-fix.json)

The later qualification stopped when its rebuilt parent JAR differed from the registered whole-file SHA-256, although all 43 entries matched. It stopped before running either target. The escaped-slash control uses the same initialization path. A new strict result would require a checker route that covers that initialization and an independently bound original deployment. [First qualification stop](../recovered-handoff/runs/20261211-111305-pr-json-java-1078-bf-review-8c6bf9e1/execution.json) · [Archive comparison and bounds](../recovered-handoff/evidence-notes.md)
