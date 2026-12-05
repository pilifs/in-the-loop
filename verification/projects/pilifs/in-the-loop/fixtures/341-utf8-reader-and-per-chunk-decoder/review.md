# Example 341 streaming reader and the deliberately incorrect per-chunk sibling

At the split inside é, the streaming reader returns <code>00e9</code> and the deliberately wrong per-chunk decoder returns <code>fffdfffd</code>. Each reads EOF again.

**Remaining defect.** The per-chunk decoder loses a split multibyte character. Its two-fixture JVM observations and receipts are registered as `RC-f9513f7408`.

Comparison `0682e7c7e6f84df7062848ae2a5fbc3cfcd5f04f` → `0682e7c7e6f84df7062848ae2a5fbc3cfcd5f04f`.

| Original question | Evidence | First broader obligation or stop | Open the receipt |
|---|---|---|---|
| `units-stream` | covered on the finite original JVM domain | selector 14 (word/seed-length '41c3a9', first mask 0, interval [14,18)): the engine did not finish within the time limit | [jvm](../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-stream-61f616af/result.json) |
| `eof-stream` | covered on the finite original JVM domain | selector 18 (word/seed-length '41f09f9880', first mask 0, interval [18,34)): the engine did not finish within the time limit | [jvm](../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-stream-61f616af/result.json) |
| `eof-separate` | covered on the finite original JVM domain | selector 3530 (mask 0), java.lang.String.<init>(byte[], int, int, java.nio.charset.Charset) at chunks.Decoder.decode:9 | [jvm](../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-separate-2aa9c4a8/result.json) |
| `units-separate` | refuted on original JVM at selector 3 | The original universal units question is refuted at selector 3. The independent second EOF still holds on the complete finite JVM domain. | [jvm](../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-separate-2aa9c4a8/result.json) |

Shared product limitation **VF-NEW-stream-eof-symbolic-slice**. Strict execution stops at `chunks.Decoder.decode:9` constructing a String from a symbolic byte slice, before it observes the second EOF. [First failed operation and receipt](../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-monolith-eof-separat-7fcafcad/result.json)

[Frozen claims, controls and falsifiers](plan.json) · [Every arm, receipt and cost](../../../../../experiments/formal-verification-opportunities/comparison.json)
