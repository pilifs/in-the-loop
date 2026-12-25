# Proof Workflow review

S02 · Reading an integer with a default function should preserve the full 32-bit value, including when a map entry is present.

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `b219ccbe7b95`.** The original JVM observation was `{"return": "-24,[]"}`.

**Landed revision `6171ecbb1dc8`.** The original JVM observation was `{"return": "1000,[]"}`.

[Landed comparison](https://github.com/apache/commons-collections/compare/b219ccbe7b95250abd3ba3143edf340b7fad1943...6171ecbb1dc89f3e2d3bae659b6364995fbc6027) · [Submitted PR](https://github.com/apache/commons-collections/pull/704) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · S02.1

Parent returns −24; merge returns 1000. The callback log is empty on both.

Use one mapping k → 1000.

1000 modulo 256 is 232, which sign-extends from byte to −24. The entry already supplies the int.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — An eager callback contributes one log entry even for an equal stored value.

Distinguishing public observation — Use one mapping k → 1000. Compare the complete registered return or exception.

Independent control — S02.3

Independent control — S02.3

- **parent** · finite original JVM · matched. {"return": "-24,[]"} [Evidence](runs/20261215-095516-pr-commons-collect-7-review-93880be3/observations.json)
- **fix** · finite original JVM · matched. {"return": "1000,[]"} [Evidence](runs/20261215-095516-pr-commons-collect-7-review-93880be3/observations.json)

### Variation · S02.2

Parent returns 24; merge returns −1000. Neither invokes the callback.

Change only the map value to −1000.

The low eight bits of −1000 denote signed byte 24.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — An eager callback contributes one log entry even for an equal stored value.

Distinguishing public observation — Change only the map value to −1000. Compare the complete registered return or exception.

Independent control — S02.3

Independent control — S02.3

- **parent** · finite original JVM · matched. {"return": "24,[]"} [Evidence](runs/20261215-095516-pr-commons-collect-7-review-93880be3/observations.json)
- **fix** · finite original JVM · matched. {"return": "-1000,[]"} [Evidence](runs/20261215-095516-pr-commons-collect-7-review-93880be3/observations.json)

### Control · S02.3

Both return 127 with an empty callback log.

Use 127 as the map value.

127 fits both byte and int unchanged.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — An eager callback contributes one log entry even for an equal stored value.

Distinguishing public observation — Use 127 as the map value. Compare the complete registered return or exception.

Independent control — S02.3

Independent control — S02.3

- **parent** · finite original JVM · matched. {"return": "127,[]"} [Evidence](runs/20261215-095516-pr-commons-collect-7-review-93880be3/observations.json)
- **fix** · finite original JVM · matched. {"return": "127,[]"} [Evidence](runs/20261215-095516-pr-commons-collect-7-review-93880be3/observations.json)

### Challenge · S02.4

Parent returns −1; merge returns 2147483647. Both log exactly [k].

Remove the entry. Retain the recording function returning Integer.MAX_VALUE.

The callback value has low byte FF and is an already-valid full int. Its key is independently visible.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — An eager callback contributes one log entry even for an equal stored value.

Distinguishing public observation — Remove the entry. Retain the recording function returning Integer.MAX_VALUE. Compare the complete registered return or exception.

Independent control — S02.3

Independent control — S02.3

- **parent** · finite original JVM · matched. {"return": "-1,[k]"} [Evidence](runs/20261215-095516-pr-commons-collect-7-review-93880be3/observations.json)
- **fix** · finite original JVM · matched. {"return": "2147483647,[k]"} [Evidence](runs/20261215-095516-pr-commons-collect-7-review-93880be3/observations.json)

### Challenge · S02.5

127,[] to 127,[]

Set the stored value equal to the fallback, keeping the key.

Set the stored value equal to the fallback, keeping the key. The expected readback is computed from the card's independent model.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — An eager callback contributes one log entry even for an equal stored value.

Distinguishing public observation — Set the stored value equal to the fallback, keeping the key. Compare the complete registered return or exception.

Independent control — S02.3

Independent control — S02.3

- **parent** · finite original JVM · matched. {"return": "127,[]"} [Evidence](runs/20261215-095516-pr-commons-collect-7-review-93880be3/observations.json)
- **fix** · finite original JVM · matched. {"return": "127,[]"} [Evidence](runs/20261215-095516-pr-commons-collect-7-review-93880be3/observations.json)

## Preservation and coverage

Registered controls include S02.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 260.3 minutes after submission.

[`20261215-095516-pr-commons-collect-7-review-93880be3` job specification](../../../../../../../jobs/2026/12/15/20261215-095516-pr-commons-collect-7-review-93880be3.json)

[Execution record and original classpath](runs/20261215-095516-pr-commons-collect-7-review-93880be3/execution.json)

verification/projects/apache/commons-collections/704/b219ccbe7b95250abd3ba3143edf340b7fad1943-6171ecbb1dc89f3e2d3bae659b6364995fbc6027/review.md supplies the original histories. Only the registered child domain is in scope.

[Job states, qualified conclusions and reproduction details](review.json)
