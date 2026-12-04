# Proof Workflow review

Collapse equivalent index and doc-values alternatives while preserving matches

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `bc9adc96cc58`.** The original JVM observation was `{"return": "wrapper|true"}`.

**Landed revision `a4d32c044e06`.** The original JVM observation was `{"return": "A|true"}`.

[Landed comparison](https://github.com/apache/lucene/compare/bc9adc96cc58d1e20761d961a2ab865eaede3962...a4d32c044e06430dd9ad452cc41ff4f6550073ef) · [Submitted PR](https://github.com/apache/lucene/pull/16582) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent returns its wrapper. Landed returns A by identity.

Supply equivalent alternatives A then B.

Either leaf matches precisely f:x. Once the rewrites compare equal the first alternative suffices.

Falsifier — The landed result remains wrapped or chooses a different object.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/change-plan/receipts/516c0dce6f43fceb2e8b104903c109c2127aeb49243a04cbf3db8e7b7afc18d7.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "wrapper|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/observations.json)
- **fix** · finite original JVM · matched. {"return": "A|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/observations.json)

### Variation · q2

Parent returns the reversed wrapper. Landed returns B by identity.

Reverse only the ordered alternatives to B then A.

The implementation picks the first of the equal alternatives.

Falsifier — The second leaf is returned, or either pin changes the represented term.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/change-plan/receipts/8d80498d00b0005908eb445821f2da66a92d48df82109bd1900464a645b944be.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "wrapper|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/observations.json)
- **fix** · finite original JVM · matched. {"return": "B|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/observations.json)

### Control · q3

Both return a MatchAllDocsQuery.

Use the same match-all leaf on both sides.

Match-all simplification predates this PR.

Falsifier — A wrapper remains on either pin.

Independent control — Independent expected readback: Match-all simplification predates this PR.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/change-plan/receipts/89dd1f5a4daf4f8371842992cc2dec0e1a393893d68c26c605151beac617266f.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "MatchAllDocsQuery"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/observations.json)
- **fix** · finite original JVM · matched. {"return": "MatchAllDocsQuery"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/observations.json)

### Challenge · q4

Parent preserves its range query. Landed rewrites to FieldExistsQuery("f"). Both give ordered document IDs [0,2].

On a single in-memory segment index three documents in order with indexed sorted numeric field f=[100, absent, 102]. Rewrite SortedNumericDocValuesField.newSlowRangeQuery("f",0,250) and search in Sort.INDEXORDER.

All stored values fit the range, but doc 1 lacks the field.

Falsifier — Match-all leaks the absent document, another hit order appears, or the landed range stays wrapped.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/change-plan/receipts/2e806fa7ec6e229146dfcbfd044845250be4fe17ce9f01760bad8816ae10904a.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "SortedNumericDocValuesRangeQuery|[0, 2]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/observations.json)
- **fix** · finite original JVM · matched. {"return": "exists:f|[0, 2]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/observations.json)

### Formal obligation · general

Collapse equivalent index and doc-values alternatives while preserving matches

All supported public inputs, configurations and operation histories at this entry.

TestIndexOrDocValuesQuery and TestDocValuesQueries assert the sparse-field rewrite. The two distinct equal term objects isolate the public selection rule on a simpler receiver. A rewrite class alone cannot establish hit preservation.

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
The first useful job result arrived 44.2 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-lucene-16582-cb69b04f/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
