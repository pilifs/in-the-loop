# Proof Workflow review

Filtering for decimal digits should retain supplementary Unicode digits as whole code points in encounter order.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `ae9c787a68a7`.** The original JVM returned `{"return": "[57],1"}`.

**Landed revision `7e29cde71c6c`.** The original JVM returned `{"return": "[120783, 57],3"}`.

[Landed comparison](https://github.com/apache/commons-lang/compare/ae9c787a68a7a97aead7d2d7e02e78aed56922c9...7e29cde71c6c1673c2dd1d7f88f58416582d7158) · [Submitted PR](https://github.com/apache/commons-lang/pull/1729) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, expect [U+0039] of length 1. After, expect [U+1D7CF,U+0039] of UTF-16 length 3.

Use the input "a" + D + "9".

D is one decimal digit encoded in two UTF-16 code units. Filtering preserves the full digit and encounter order.

Falsifier — The landed output loses a surrogate, substitutes ASCII 1 or emits the wrong order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/change-plan/receipts/b672d9d9c2b46352af43596bbff0407a3d5bd769b6e99a2dc169918225dc8849.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[57],1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/observations.json)
- **fix** · finite original JVM · matched. {"return": "[120783, 57],3"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/observations.json)

### Variation · q2

Before, still [U+0039]. After, [U+0039,U+1D7CF], again of UTF-16 length 3.

Reverse only the order of the two digit tokens, using "a9" + D.

The retention predicate stays identical and only the matching positions change.

Falsifier — The merge sorts the digits or drops D in this position.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/change-plan/receipts/e709c4eb46520c7a3eb7f0dd7f4380b4be216c4612b0bc46044a3667ecd80286.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[57],1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/observations.json)
- **fix** · finite original JVM · matched. {"return": "[57, 120783],3"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/observations.json)

### Control · q3

Both return [U+0967,U+0039].

Pass "a" followed by Devanagari digit U+0967 and ASCII 9.

Both code points are decimal digits in the BMP, each represented by a single char.

Falsifier — Either disappears or is normalized to a different digit.

Independent control — Independent expected readback: Both code points are decimal digits in the BMP, each represented by a single char.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/change-plan/receipts/d0ada130ca5d6566b4429af5806d29c8fe15c96ecffcf1bb69a8efd3531315ab.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[2407, 57],2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/observations.json)
- **fix** · finite original JVM · matched. {"return": "[2407, 57],2"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/observations.json)

### Challenge · q4

Before, expect only ASCII 9. After, expect precisely [U+1D7CF,U+0039] with no isolated surrogate.

Insert a stray high surrogate separated from D by x immediately before D in the main input.

A standalone surrogate is not a decimal digit and cannot consume the following valid pair.

Falsifier — A stray surrogate survives or the adjacent valid digit is skipped.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/change-plan/receipts/7163231f0c6299dd09a4a34ae4f6f53e0b2e4107dfbf7536612256732d56bf5b.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[57],1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/observations.json)
- **fix** · finite original JVM · matched. {"return": "[120783, 57],3"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/observations.json)

### Formal obligation · general

Filtering for decimal digits should retain supplementary Unicode digits as whole code points in encounter order.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR reports loss of the supplementary digit and adds a regression in StringUtilsTest. A count or a check for ASCII 9 cannot distinguish normalization from retention of the actual code point.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.3 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-commons-lang-1729-399d98d9` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-399d98d9/change-plan/receipts/09a3aba91d3691737811df3c7362dd172c5b694ed23bd02e1d6fa020ce16a337.json)

[`20261201-074000-java-pr-fast-follow-commons-lang-1729-399d98d9` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-lang-1729-399d98d9.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-lang-1729-e836b9b9/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
