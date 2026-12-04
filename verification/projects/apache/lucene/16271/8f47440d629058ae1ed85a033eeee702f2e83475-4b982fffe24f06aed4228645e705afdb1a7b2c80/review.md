# Proof Workflow review

Explain filtered and missing-vector documents without changing top-K hits

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent generic reason as before. Landed is predicted to fall back to “Not in top 3 doc(s)” and lose the missing-vector reason that the single-segment case supplies. The parent `8f47440d6290` returned `[false:0:not in top 3 docs]`. The merge `4b982fffe24f` returned `[false:0:Not in top 3 doc(s)]`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/observations.json) · candidate [`RC-1ff39349eb`](../../../../../review-candidates.md#rc-1ff39349eb)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `8f47440d6290`.** The original JVM observation was `{"return": "[false:0:not in top 3 docs, false:0:not in top 3 docs]"}`.

**Landed revision `4b982fffe24f`.** The original JVM observation was `{"return": "[false:0:Not in top 3 doc(s): excluded by filter, false:0:Not in top 3 doc(s): no vector value in field \"f\"]"}`.

[Landed comparison](https://github.com/apache/lucene/compare/8f47440d629058ae1ed85a033eeee702f2e83475...4b982fffe24f06aed4228645e705afdb1a7b2c80) · [Submitted PR](https://github.com/apache/lucene/pull/16271) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both return two nonmatches of score zero. Parent descriptions both read “not in top 3 docs”. Landed reports “Not in top 3 doc(s): excluded by filter”, then “Not in top 3 doc(s): no vector value in field "f"”.

Explain doc 3 then 5. Record each isMatch, value and description

Doc 3 has a vector but fails the filter; doc 5 passes the filter but has no vector.

Falsifier — A generic description on landed, a swapped explanation, or a nonzero value.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/change-plan/receipts/4eddf7d39df0ad071fdf35371ef50e720c7ee1d5ab0bff07b6052bb2176b7c01.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[false:0:not in top 3 docs, false:0:not in top 3 docs]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/observations.json)
- **fix** · finite original JVM · matched. {"return": "[false:0:Not in top 3 doc(s): excluded by filter, false:0:Not in top 3 doc(s): no vector value in field \"f\"]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/observations.json)

### Variation · q2

Parent repeats the generic reason twice. Landed returns the missing-vector reason for doc 5 first, then the filter reason for doc 3. Both scores remain zero.

Reverse only the order of the two explain calls

Explanations belong to document IDs independently of prior lookups.

Falsifier — Reversing the calls changes a reason for the same document.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/change-plan/receipts/4ffa4c0721015057b751aed3291c7f1b988ef7bdd8a8a6d103ff8ae0a6da9917.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[false:0:not in top 3 docs, false:0:not in top 3 docs]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/observations.json)
- **fix** · finite original JVM · matched. {"return": "[false:0:Not in top 3 doc(s): no vector value in field \"f\", false:0:Not in top 3 doc(s): excluded by filter]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/observations.json)

### Control · q3

Both report a match with a positive score. Parent says “within top 3 docs”, landed “Within top 3 doc(s)”.

Explain matching doc 2 on the same query

Its squared distance is 1 and it passes the filter.

Falsifier — Matching status, label or score sign is wrong.

Independent control — Independent expected readback: Its squared distance is 1 and it passes the filter.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/change-plan/receipts/fcb2c9c13d042b8ece80708695c2d58e0df2f644261828557c73d936e6cbf202.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[true:1:within top 3 docs]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/observations.json)
- **fix** · finite original JVM · matched. {"return": "[true:1:Within top 3 doc(s)]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/observations.json)

### Challenge · q4

Both return [2,1,0] with descending scores and matching explanations for those IDs. Docs 3 and 5 remain absent.

Search the same reader, then explain every returned doc from the ordered ScoreDocs

The eligible squared distances in ranked order are 1,5,13. That ranking is independent of explanation formatting.

Falsifier — An explanation improvement changes membership, ordering or the identity of the best match.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/change-plan/receipts/be3773e137086cd1090b03970a70d86121f54478330830113aeef49b728ad994.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[2, 1, 0]|true|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/observations.json)
- **fix** · finite original JVM · matched. {"return": "[2, 1, 0]|true|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/observations.json)

### Remaining defect · q5

Parent generic reason as before. Landed is predicted to fall back to “Not in top 3 doc(s)” and lose the missing-vector reason that the single-segment case supplies.

Put only doc 5 into a second segment with no f field (prevent merging), with other documents, fields, filter and query unchanged. Explain doc 5

explainNotCollected returns null when FieldInfo is absent from this leaf. The global result and the document's missing vector are unchanged.

Falsifier — The explicit no-vector reason survives the segment split.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/change-plan/receipts/89fe2c460c7e0e1b6cf41d00a36405d3528bdc39bae81779582cfa6d33688554.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[false:0:not in top 3 docs]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/observations.json)
- **fix** · finite original JVM · matched. {"return": "[false:0:Not in top 3 doc(s)]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/observations.json)

### Formal obligation · general

Explain filtered and missing-vector documents without changing top-K hits

All supported public inputs, configurations and operation histories at this entry.

BaseKnnVectorQueryTestCase exercises filter, missing-value and tie explanations. The branch that returns null for a leaf without FieldInfo is separate from the per-document missing-value branch. The PR's sample wording differs from the landed strings; the predictions use the pinned implementation.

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
The first useful job result arrived 39.2 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-lucene-16271-79933161](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-lucene-16271-79933161` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-lucene-16271-79933161.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-lucene-16271-79933161/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
