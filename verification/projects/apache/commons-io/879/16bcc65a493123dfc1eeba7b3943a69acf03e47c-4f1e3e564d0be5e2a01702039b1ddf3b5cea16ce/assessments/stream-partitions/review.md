# [IO-893] Rebuild the BOM buffer when resetting without a mark

The repaired Commons IO JAR preserved all UTF-16 units and the second EOF across 5,578 framed inputs. The parent JAR is outside this registered BOM deployment.



Comparison `16bcc65a493123dfc1eeba7b3943a69acf03e47c` → `4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce`.

| Original question | Evidence | First broader obligation or stop | Open the receipt |
|---|---|---|---|
| `units-bom` | covered on the finite original JVM domain | selector 14 (word/seed-length '41c3a9', first mask 0, interval [14,18)): the engine did not finish within the time limit | [jvm](../../../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-bom-1c749493/result.json) |
| `eof-bom` | covered on the finite original JVM domain | selector 14 (word/seed-length '41c3a9', first mask 0, interval [14,18)): the engine did not finish within the time limit | [jvm](../../../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-bom-1c749493/result.json) |

[Frozen claims, controls and falsifiers](plan.json) · [Every arm, receipt and cost](../../../../../../../experiments/formal-verification-opportunities/comparison.json)
