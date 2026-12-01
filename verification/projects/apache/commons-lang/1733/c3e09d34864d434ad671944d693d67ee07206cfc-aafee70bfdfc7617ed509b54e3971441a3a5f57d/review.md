# Proof Workflow review

The floating-point varargs extrema should select the same signed zero as the JDK extrema in either argument order.

**Parent.** The original JVM returned `{"return": "8000000000000000,8000000000000000"}`.

**Submitted revision.** The original JVM returned `{"return": "0,8000000000000000"}`.

[Landed comparison](https://github.com/apache/commons-lang/compare/c3e09d34864d434ad671944d693d67ee07206cfc...aafee70bfdfc7617ed509b54e3971441a3a5f57d) · [Submitted PR](https://github.com/apache/commons-lang/pull/1733) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent (max,min) = (−0,−0). Landed = (+0,−0).

Use the ordered pair [−0,+0] for both calls.

The parent’s strict comparisons keep the first equal value. JDK Math.max selects positive zero and Math.min selects negative zero.

Falsifier — The merged maximum has the sign bit set or its minimum loses that bit.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — the JVM did not load the declared caller from the bound entry provider. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/change-plan/receipts/5e131e15c091cd9363aeddba956acec7775477173d2d1ad2c37bc0361fa64579.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "8000000000000000,8000000000000000"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,8000000000000000"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/observations.json)

### Variation · q2

Parent gives (+0,+0). Landed gives (+0,−0).

Reverse only the array order to [+0,−0].

Reversing a tie changes which value the parent retains. The mathematical extrema are invariant under permutation.

Falsifier — A different merged sign after reversing the pair.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — the JVM did not load the declared caller from the bound entry provider. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/change-plan/receipts/a4d0d06e6b617ec0a7cc18fb8f45598f711d8c377cf7ea03a6c827f29e2c2926.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,8000000000000000"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/observations.json)

### Control · q3

Both yield (+1,−1), in (max,min) order.

Supply the two finite values [−1,+1].

Ordinary strict comparisons distinguish these inputs.

Falsifier — Any different returned pair.

Independent control — Independent expected readback: Ordinary strict comparisons distinguish these inputs.

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — the JVM did not load the declared caller from the bound entry provider. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/change-plan/receipts/948e8907a352dca67d736a185698aecbcbe092a4933e90afa3e9dda5642b66b3.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "3ff0000000000000,bff0000000000000"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/observations.json)
- **fix** · finite original JVM · matched. {"return": "3ff0000000000000,bff0000000000000"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/observations.json)

### Challenge · q4

Parent yields (negative infinity,negative infinity). Landed yields (positive infinity,negative infinity).

Use float[] [−0f,+0f]. Chain each result into 1.0f/result and observe its signed infinity.

IEEE floating division exposes the selected sign through downstream arithmetic independently of a raw-bits assertion.

Falsifier — The max or min reciprocal has the wrong sign.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — the JVM did not load the declared caller from the bound entry provider. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/change-plan/receipts/3e9435b7fa95738adefbb66b5be7bccfee67212d30388a3fd0f69c5d6a8ed3a5.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-Infinity,-Infinity"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/observations.json)
- **fix** · finite original JVM · matched. {"return": "Infinity,-Infinity"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/observations.json)

### Formal obligation · general

The floating-point varargs extrema should select the same signed zero as the JDK extrema in either argument order.

All supported inputs and caller histories at this public entry on the two pinned revisions.

NumberUtilsTest asserts raw signed-zero bits for float and double in both orders. Ordinary == regards the two zeros as equal and can hide the regression.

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
The first useful job result arrived 17.2 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/change-plan/receipts/5e131e15c091cd9363aeddba956acec7775477173d2d1ad2c37bc0361fa64579.json)

[`20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
