# Check the loop and exception paths of the HttpCore zero-length read

For VF-214, the buffer and source positions in the recorded loop invariant exclude an early end of input. Two decimal conversions can produce the error message, but HttpCore then reads its text. Withholding one byte while keeping the expected array intact made the JVM throw and stopped the strict checker on that read. The review covers the landing and this one question.

- [ShortBody.java](../../../../verification/experiments/proof-03-stateful-io/review/ShortBody.java)
- [raw.tar.gz](../../../../verification/experiments/proof-03-stateful-io/runs/merged/U4/raw.tar.gz)
- [result.json](../../../../verification/experiments/proof-03-stateful-io/runs/merged/U4/result.json)
- [findings.md](../../../../verification/findings.md)

```json
{
  "evidence": {
    "verification/experiments/proof-03-stateful-io/review/ShortBody.java": "79bea17a6d5f6b35a8559f39f99d95caa47e20d03012d3384fc332d04e8e021a",
    "verification/experiments/proof-03-stateful-io/runs/merged/U4/raw.tar.gz": "2abb91d2fa07a4ca707af0cd88eab9365859e29150e9aa93569d404499965530",
    "verification/experiments/proof-03-stateful-io/runs/merged/U4/result.json": "57b8451507272ff82a64782e378fd8d954e59d48283d35a9b3e5ea1ce83ed8bc",
    "verification/findings.md": "ca0cbb5ab34606be2eb7846f1fd9a99b6d16c67bed617a73aa578b668e444043"
  },
  "id": "u4-empty-read-review",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "For VF-214, the buffer and source positions in the recorded loop invariant exclude an early end of input. Two decimal conversions can produce the error message, but HttpCore then reads its text. Withholding one byte while keeping the expected array intact made the JVM throw and stopped the strict checker on that read. The review covers the landing and this one question.",
  "title": "Check the loop and exception paths of the HttpCore zero-length read"
}
```
