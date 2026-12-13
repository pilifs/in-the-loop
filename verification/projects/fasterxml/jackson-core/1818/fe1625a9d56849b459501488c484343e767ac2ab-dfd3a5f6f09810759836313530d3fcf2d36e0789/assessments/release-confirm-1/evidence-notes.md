# Decimal first, then long on a floating token

**Report draft for Jackson Core #1818, 2026-12-13.** The precision repair makes the long result independent of getter order. That costs an exact integer and an overflow check that callers previously obtained by reading the decimal first. Should an exactly integral decimal outside the signed long range still signal overflow, regardless of getter order?

Run this with JDK 21 in this directory against `com.fasterxml.jackson.core:jackson-core:2.23.1`.

```sh
java -cp jackson-core-2.23.1.jar DecimalLong.java
```

| Exact decimal returned | Independent `longValueExact()` | Parent and 2.22.4 after decimal | Merge, 2.23.0, 2.23.1 and both 2.x pins after decimal | Direct on all seven |
|---|---|---|---|---|
| 9007199254740993.0 | 9007199254740993 | 9007199254740993 | 9007199254740992 | 9007199254740992 |
| 9223372036854775808.0 | overflow | InputCoercionException | 9223372036854775807 | 9223372036854775807 |

Each order uses a new default `JsonFactory` and a new String parser. Both controls, 2⁵³ and 2⁶³ − 1024, survive both orders on every side. For 0.1, the float-first read on 2.22.4 and the parent widens the float. All later sides recover the nearest double. The reverse order works throughout. Separately, only 2.22.4 threw `IllegalStateException: cannot get BigInteger from current parser state` on [#1814](https://github.com/FasterXML/jackson-core/issues/1814). The type was BIG_INTEGER and the intermediate double agreed with the JDK even there.

## Scope and intent

[PR #1818](https://github.com/FasterXML/jackson-core/pull/1818) deliberately takes floating-token long values through binary64. The [API documentation](https://github.com/FasterXML/jackson-core/blob/89da16dd1a3eaab702d911b10a949aecac8d78ed/src/main/java/com/fasterxml/jackson/core/JsonParser.java#L1925-L1944) describes double conversion and allows overflow checks. It also says “int” in the long getter. The [landed test](https://github.com/FasterXML/jackson-core/blob/dfd3a5f6f09810759836313530d3fcf2d36e0789/src/test/java/com/fasterxml/jackson/core/read/NumberDeferredAccess1814Test.java#L117-L178) compares sequences to fresh access. Agreement with a fresh long getter therefore passes even when both orders lose the exact value.

At [the December tip](https://github.com/FasterXML/jackson-core/blob/89da16dd1a3eaab702d911b10a949aecac8d78ed/src/main/java/com/fasterxml/jackson/core/base/ParserBase.java#L1120-L1131), binary64 rounds 2⁵³ + 1 down and makes the upper comparison limit equal to 2⁶³. Equality passes the greater-than check. Java narrowing then saturates. The first behavior follows the stated conversion choice. The second loses a prior overflow signal. Whether maintainers want to preserve that signal is open.

[The later fix](https://github.com/FasterXML/jackson-core/commit/43c7616c27d4bcabf5b9b123399dcda2941a0f22) addresses [#1828](https://github.com/FasterXML/jackson-core/issues/1828) and decimal conversion exceptions. The [release notes](https://github.com/FasterXML/jackson-core/blob/89da16dd1a3eaab702d911b10a949aecac8d78ed/release-notes/VERSION-2.x#L17-L70) list it under unreleased 2.24.0. They place the access-order change in 2.23.0 and symbol-table changes in 2.23.1. The two release ParserBase class digests match each other. Both tips include the later fix and have the same ParserBase class digest as one another.

The 2026-12-13 issue and PR search covered [both getters](https://github.com/FasterXML/jackson-core/issues?q=%22getLongValue%22+%22getDecimalValue%22), [overflow](https://github.com/FasterXML/jackson-core/issues?q=%22getLongValue%22+overflow) and [each](https://github.com/FasterXML/jackson-core/issues?q=%229007199254740993%22) [literal](https://github.com/FasterXML/jackson-core/issues?q=%229223372036854775808%22). [#550](https://github.com/FasterXML/jackson-core/issues/550) concerns rejection of an in-range integer. [#878](https://github.com/FasterXML/jackson-core/pull/878) concerns parsing performance. No exact duplicate surfaced. Filing remains with the user.

[PR pair](review.md) · [Release bytes](confirmation/releases.json) · [November tip](confirmation/nov29.json) · [December tip](confirmation/dec13.json) · [Full caller](public/caller/PublicCaller.java) · [Receipt readback](readback.json)
