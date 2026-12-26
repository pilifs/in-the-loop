# Overflow of a long product is decided from its leading bits

Math.multiplyExact of longs needs no 128-bit product in the native checker. The leading bits of the factors and the 64-bit product show whether it overflows, and bound the sizes in a chain of products. A product divided by one of its factors is the other exactly where it did not wrap. Every integer circuit is now proved equal to the JDK's bytecode, without exceptions. ArithmeticUtils.pow of Commons Numbers is compared for every base and exponent. A claim over products of three free words can still stay open.

- [bits.rs](../../../../lib/src/bmc/bits.rs)
- [products.rs](../../../../lib/src/bmc/bits/products.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)
- [Products.java](../../../../lib/tests/fixtures/arithmetic/Products.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/bits.rs": "164eabdfe9218102016c3ed0b2cee054707d98a26cddd2bf88bf6cc6029a452a",
    "lib/src/bmc/bits/products.rs": "ae137868a2a16e632d39e6a4186817e30f816bf91eac00904076bc0d34060420",
    "lib/tests/arithmetic.rs": "f34bd83b113727e295e3bb3f3213b289c6846b029f89f450354e6533c491642c",
    "lib/tests/fixtures/arithmetic/Products.java": "16df4abbb1fe8b8073c356f78369c670260ddc55727fdf40f4787fff10363a4e"
  },
  "id": "overflow-from-leading-bits",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Math.multiplyExact of longs needs no 128-bit product in the native checker. The leading bits of the factors and the 64-bit product show whether it overflows, and bound the sizes in a chain of products. A product divided by one of its factors is the other exactly where it did not wrap. Every integer circuit is now proved equal to the JDK's bytecode, without exceptions. ArithmeticUtils.pow of Commons Numbers is compared for every base and exponent. A claim over products of three free words can still stay open.",
  "title": "Overflow of a long product is decided from its leading bits"
}
```
