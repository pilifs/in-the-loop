# Fragment spelling on the original JSON-java revisions

## Deployment and fixture

Both sides use the root Maven bundle from the caller-runtime task for case `pr-1083`. The prepared producer retained the build inventories. Its declared outputs do not include the JAR payloads. The proof worker therefore repeats that task on each exact source revision with Maven 3.10.0, Temurin 8u512 and the prepared dependencies. The job requests a fixed ZIP timestamp of 2024-01-01 UTC. Each launch has one project JAR and no runtime dependencies. The worker records the whole archive it actually used and compares its members against the corresponding producer inventory. [Input lock](../../../../../../../setups/pr-json-java-1083-fdd889a05ba3/input-lock.json) · [Producer inventories, receipts and role bindings](handoff.json) · [Frozen launch order](public/runtime.json)

The seven String histories and isolated Boolean predicate use a new caller. The sibling registration supplied the earlier spelling predictions, and the generated plan supplies the ordinary-letter control and the one-tilde variation. The previous review of the same two revisions supplied measured JSON class identities and the change-plan adapter pattern. The ordinary-token and empty-root controls each have an independent history. Before submission, the pinned compiler compiled the caller against a locally available JSON-java 20260522 API to predict the class digest. Both proof jobs compile it again against this comparison's actual project archive. [Public caller](public/caller/PublicCaller.java) · [Predictions and byte bindings](plan.json) · [Earlier evidence](../../evidence-notes.md)

## Compound lookup remains open

The earlier `roundTripsForward(0)` checked both a two-token spelling and a nested leaf lookup. On both pins its first strict operation outside checker support was `java.util.HashSet(Collection)` in `org.json.JSONObject.<clinit>`, line 152. The isolated slash equality asks only what the writer returns. A strict result for that equality leaves the compound proof open. [Parent first receipt](../../runs/20261211-111230-pr-json-java-1083-fd-review-e69a7ddc/native-parent.json) · [Landed first receipt](../../runs/20261211-111230-pr-json-java-1083-fd-review-e69a7ddc/native-fix.json)

## Upstream regression scope

The pinned repository test changed its tilde expectation and added an ordered mixed-token path and a distinction between the literal keys `~1` and `/`. The offline setup ran 36 tests on the parent and 38 on the merge. [Frozen source routing](routing.json) · [JSONPointerTest receipt](../../../../../../../readiness/receipts/7558ce8653db2e386a479b270477927e0c984b2af916dbfe60089004ff2bba64.json)
