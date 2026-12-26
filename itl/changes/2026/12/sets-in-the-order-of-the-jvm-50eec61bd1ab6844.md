# The interpreter read a HashSet in the order of insertion

The interpreter confirms every counterexample. It had sets and sorted maps of its own, in the order of insertion and without a look at hashCode, so it could confirm a false alarm. For a method with a loop and a HashSet the checker reported f(0) = 6821, where the JVM gives 6761. It was so since 2026-10-31. The interpreter now runs the JDK's own hashed, linked and sorted sets and maps, and agrees with the JVM on 504 random runs over them. A refutation that rests on the order of a set, and that no JVM repeated, should be asked again.

- [classpath.rs](../../../../lib/src/classpath.rs)
- [natives.rs](../../../../lib/src/interp/natives.rs)
- [conformance.rs](../../../../lib/tests/conformance.rs)
- [Orders.java](../../../../lib/tests/conformance/Orders.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/classpath.rs": "63a025a7f9bf6898fdd03ccca543ba6afd592381ac068b59c901b147fb933607",
    "lib/src/interp/natives.rs": "5e2a85a42afb14c5abdba6706f320490b10d4cc172a0aa178ec00abdfb05b205",
    "lib/tests/conformance.rs": "7f17a5f50ec759483a7cd4cd4bba4391e8ba4100532e7a95127dcee74d4a0906",
    "lib/tests/conformance/Orders.java": "efb6760197e53efa5c01f36e5834dc15de5aa38bcc578cb9ca414a5e15b68ae9"
  },
  "id": "sets-in-the-order-of-the-jvm",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The interpreter confirms every counterexample. It had sets and sorted maps of its own, in the order of insertion and without a look at hashCode, so it could confirm a false alarm. For a method with a loop and a HashSet the checker reported f(0) = 6821, where the JVM gives 6761. It was so since 2026-10-31. The interpreter now runs the JDK's own hashed, linked and sorted sets and maps, and agrees with the JVM on 504 random runs over them. A refutation that rests on the order of a set, and that no JVM repeated, should be asked again.",
  "title": "The interpreter read a HashSet in the order of insertion"
}
```
