# Check the loop and exception paths of the HttpCore slice read

For VF-213, the loop keeps the buffered bytes aligned with the source through the prefix. All three ways of reading a positive slice preserve the next expected byte with separate arrays. Withholding one source byte made the JVM throw during the prefix, the slice or the final read. The strict checker stopped at the opaque error text for the slice control.

- [ShortBody.java](../../../../verification/experiments/proof-03-stateful-io/review/ShortBody.java)
- [raw.tar.gz](../../../../verification/experiments/proof-03-stateful-io/runs/merged/U4/raw.tar.gz)
- [result.json](../../../../verification/experiments/proof-03-stateful-io/runs/merged/U4/result.json)
- [findings.md](../../../../verification/findings.md)

```json
{
  "evidence": {
    "verification/experiments/proof-03-stateful-io/review/ShortBody.java": "41920f1bbe8522dda66cb0aedb8b2d8587825adbd9874e8b77ae30ff1439b348",
    "verification/experiments/proof-03-stateful-io/runs/merged/U4/raw.tar.gz": "2abb91d2fa07a4ca707af0cd88eab9365859e29150e9aa93569d404499965530",
    "verification/experiments/proof-03-stateful-io/runs/merged/U4/result.json": "57b8451507272ff82a64782e378fd8d954e59d48283d35a9b3e5ea1ce83ed8bc",
    "verification/findings.md": "8f1a6b0429a80055dca2b77d346c835a59064dd3519864b513f32ecace500a0f"
  },
  "id": "u4-slice-review",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "For VF-213, the loop keeps the buffered bytes aligned with the source through the prefix. All three ways of reading a positive slice preserve the next expected byte with separate arrays. Withholding one source byte made the JVM throw during the prefix, the slice or the final read. The strict checker stopped at the opaque error text for the slice control.",
  "title": "Check the loop and exception paths of the HttpCore slice read"
}
```
