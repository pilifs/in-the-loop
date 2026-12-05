# Streaming MurmurHash3 across updates and restart

The original JVM passed 990 sample checks on each release. The checked transition proofs below cover symbolic bytes and seeds; the per-release rows give their independent qualification status.



Comparison `af7b94750e2178b8437d9812b28e36ac87a455f2` → `c89d2af770f05457fbefa5fb4713c888bf177fb2`.

| Original question | Evidence | First broader obligation or stop | Open the receipt |
|---|---|---|---|
| `chunks-1-14` | transition certificate recorded; independent exact-class check open | the engine did not finish within the time limit | [transition](../../../../../../../experiments/formal-verification-opportunities/receipts/20261205-071653-formal-stream-clean-transition-chunks-1-1edcf35c/result.json) |
| `chunks-1-15` | transition certificate recorded; independent exact-class check open | the engine did not finish within the time limit | [transition](../../../../../../../experiments/formal-verification-opportunities/receipts/20261205-071653-formal-stream-clean-transition-chunks-1-f65a3d9f/result.json) |
| `resetthree-1-14` | transition certificate recorded; independent exact-class check open | the engine did not finish within the time limit | [transition](../../../../../../../experiments/formal-verification-opportunities/receipts/20261205-071653-formal-stream-clean-transition-resetthre-b6f0cc55/result.json) |
| `resetthree-1-15` | transition certificate recorded; independent exact-class check open | the engine did not finish within the time limit | [transition](../../../../../../../experiments/formal-verification-opportunities/receipts/20261205-071653-formal-stream-clean-transition-resetthre-25d3400e/result.json) |

[Frozen claims, controls and falsifiers](plan.json) · [Every arm, receipt and cost](../../../../../../../experiments/formal-verification-opportunities/comparison.json)
