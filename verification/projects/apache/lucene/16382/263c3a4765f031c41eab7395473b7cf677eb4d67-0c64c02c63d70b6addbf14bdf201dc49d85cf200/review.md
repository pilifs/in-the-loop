# Proof Workflow review

Keep escaped stars literal when consecutive wildcards collapse

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `263c3a4765f0`.** The original JVM observation was `{"return": "[false, true, true, false, false]|[false, true, true, false, false]|4,6|3,3"}`.

**Landed revision `0c64c02c63d7`.** The original JVM observation was `{"return": "[false, true, true, false, false]|[false, true, true, false, false]|3,3|3,3"}`.

[Landed comparison](https://github.com/apache/lucene/compare/263c3a4765f031c41eab7395473b7cf677eb4d67...0c64c02c63d70b6addbf14bdf201dc49d85cf200) · [Submitted PR](https://github.com/apache/lucene/pull/16382) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both return acceptance vector [false,true,true,false,false]. On the landed revision the two raw automata also have equal state and transition counts. For these tiny raw automata the construction predicts (states,transitions)=(4,6) on the parent and (3,3) on landed for a**.

Pattern `a**`, then reference `a*`

Concatenating two arbitrary suffixes allows exactly the same suffixes as one.

Falsifier — Different acceptance for either spelling, or different raw counts after landing.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/change-plan/receipts/be3eda742817bc628bbf6602ae90472c0f2145daa52983ac0f311e84dab1601f.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[false, true, true, false, false]|[false, true, true, false, false]|4,6|3,3"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/observations.json)
- **fix** · finite original JVM · matched. {"return": "[false, true, true, false, false]|[false, true, true, false, false]|3,3|3,3"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/observations.json)

### Variation · q2

Both give [false,true,false,true,false]. For **a the predicted raw counts are (3,5) on the parent and (2,2) on landed, where they match the one-star reference.

Reverse the pattern's token order to `**a` only. The one-star reference is its mechanical collapse `*a`. Keep every candidate and its position fixed.

Reversing the tokens moves the required literal from the start to the end.

Falsifier — A revision accepts ab, rejects ba, or the landed graph differs in size from its reference.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/change-plan/receipts/e4820d586911d9c0a49aa74f39de011185ed350107d0aa46a859bb936ff77138.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[false, true, false, true, false]|[false, true, false, true, false]|3,5|2,2"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/observations.json)
- **fix** · finite original JVM · matched. {"return": "[false, true, false, true, false]|[false, true, false, true, false]|2,2|2,2"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/observations.json)

### Control · q3

Both accept only the literal three-character word among these inputs.

Quote both stars in `a\*\*` (pattern text) and also probe the word `a**`.

Backslash quotes the next wildcard.

Falsifier — Either revision accepts plain a or rejects literal a**.

Independent control — Independent expected readback: Backslash quotes the next wildcard.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/change-plan/receipts/62a291206b8d31fdaeffbe98cde59f91375414e179a1058fa7b1a1a579b444a6.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[false, false, false, false, false, true]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/observations.json)
- **fix** · finite original JVM · matched. {"return": "[false, false, false, false, false, true]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/observations.json)

### Challenge · q4

Both agree with the runner at every position.

For the original pattern use the independent public `Operations.run` on the determinized automaton for each candidate.

The same language has two public membership observers.

Falsifier — A disagreement for any candidate.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/change-plan/receipts/8807809951dc7b1df41f6a7abd82b9400ee3eaf8e26187bc40e85536e5692d44.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[false, true, true, false, false]|[false, true, true, false, false]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/observations.json)
- **fix** · finite original JVM · matched. {"return": "[false, true, true, false, false]|[false, true, true, false, false]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/observations.json)

### Formal obligation · general

Keep escaped stars literal when consecutive wildcards collapse

All supported public inputs, configurations and operation histories at this entry.

The PR's TestWildcardQuery compares languages and graph sizes and checks escaped stars separately. These bounded observations predict the public language and shape at both pins. Checking graph size alone misses a change to escaping.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 43.0 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-lucene-16382-73b87443](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-lucene-16382-73b87443` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-lucene-16382-73b87443.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-lucene-16382-73b87443/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
