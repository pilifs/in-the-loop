# Proof Workflow review

A POJO node wrapping a JDK integral Number should expose its exact decimal value on conversion.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `b2ab08ea9d80`.** The original JVM returned `{"return": "9007199254740992"}`.

**Landed revision `66ade1767434`.** The original JVM returned `{"return": "9007199254740993"}`.

[Landed comparison](https://github.com/FasterXML/jackson-databind/compare/b2ab08ea9d8021c2bee036951bbaae2b44402f59...66ade176743438d3b8247348465aa31eb95e24f7) · [Submitted PR](https://github.com/fasterxml/jackson-databind/pull/6479) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, `9007199254740992`. After, `9007199254740993`.

Set the counter to `9007199254740993` (2⁵³+1).

Binary64 cannot represent the odd integer between the two neighboring even numbers. Decimal and `long` both can.

Falsifier — The parent preserves the odd value or the merge rounds it.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/change-plan/receipts/ddc5920a5d9ac8fa3125f5206d1b93c4773d7da09077dc24c18fcd827b16c089.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "9007199254740992"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/observations.json)
- **fix** · finite original JVM · matched. {"return": "9007199254740993"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/observations.json)

### Variation · q2

Both return exactly `9007199254740992`.

Change only the counter value to `9007199254740992` (2⁵³).

A power of two is exactly representable in binary64.

Falsifier — Either result differs numerically.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/change-plan/receipts/bcfe9d40fcdf1ed029c436bbec6d6bf12f178b77fcc63f11322d3ea913227fd4.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "9007199254740992"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/observations.json)
- **fix** · finite original JVM · matched. {"return": "9007199254740992"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/observations.json)

### Control · q3

Both return `2.5`.

Wrap a custom `Number` whose `doubleValue()` is `2.5` and `longValue()` is `2`.

The fractional half is observable and exactly representable.

Falsifier — Either truncates the result to `2`.

Independent control — Independent expected readback: The fractional half is observable and exactly representable.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/change-plan/receipts/9efa55e27b6b1d1224d91351308938e662e1259de6d5b28b01de9712eb05fbde.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2.5"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/observations.json)
- **fix** · finite original JVM · matched. {"return": "2.5"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/observations.json)

### Challenge · q4

On the parent both give the rounded value from Intent, with a present optional. On the merge both give the exact odd value, also present.

At 2⁵³+1 read the same node via `asDecimal(BigDecimal.ZERO)` and `asDecimalOpt()`.

A supported non-null number should produce the same value through all three accessors.

Falsifier — The default is returned, the optional is empty, or the decimal depends on the accessor.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/change-plan/receipts/04a20291394bc3b9ba2e71999108eded20721a33a47953fc0f99e9ea0bca19dd.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "9007199254740992,true,9007199254740992"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/observations.json)
- **fix** · finite original JVM · matched. {"return": "9007199254740993,true,9007199254740993"} [Evidence](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/observations.json)

### Formal obligation · general

A POJO node wrapping a JDK integral Number should expose its exact decimal value on conversion.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR’s historical `Long.MAX_VALUE` example and `POJONodeTest`’s atomic and adder examples locate the precision loss. Successful conversion or agreement between two rounded results misses the lost unit. The paired observations remain predictions.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 21.2 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-jackson-databind-647-0ed36197/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
