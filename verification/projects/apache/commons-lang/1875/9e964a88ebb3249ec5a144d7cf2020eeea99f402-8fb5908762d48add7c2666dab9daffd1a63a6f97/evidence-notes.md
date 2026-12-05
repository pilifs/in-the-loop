# Commons Lang #1875

**Covered.** The public abbreviation returns the expected prefix for every registered nonpositive signed offset on the merge. The parent returns a suffix near the signed minimum.

Parent `9e964a88ebb3249ec5a144d7cf2020eeea99f402` and merge `8fb5908762d48add7c2666dab9daffd1a63a6f97`. [Upstream PR](https://github.com/apache/commons-lang/pull/1875)

## Registered question

For abcdefghijklmnop and width 10 every nonpositive signed int offset produces abcdefg....

Domain — all signed int offsets <= 0 on both original releases.

Preservation control — short unchanged string abc and offset zero.

Falsifier — reachable post-call false assertion and JVM replay of a violating offset.

## Evidence

- [Original JVM receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/guided/13/20261205-020000-java-pr-proof-transf-guided-13-d703a8a5/result.json) — passed.
- [Independent bytecode and control receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/assurance/13/20261205-020000-java-pr-proof-transf-assurance-13-d9fd08a4/result.json) — passed.
- [Independent reproduction receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/reproduction/13/20261205-020000-java-pr-proof-transf-reproduction-13-370d1189/result.json) — passed.

| Original side | Independent check |
|---|---|
| fix | full signed-domain conditional string result checked |
| parent | full signed-domain conditional string result checked |

Strict native used bundled CaDiCaL 1.9.5 and records completed bounds and a non-vacuous proof on the merge. The independent checker separately followed the compiled overload and its helpers. Across all 2,147,483,649 nonpositive signed offsets the merge returns `abcdefg...`. The parent returns `...jklmnop` at exactly the lowest 17 offsets and the prefix everywhere else. The independent derivation assumes its stated JVM and JDK string semantics. The study has no independently checked SAT certificate for this run. The original bytecode, boundary replays and deliberately negated post-call control have separate records. [Rules and assurance assumptions](../../../../../experiments/java-pr-proof-transfer-20/assurance13/README.md)

| Side | Stock JBMC | Strict native |
|---|---|---|
| fix | open | qualified bounded proof |
| parent | open | original JVM refutation |

Independent execution used the same ordered original archives and JDK.
The driving code has its own source and class identities.

[Independent operator's scope judgment](../../../../../experiments/java-pr-proof-transfer-20/reproduction/review.json)

## Remaining obligation

The property fixes the ASCII input, marker and width. Other strings, widths, positive offsets and string models have separate obligations.

[Study index](../../../../../experiments/java-pr-proof-transfer-20/results.json) · [Original setup record](../../../../../setups/java-pr-proof-transfer-20/setup-record.json)
