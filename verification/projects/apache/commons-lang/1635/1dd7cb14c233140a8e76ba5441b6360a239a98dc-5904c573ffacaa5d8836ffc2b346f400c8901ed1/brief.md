# NumberUtils.createNumber(String): Float shortcut can bypass exact decimal parsing

https://github.com/apache/commons-lang/pull/1635

Compare 1dd7cb14c233140a8e76ba5441b6360a239a98dc with 5904c573ffacaa5d8836ffc2b346f400c8901ed1. The JDK, ordered captured artifacts and freshly compiled public caller are prepared by verification/setups/assembly-commons-lang-1635/request.json.

- Intent. The runtime class is BigDecimal, with the signed lexical coefficient and scale 18. Domain `code >= 0 && code < 3`.
- Control. The short decimals return the expected Float bits, 17 returns Integer, and 1eE throws NumberFormatException. Domain `code >= 0 && code < 3`.
