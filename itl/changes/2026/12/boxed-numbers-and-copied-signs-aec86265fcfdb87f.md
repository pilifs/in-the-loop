# Boxed numbers compare and convert as the JVM does

The native checker runs the conversions, equals, hashCode and compareTo of all boxed numbers from the selected image, by their own type or through Comparable. signum and copySign are circuits, and rint is evaluated like floor and ceil. For the sign of a NaN, which Math.copySign may drop, a proof holds for both signs. The interpreter converts a boxed double past the int range as the JVM does, where intValue of 1e10 wrapped. Nine deliberate faults in these rules were each caught by a test.

- [floating.rs](../../../../lib/src/bmc/floating.rs)
- [classpath.rs](../../../../lib/src/classpath.rs)
- [natives.rs](../../../../lib/src/interp/natives.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/floating.rs": "a99adda7e0a566752efa2d980d11211c57c7df62da08ef5862866b225e402229",
    "lib/src/classpath.rs": "050f640c1e8b07e3d6fb59254fd5a961ac8a757e5e1ff0899e9486af22ddcc6d",
    "lib/src/interp/natives.rs": "1d366582e49a7cbbb0f81e55a99f150fdd7025ec694981ed060ca5f3bf58854a",
    "lib/tests/arithmetic.rs": "b8f9729ac769b2995cd2bfefbfe50660fad233ba9fe0273a6ab6d46c492699d4"
  },
  "id": "boxed-numbers-and-copied-signs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The native checker runs the conversions, equals, hashCode and compareTo of all boxed numbers from the selected image, by their own type or through Comparable. signum and copySign are circuits, and rint is evaluated like floor and ceil. For the sign of a NaN, which Math.copySign may drop, a proof holds for both signs. The interpreter converts a boxed double past the int range as the JVM does, where intValue of 1e10 wrapped. Nine deliberate faults in these rules were each caught by a test.",
  "title": "Boxed numbers compare and convert as the JVM does"
}
```
