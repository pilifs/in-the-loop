# The interpreter gave wrong values for some thirty JDK methods over primitives

floorMod overflowed with a divisor over 2^30, and floorDiv of the least int by minus one ended in a panic. With those two corrected, a comparison with the JVM showed 29 more of 208 methods, among them Math.round of 0.49999999999999994, Byte.toUnsignedLong, Short.reverseBytes, clamp with its bounds exchanged and Character.isWhitespace of 28 to 31. A replay could lose a real counterexample, and a derived contract could state a wrong value. The own checker's circuits were right. A test now holds every such model to the JVM.

- [natives.rs](../../../../lib/src/interp/natives.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)
- [Reference.java](../../../../lib/tests/fixtures/arithmetic/Reference.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/interp/natives.rs": "9f35a4104262be8445a09249bf7368c3360394c18af92744fea0aba99499aa1b",
    "lib/tests/arithmetic.rs": "a577543a07b88bb5bc698d148e94ea7c63c5508351c1193107ca037fee5b759b",
    "lib/tests/fixtures/arithmetic/Reference.java": "a21bd0063f1fa476dddb3c86b012ff91a32c35b0f1432d2d94afd0cb40cc8720"
  },
  "id": "interpreter-jdk-arithmetic",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "floorMod overflowed with a divisor over 2^30, and floorDiv of the least int by minus one ended in a panic. With those two corrected, a comparison with the JVM showed 29 more of 208 methods, among them Math.round of 0.49999999999999994, Byte.toUnsignedLong, Short.reverseBytes, clamp with its bounds exchanged and Character.isWhitespace of 28 to 31. A replay could lose a real counterexample, and a derived contract could state a wrong value. The own checker's circuits were right. A test now holds every such model to the JVM.",
  "title": "The interpreter gave wrong values for some thirty JDK methods over primitives"
}
```
