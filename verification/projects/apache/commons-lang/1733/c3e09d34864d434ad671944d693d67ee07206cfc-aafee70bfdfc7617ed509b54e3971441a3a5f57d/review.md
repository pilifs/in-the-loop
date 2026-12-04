# Proof Workflow review

The floating-point varargs extrema should select the same signed zero as the JDK extrema in either argument order.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `c3e09d34864d`.** The original JVM returned `{"return": "8000000000000000,8000000000000000"}`.

**Landed revision `aafee70bfdfc`.** The original JVM returned `{"return": "0,8000000000000000"}`.

[Landed comparison](https://github.com/apache/commons-lang/compare/c3e09d34864d434ad671944d693d67ee07206cfc...aafee70bfdfc7617ed509b54e3971441a3a5f57d) · [Submitted PR](https://github.com/apache/commons-lang/pull/1733) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent (max,min) = (−0,−0). Landed = (+0,−0).

Use the ordered pair [−0,+0] for both calls.

The parent’s strict comparisons keep the first equal value. JDK Math.max selects positive zero and Math.min selects negative zero.

Falsifier — The merged maximum has the sign bit set or its minimum loses that bit.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-eb82ccf9/change-plan/receipts/2e2f57c47854c09c78e4efb1febbc319460ce6b746058b72b23fac2475fe28ff.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-eb82ccf9/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "8000000000000000,8000000000000000"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,8000000000000000"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/observations.json)

### Variation · q2

Parent gives (+0,+0). Landed gives (+0,−0).

Reverse only the array order to [+0,−0].

Reversing a tie changes which value the parent retains. The mathematical extrema are invariant under permutation.

Falsifier — A different merged sign after reversing the pair.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/change-plan/receipts/60db71c9de6aeb1b37c6830b149db0829a4fbb96758874e9c8e572b2d20f116d.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0,0"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,8000000000000000"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/observations.json)

### Control · q3

Both yield (+1,−1), in (max,min) order.

Supply the two finite values [−1,+1].

Ordinary strict comparisons distinguish these inputs.

Falsifier — Any different returned pair.

Independent control — Independent expected readback: Ordinary strict comparisons distinguish these inputs.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/change-plan/receipts/814265c250e1998a84b1fd03d2d90fe603bebb01f0549f58ebcc81fe12225139.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "3ff0000000000000,bff0000000000000"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/observations.json)
- **fix** · finite original JVM · matched. {"return": "3ff0000000000000,bff0000000000000"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/observations.json)

### Challenge · q4

Parent yields (negative infinity,negative infinity). Landed yields (positive infinity,negative infinity).

Use float[] [−0f,+0f]. Chain each result into 1.0f/result and observe its signed infinity.

IEEE floating division exposes the selected sign through downstream arithmetic independently of a raw-bits assertion.

Falsifier — The max or min reciprocal has the wrong sign.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/change-plan/receipts/39483613dd6895dd2d07560b3b5e3c96ea6008fe3fc1c8f77bae9f8028bcf828.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-Infinity,-Infinity"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/observations.json)
- **fix** · finite original JVM · matched. {"return": "Infinity,-Infinity"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/observations.json)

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

3 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.2 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471/change-plan/receipts/5e131e15c091cd9363aeddba956acec7775477173d2d1ad2c37bc0361fa64579.json)

[`20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-lang-1733-1ba80471.json)

The change-plan attempt `20261201-074000-java-pr-fast-follow-commons-lang-1733-eb82ccf9` first stopped at the JVM did not load the declared caller from the bound entry provider: PublicCaller, expected /tmp/fast-follow-job-kzxgsye4/client.jar, observed [], load records ['[0.108s][info   ][class,load ] PublicCaller source: file:/tmp/fast-follow-job-kzxgsye4/client.jar']. [Original receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-eb82ccf9/change-plan/receipts/6d267807d9bbf40f2c3e36ae5bd777b7f0b7541e242988d56235e8c34b797209.json)

[`20261201-074000-java-pr-fast-follow-commons-lang-1733-eb82ccf9` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-lang-1733-eb82ccf9.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-lang-1733-f39765d2/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
