# Streaming XXH32 across every partition through 17 bytes

All 262,144 fixed histories on each release returned the scalar prefix, empty and final digests, with both framed inputs intact. The strict cold factory still needs its class-loading and startup semantics.



Comparison `45639f68a3c46df4ddb17ec28ce05738272e3349` → `78eae489e8163e4df56735a79dd8ef9c4f4ec056`.

| Original question | Evidence | First broader obligation or stop | Open the receipt |
|---|---|---|---|
| `history-1-7-1` | covered on the finite original JVM domain | java.lang.ClassLoader.loadClass(java.lang.String) at net.jpountz.xxhash.XXHashFactory.classInstance:164 | [jvm](../../../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-history-1-7-1-4916298c/result.json) |
| `history-1-8-0` | covered on the finite original JVM domain | java.lang.ClassLoader.loadClass(java.lang.String) at net.jpountz.xxhash.XXHashFactory.classInstance:166 | [jvm](../../../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-history-1-8-0-1e7d2dff/result.json) |

Shared product limitation **VF-NEW-stream-safe-factory-loader**. The cold checker first stops at `XXHashFactory.classInstance` (line 164 on 1.7.1, line 166 on 1.8.0), calling `ClassLoader.loadClass(String)`. The JVM selected the generated JavaSafe class. A proof from cold entry still needs to account for loader selection, both randomized self-checks and failure propagation.

[1.7.1 cold first attempt](../../../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-monolith-history-1-7-436a0eec/result.json)

[1.8.0 cold first attempt](../../../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-monolith-history-1-8-31318cd4/result.json)

[Frozen claims, controls and falsifiers](plan.json) · [Every arm, receipt and cost](../../../../../../../experiments/formal-verification-opportunities/comparison.json)
