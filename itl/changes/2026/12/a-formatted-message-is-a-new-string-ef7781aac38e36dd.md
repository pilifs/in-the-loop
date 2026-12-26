# A message that String.format makes is a new String

String.format of a constant pattern whose conversions all have an argument they take gives a new String whose text is a named limit, with or without a Locale. So an exception with such a message is thrown and caught like any other. The older rule for the integer messages of one form of constructor is part of it now. A JVM was asked for the 1,028 patterns that the rule takes of a grid of 178,712, which showed one mistake before the rule was used: a null cut to a precision of zero leaves an empty text, which may be the literal.

- [formats.rs](../../../../lib/src/bmc/formats.rs)
- [Patterns.java](../../../../lib/tests/conformance/Patterns.java)
- [Messages.java](../../../../lib/tests/fixtures/arithmetic/Messages.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/formats.rs": "48eee2b48c0868cc0719022a674d39a77a62f962687729331789ba1ca17cd0e0",
    "lib/tests/conformance/Patterns.java": "2c0b2e02dfdfe8db0a489ff31f8bc9cac82ed376ccbea0df1253684482ee4ecd",
    "lib/tests/fixtures/arithmetic/Messages.java": "a1df00b8d8a91518131a968ba6b62956989a72f50a9825b6bad95cca90bac933"
  },
  "id": "a-formatted-message-is-a-new-string",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "String.format of a constant pattern whose conversions all have an argument they take gives a new String whose text is a named limit, with or without a Locale. So an exception with such a message is thrown and caught like any other. The older rule for the integer messages of one form of constructor is part of it now. A JVM was asked for the 1,028 patterns that the rule takes of a grid of 178,712, which showed one mistake before the rule was used: a null cut to a precision of zero leaves an empty text, which may be the literal.",
  "title": "A message that String.format makes is a new String"
}
```
