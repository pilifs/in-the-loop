# [IO-893] Rebuild the BOM buffer when resetting without a mark

The repaired Commons IO JAR preserved all UTF-16 units and the second EOF across 5,578 framed inputs. The parent JAR is outside this registered BOM deployment.



Comparison `16bcc65a493123dfc1eeba7b3943a69acf03e47c` → `4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce`.

| Original question | Evidence | First broader obligation or stop | Open the receipt |
|---|---|---|---|
| `units-bom` | covered on the finite original JVM domain | selector 0 (word/seed-length '', first mask 0, interval [0,1)): the engine did not finish within the time limit | [jvm](../../../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-bom-1c749493/result.json) |
| `eof-bom` | covered on the finite original JVM domain | selector 0 (word/seed-length '', first mask 0, interval [0,1)): ✓ chunks.Inputs#eof(int) satisfies `result == 1` on every input where code >= 0 && code < 5578 && code >= 0 && code < 1 (jvmcontract's own checker (CaDiCaL): 1 properties proved over code: int in 11.1 s; loops unwound 160 times with unwinding assertions)
  vacuity unknown: the tool's own checker gave no verdict on whether any input in the domain reaches the calls (the engin | [jvm](../../../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-bom-1c749493/result.json) |

[Frozen claims, controls and falsifiers](plan.json) · [Every arm, receipt and cost](../../../../../../../experiments/formal-verification-opportunities/comparison.json)
