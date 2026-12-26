# Two boxed Integers compared with == are refuted at 128

Whether two boxes of one number are one object depends on a setting of the JVM, so the checker left such claims open. An input that fails while the JVM keeps the boxes up to 127, as it does unless told otherwise, is now a counterexample. Both versions of a pair run under one such limit, and their maps and sets of boxed numbers are followed like those of a single version. A method reference boxes a number that it is given.

- [mod.rs](../../../../lib/src/bmc/mod.rs)
- [runtime.rs](../../../../lib/src/bmc/runtime.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)
- [Boxed.java](../../../../lib/tests/fixtures/arithmetic/Boxed.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/mod.rs": "a01d982f6f7ea07ebc6e245f014a4df2b285f380f44a1e8cd6db26dfadca37fc",
    "lib/src/bmc/runtime.rs": "7c143484b310c378079db1e4b15f05b8e67c4679726f68ae64275bfb1eba5e36",
    "lib/tests/arithmetic.rs": "104a1630967ffa9dfaa72013c100a5e89e3f0623892771220f820997a075968e",
    "lib/tests/fixtures/arithmetic/Boxed.java": "f4495bc20e5a7675eb95272822bfdcb3193c39d14f5ee04b08d0cb104d9af96e"
  },
  "id": "boxed-integers-compared-by-reference",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Whether two boxes of one number are one object depends on a setting of the JVM, so the checker left such claims open. An input that fails while the JVM keeps the boxes up to 127, as it does unless told otherwise, is now a counterexample. Both versions of a pair run under one such limit, and their maps and sets of boxed numbers are followed like those of a single version. A method reference boxes a number that it is given.",
  "title": "Two boxed Integers compared with == are refuted at 128"
}
```
