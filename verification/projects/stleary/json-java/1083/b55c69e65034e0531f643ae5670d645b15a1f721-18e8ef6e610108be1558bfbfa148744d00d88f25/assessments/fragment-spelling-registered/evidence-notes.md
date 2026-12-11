# Fragment spelling on the original JSON-java revisions

## Deployment and fixture

Both sides use the root Maven bundle from the caller-runtime task for case `pr-1083`. The prepared producer retained the build inventories. Its declared outputs do not include the JAR payloads. The proof worker therefore repeats that task on each exact source revision with Maven 3.10.0, Temurin 8u512 and the prepared dependencies. The job requests a fixed ZIP timestamp of 2024-01-01 UTC. Each launch has one project JAR and no runtime dependencies. The worker records the whole archive it actually used and compares its members against the corresponding producer inventory. [Input lock](../../../../../../../setups/pr-json-java-1083-fdd889a05ba3/input-lock.json) · [Producer inventories, receipts and role bindings](handoff.json) · [Frozen launch order](public/runtime.json)

The seven String histories and isolated Boolean predicate use a new caller. The sibling registration supplied the earlier spelling predictions, and the generated plan supplies the ordinary-letter control and the one-tilde variation. The previous review of the same two revisions supplied measured JSON class identities and the change-plan adapter pattern. The ordinary-token and empty-root controls each have an independent history. Before submission, the pinned compiler compiled the caller against a locally available JSON-java 20260522 API to predict the class digest. Both proof jobs compile it again against this comparison's actual project archive. [Public caller](public/caller/PublicCaller.java) · [Predictions and byte bindings](plan.json) · [Earlier evidence](../../evidence-notes.md)

## Compound lookup remains open

The earlier `roundTripsForward(0)` checked both a two-token spelling and a nested leaf lookup. On both pins its first strict operation outside checker support was `java.util.HashSet(Collection)` in `org.json.JSONObject.<clinit>`, line 152. The isolated slash equality asks only what the writer returns. A strict result for that equality leaves the compound proof open. [Parent first receipt](../../runs/20261211-111230-pr-json-java-1083-fd-review-e69a7ddc/native-parent.json) · [Landed first receipt](../../runs/20261211-111230-pr-json-java-1083-fd-review-e69a7ddc/native-fix.json)

## Upstream regression scope

The pinned repository test changed its tilde expectation and added an ordered mixed-token path and a distinction between the literal keys `~1` and `/`. The offline setup ran 36 tests on the parent and 38 on the merge. [Frozen source routing](routing.json) · [JSONPointerTest receipt](../../../../../../../readiness/receipts/7558ce8653db2e386a479b270477927e0c984b2af916dbfe60089004ff2bba64.json)

## First strict operation on the isolated writer

At selector 0 the original JVM returned `false` on the parent and `true` on the merge for `"#/%7E1".equals(F("/"))`. The unchanged letter control returned `#/a` on each. The parent supplies a concrete counterexample to the equality. Both strict attempts stopped at the same call, `java.util.List.add(Object)` in `org.json.JSONPointer$Builder.append(String)`, line 79, before reaching the encoder. The checker needs the list insertion and return semantics on this receiver to proceed under the registered strict rules. Neither attempt produced a formal candidate to qualify. The bounds were unwind 32 and maximum array length 96. [Parent first attempt and JVM replay](runs/20261211-221329-pr-json-java-1083-45-review-3e37ffda/native-parent.json) · [Landed first attempt and JVM replay](runs/20261211-221329-pr-json-java-1083-45-review-3e37ffda/native-fix.json)

The first run bound all seven observations to `PublicCaller.class` SHA-256 `3490bcf671d27d85713f515407d8dde6d6676ec27457542867d8899b626fb7c1`. The strict entry and its Boolean JVM replay used the same separate compilation, SHA-256 `99a6c86a6c1ae03b28e6792e5e3777e2f538518d9d34bc25770c1f478f31c1bb`. The String observer compiles with full debug information and the strict worker uses the compiler's default debug information. Both pass `-parameters`. The original JVM's class-load records bind each call to its own archive. [Loaded classes and exact String results](runs/20261211-221329-pr-json-java-1083-45-review-3e37ffda/observations.json)

| SHA-256 on first execution | Parent | Landed |
|---|---|---|
| Sole project JAR | `402fad02f533174043a750956d71bdff1ba746b66882d3d7bdce214fe5f45bdd` | `2ef8cc7b6b6a4e5e099b1baee4e4e22c108b4e99648c033aa5cdfe96a3f92ab7` |
| Loaded JSONPointer class | `dce30430c05f72f889e1d7882fc06382c3484712067d26c9b410559d9f56e860` | `60a27d3ec5eaf56a459cd85a8c4882551fb309fab62cd5a2602c1a9aae588746` |
| Builder class on builder histories | `1c8f3b0bacf4bf620b900f677dd9c979c8b345f76c66a5bd0914ba973f2be259` | Same as parent |

All 43 entries of each first-execution JAR matched the producer's inventory for its side, including the two classes above. The whole-JAR digests differed from setup. [Per-side rebuild comparison](runs/20261211-221329-pr-json-java-1083-45-review-3e37ffda/fresh-builds.json)

## Independent change-plan replay

The change plan established all seven registered pairs, including the letter and root controls. In this job the JVM observer and the change plan used the same caller class bytes and the same single JAR for each side. The project JAR SHA-256 values were `bc9cf11436f5e3bc09f5b20fe8d0fd58e500683f9ed7d0ec357eb6212c52ba26` on the parent and `f5dfe322ae0bbb64fa9271f431f7717d123738663257aa29f4040b0a8bce8c00` on the merge. These whole archives differed from the first job's archives even with the requested timestamp. Again, all 43 member names and contents matched the producer on each revision. [Independent comparison](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/change-plan/result.json) · [Loaded class bindings](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/observations.json) · [Member comparison](runs/20261211-221329-pr-json-java-1083-45-review-4c51ca1f/fresh-builds.json)
