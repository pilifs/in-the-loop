# Example 341 streaming reader and the deliberately incorrect per-chunk sibling

At the split inside é, the streaming reader returns <code>00e9</code> and the deliberately wrong per-chunk decoder returns <code>fffdfffd</code>. Each reads EOF again.

## What this review found

**Changed by the submitted revision, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the submitted revision than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `units-separate` · The stream sibling keeps 00e9; separate yields fffdfffd at code 3, EOF true on both. The parent `0682e7c7e6f8` gave `00e9`. The submitted revision `0682e7c7e6f8` gave `fffdfffd`. [Parent evidence](../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-stream-61f616af/result.json) · [Fix-side evidence](../../../../../experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-jvm-units-separate-2aa9c4a8/result.json) · candidate [`RC-f9513f7408`](../../../../../../../review-candidates.md#rc-f9513f7408)


Comparison `0682e7c7e6f84df7062848ae2a5fbc3cfcd5f04f` → `0682e7c7e6f84df7062848ae2a5fbc3cfcd5f04f`.

| Original question | Evidence | First broader obligation or stop |
|---|---|---|
| `units-stream` | covered on the finite original JVM domain | Strict baseline receipt outstanding. |
| `eof-stream` | covered on the finite original JVM domain | timed-out |
| `eof-separate` | covered on the finite original JVM domain | java.lang.String.<init>(byte[], int, int, java.nio.charset.Charset) at chunks.Decoder.decode:9 |
| `units-separate` | refuted on original JVM at selector 3 | ✗ Property of chunks.Inputs#units(int) violated: `result == 1` where code >= 0 && code < 5578:
  units(code=5577)
    outcome: 0
  (found by jvmcontract's own checker (CaDiCaL) in 0.9 s searching inputs in [-100000:100000], run on a JVM (JDK 21.0.13), since the interpreter cannot run it; domain code: int)

The input above is a concrete witness: run the method on it. If the property is meant to hold on fewer inputs, narrow it with --assu |

[Frozen claims, controls and falsifiers](plan.json) · [Every arm, receipt and cost](../../../../../experiments/formal-verification-opportunities/comparison.json)
