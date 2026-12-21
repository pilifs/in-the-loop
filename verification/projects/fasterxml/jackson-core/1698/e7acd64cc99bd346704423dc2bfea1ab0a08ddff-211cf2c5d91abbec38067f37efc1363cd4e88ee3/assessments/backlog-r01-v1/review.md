# Proof Workflow review

R01 original public JVM controls for the unchanged strict experiment

[Previous assessment](../first-evidence-v1/review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The paired checks cover the registered caller histories. The strict spelling question ranges over three distinct lowercase ASCII letters. The configured-prefix regression covers its five blocking modes at limit 256. Other limits, token alphabets and feed schedules remain open.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 51eb4657b141 (2.18.11-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 6fed3c72d9e3 (receipt 6092cf345d1c). [Setup receipt](../../../../../../../readiness/receipts/dfb77acf7b3f5e153039eee99d5e4171e2b9e294e6a14c9a6e94a1c3ba2cd328.json)

**Parent `e7acd64cc99b`.** The original JVM observation was `{"return": "START_ARRAY,JsonParseException(ooak)"}`.

**Landed revision `211cf2c5d91a`.** The original JVM observation was `{"return": "START_ARRAY,JsonParseException(oak)"}`.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/e7acd64cc99bd346704423dc2bfea1ab0a08ddff...211cf2c5d91abbec38067f37efc1363cd4e88ee3) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1698) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both return START_ARRAY, then throw JsonParseException. The quoted token changes from ooak to oak.

Read [oak] via DataInput as above.

The input spells three distinct letters in that order. The landed short-token regression asks for the original spelling.

Falsifier — Either pin returns a value, throws at another call, or quotes a different token.

Alternative implementation — Repeat the first character of the malformed token.

Distinguishing public observation — Read [oak] via DataInput as above.

Independent control — q3

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "START_ARRAY,JsonParseException(ooak)"} [Evidence](runs/20261215-093131-pr-jackson-core-1698-review-616cf059/observations.json)
- **fix** · finite original JVM · matched. {"return": "START_ARRAY,JsonParseException(oak)"} [Evidence](runs/20261215-093131-pr-jackson-core-1698-review-616cf059/observations.json)

### Variation · q2

Same token and exception in order. Quoted text changes from kkao to kao.

Reverse only the token spelling to [kao]. Keep its length, brackets, limit, overload and calls fixed.

Reversing the same three source letters changes which one comes first.

Falsifier — Either result still refers to oak, loses a letter, or differs from the specified trace.

Alternative implementation — Repeat the first character of the malformed token.

Distinguishing public observation — Reverse only the token spelling to [kao]. Keep its length, brackets, limit, overload and calls fixed.

Independent control — q3

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "START_ARRAY,JsonParseException(kkao)"} [Evidence](runs/20261215-093131-pr-jackson-core-1698-review-616cf059/observations.json)
- **fix** · finite original JVM · matched. {"return": "START_ARRAY,JsonParseException(kao)"} [Evidence](runs/20261215-093131-pr-jackson-core-1698-review-616cf059/observations.json)

### Control · q3

Both pins, DataInput: START_ARRAY, VALUE_TRUE, END_ARRAY, null. Async: START_ARRAY, NOT_AVAILABLE, VALUE_TRUE, END_ARRAY, null.

Read [true] through DataInput, then read it afresh using the two feeds in EW-1 below.

The array contains one JSON literal. The first async feed ends partway through that literal.

Falsifier — Wrong token order, a premature value or EOF, or an extra event.

Alternative implementation — Repeat the first character of the malformed token.

Distinguishing public observation — Read [true] through DataInput, then read it afresh using the two feeds in EW-1 below.

Independent control — q3

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "DataInput=START_ARRAY,VALUE_TRUE,END_ARRAY,null / async=START_ARRAY,NOT_AVAILABLE,VALUE_TRUE,END_ARRAY,null"} [Evidence](runs/20261215-093131-pr-jackson-core-1698-review-616cf059/observations.json)
- **fix** · finite original JVM · matched. {"return": "DataInput=START_ARRAY,VALUE_TRUE,END_ARRAY,null / async=START_ARRAY,NOT_AVAILABLE,VALUE_TRUE,END_ARRAY,null"} [Evidence](runs/20261215-093131-pr-jackson-core-1698-review-616cf059/observations.json)

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 20.9 minutes after submission.

[`20261215-093131-pr-jackson-core-1698-review-616cf059` job specification](../../../../../../../jobs/2026/12/15/20261215-093131-pr-jackson-core-1698-review-616cf059.json)

[Execution record and original classpath](runs/20261215-093131-pr-jackson-core-1698-review-616cf059/execution.json)

verification/projects/fasterxml/jackson-core/1698/e7acd64cc99bd346704423dc2bfea1ab0a08ddff-211cf2c5d91abbec38067f37efc1363cd4e88ee3/review.md is the replay registration. Strict measurements live in the campaign to avoid a second proof.

[Job states, qualified conclusions and reproduction details](review.json)
