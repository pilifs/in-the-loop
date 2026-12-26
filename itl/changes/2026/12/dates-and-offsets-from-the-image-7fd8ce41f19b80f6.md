# Claims over LocalDate, LocalTime, ZoneOffset and their units are decided

The native checker runs the value classes of java.time from the JDK image. An offset of any second in range is one symbolic object with the identity the JDK 21 cache gives it, so OffsetDate.until of ThreeTen-Extra is decided for every offset to the second. A constant divider is only as wide as its divisor. now() stays a named gap, and zone offsets on JDK 25 stop at its atomic array.

- [bits.rs](../../../../lib/src/bmc/bits.rs)
- [calendar.rs](../../../../lib/src/bmc/calendar.rs)
- [classpath.rs](../../../../lib/src/classpath.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)
- [Dates.java](../../../../lib/tests/fixtures/arithmetic/Dates.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/bits.rs": "b0777246dc7cab161c296121a89f327cc37f429080601a7b11c5136371d22aad",
    "lib/src/bmc/calendar.rs": "7264e3eb15f9557687bd22d33da4282cfcc04ccd190f6dfa5c8c9ca1b20e2dbe",
    "lib/src/classpath.rs": "95405f2af0267817af4fc4e44463f58916fe05f1f927e560746764e247574b3b",
    "lib/tests/arithmetic.rs": "72bedb4b45f56019838c9981eae328f35665d22e47be096bc348696f8d9577bb",
    "lib/tests/fixtures/arithmetic/Dates.java": "14779aae7b265ed76be088b5ecc0bf57f125ac9e8176306d67c74ccbbb7fccfe"
  },
  "id": "dates-and-offsets-from-the-image",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The native checker runs the value classes of java.time from the JDK image. An offset of any second in range is one symbolic object with the identity the JDK 21 cache gives it, so OffsetDate.until of ThreeTen-Extra is decided for every offset to the second. A constant divider is only as wide as its divisor. now() stays a named gap, and zone offsets on JDK 25 stop at its atomic array.",
  "title": "Claims over LocalDate, LocalTime, ZoneOffset and their units are decided"
}
```
