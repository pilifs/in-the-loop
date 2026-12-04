# Proof Workflow review

Converting a floating-point number to an integral target should reject a value that falls outside the target’s range.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `e52815a5cbb0`.** The original JVM returned `{"return": "Long/9223372036854775807"}`.

**Landed revision `a13ae0678b35`.** The original JVM returned `{"return": "IllegalArgumentException"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/e52815a5cbb01bc9f3a585f1425644091f38d820...a13ae0678b35b4d676f47ce3b05c0acae8b38163) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37586) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, expect Long.MAX_VALUE. After, expect IllegalArgumentException.

Use x = 0x1.0p63, exactly +2^63.

The largest signed long is 2^63 − 1. Narrowing via Double.longValue() saturates at that limit.

Falsifier — The positive boundary returns a Long on the merge or raises no overflow signal.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/change-plan/receipts/90af7a52008fcc40a65503872eb56d14e5b4a4935e57728ffc57c06c66ec1b93.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "Long/9223372036854775807"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/observations.json)
- **fix** · finite original JVM · matched. {"return": "IllegalArgumentException"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/observations.json)

### Variation · q2

Both return Long.MIN_VALUE exactly.

Change only the sign, x = -0x1.0p63.

The signed range includes its negative endpoint. Rejection at both endpoints would lose one legal value.

Falsifier — The merge rejects or rounds the negative endpoint.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/change-plan/receipts/12f66aef09058af2ac0db3c591836dc6099929e8887ceba8578edf8162fa45b2.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "Long/-9223372036854775808"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/observations.json)
- **fix** · finite original JVM · matched. {"return": "Long/-9223372036854775808"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/observations.json)

### Control · q3

Both return Long(-1).

Use -1.75 with the same target.

In-range conversion truncates towards zero.

Falsifier — Either returns -2, a different type or an exception.

Independent control — Independent expected readback: In-range conversion truncates towards zero.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/change-plan/receipts/355522d9fa02ce1e6f19241cf53ee3d0e46aa892a850c0fb0f7b98eba32a70a5.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "Long/-1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/observations.json)
- **fix** · finite original JVM · matched. {"return": "Long/-1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/observations.json)

### Challenge · q4

Before, expect BigInteger.valueOf(Long.MAX_VALUE). After, expect the integer 100000000000000000000.

At public DefaultConversionService.convert, hold the source 1.0e20 fixed and target BigInteger.class.

10^20 lies beyond signed long yet is exactly representable as this double and has an integral BigInteger representation.

Falsifier — The service clips the result on the merge, throws for this finite input or drops decimal places.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/change-plan/receipts/3ac1db3dd86cfed90e9dee1687e1f41be1c319f37a66086933edb40952d77bca.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "9223372036854775807"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/observations.json)
- **fix** · finite original JVM · matched. {"return": "100000000000000000000"} [Evidence](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/observations.json)

### Formal obligation · general

Converting a floating-point number to an integral target should reject a value that falls outside the target’s range.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR reports both saturation and the conversion-service case. NumberUtilsTests covers range handling. Asserting that a conversion merely succeeds would lose the large integer silently.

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
The first useful job result arrived 32.6 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-spring-framework-375-28bf2933/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
