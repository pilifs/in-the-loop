# Example 341 streaming reader and the deliberately incorrect per-chunk sibling

At the split inside é, the streaming reader returns <code>00e9</code> and the deliberately wrong per-chunk decoder returns <code>fffdfffd</code>. Each reads EOF again.

## What this review found

**Changed by the submitted revision, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the submitted revision than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `units-separate` · The stream sibling keeps 00e9; separate yields fffdfffd at code 3, EOF true on both. The parent `0682e7c7e6f8` gave `00e9`. The submitted revision `0682e7c7e6f8` gave `fffdfffd`. [Parent evidence](../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-stream-61f616af/result.json) · [Fix-side evidence](../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-separate-2aa9c4a8/result.json) · candidate [`RC-f9513f7408`](../../../../../../../review-candidates.md#rc-f9513f7408)


Comparison `0682e7c7e6f84df7062848ae2a5fbc3cfcd5f04f` → `0682e7c7e6f84df7062848ae2a5fbc3cfcd5f04f`.

| Original question | Evidence | First broader obligation or stop |
|---|---|---|
| `units-stream` | covered on the finite original JVM domain | timed-out |
| `eof-stream` | covered on the finite original JVM domain | selector 18, the engine did not finish within the time limit |
| `eof-separate` | covered on the finite original JVM domain | java.lang.String.<init>(byte[], int, int, java.nio.charset.Charset) at chunks.Decoder.decode:9 |
| `units-separate` | refuted on original JVM at selector 3 | The original universal units question is refuted at selector 3. The independent second EOF still holds on the complete finite JVM domain. |

[Frozen claims, controls and falsifiers](plan.json) · [Every arm, receipt and cost](../../../../../experiments/formal-verification-opportunities/comparison.json)
