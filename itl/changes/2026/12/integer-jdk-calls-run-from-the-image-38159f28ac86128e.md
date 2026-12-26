# Integer methods of the JDK are no gap any more

The strict native checker runs a static JDK method that takes integers and gives one or a String from the selected image's bytecode when nothing it reaches is a gap. That is 139 public methods on JDK 25 and 115 on JDK 21. Both counts of trailing zeros are circuits. Each integer circuit is proved equal to the JDK's bytecode on every operand, except multiplyExact on a long, which is compared on chosen operands.

- [gaps.rs](../../../../lib/src/bmc/gaps.rs)
- [integers.rs](../../../../lib/src/bmc/integers.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/gaps.rs": "a06fcf9adba1ac5af725b63e248b8bbb87ec601e8f962fefd731b8db2c2eba8d",
    "lib/src/bmc/integers.rs": "a91c4c4c7c506f33eb5174de36cd918e85acaddb0ddcfcba83a9094a3d21535b",
    "lib/tests/arithmetic.rs": "a577543a07b88bb5bc698d148e94ea7c63c5508351c1193107ca037fee5b759b"
  },
  "id": "integer-jdk-calls-run-from-the-image",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The strict native checker runs a static JDK method that takes integers and gives one or a String from the selected image's bytecode when nothing it reaches is a gap. That is 139 public methods on JDK 25 and 115 on JDK 21. Both counts of trailing zeros are circuits. Each integer circuit is proved equal to the JDK's bytecode on every operand, except multiplyExact on a long, which is compared on chosen operands.",
  "title": "Integer methods of the JDK are no gap any more"
}
```
