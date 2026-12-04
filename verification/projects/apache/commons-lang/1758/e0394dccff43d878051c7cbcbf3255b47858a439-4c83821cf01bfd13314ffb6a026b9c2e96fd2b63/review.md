# Proof Workflow review

Middle abbreviation should avoid splitting UTF-16 surrogate pairs at either retained boundary.

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent produces `ab.` followed by a lone low surrogate. Merge should produce `ab.`, dropping the last character entirely even though `a.😀` fits in four units. The parent `e0394dccff43` returned `[97, 98, 46, 56832]`. The merge `4c83821cf01b` returned `[97, 98, 46]`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/observations.json) · candidate [`RC-2d1cca9756`](../../../../../review-candidates.md#rc-2d1cca9756)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `e0394dccff43`.** The original JVM returned `{"return": "[97, 55357, 46, 99]"}`.

**Landed revision `4c83821cf01b`.** The original JVM returned `{"return": "[97, 46, 99]"}`.

[Landed comparison](https://github.com/apache/commons-lang/compare/e0394dccff43d878051c7cbcbf3255b47858a439...4c83821cf01bfd13314ffb6a026b9c2e96fd2b63) · [Submitted PR](https://github.com/apache/commons-lang/pull/1758) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent: `a`, D83D, `.`, `c`. Merge: `a.c`.

Use `a😀bc`.

A budget of four leaves two prefix units and one suffix unit. The cut after the first surrogate would divide one code point.

Falsifier — A retained half-pair on the merge, or different surviving characters.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/change-plan/receipts/5be1f775e23a4632155b04ff1a8c8b6bf13c76acc2673f288f4aeeaed52aef0d.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[97, 55357, 46, 99]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/observations.json)
- **fix** · finite original JVM · matched. {"return": "[97, 46, 99]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/observations.json)

### Variation · q2

Both return `cb.a`.

Reverse only the input’s code-point order to `cb😀a`.

The same cuts now fall after `b` and before `a`, both complete code points.

Falsifier — Either revision loses or rearranges a visible character.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/change-plan/receipts/d6cf927d214deb590fba48f4e3bbeaa100fd8a0624a075973d13c74998572b8f.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[99, 98, 46, 97]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/observations.json)
- **fix** · finite original JVM · matched. {"return": "[99, 98, 46, 97]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/observations.json)

### Control · q3

Both return `ab.e`.

Pass `abcde` with the same marker and budget.

With only one-unit code points the prefix and suffix each fit exactly.

Falsifier — Either result differs.

Independent control — Independent expected readback: With only one-unit code points the prefix and suffix each fit exactly.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/change-plan/receipts/963a08ab4ee28a29d0ac659c2b9acc9b72c9ce9ea2ab77dd45c930bb0a1385c0.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[97, 98, 46, 101]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/observations.json)
- **fix** · finite original JVM · matched. {"return": "[97, 98, 46, 101]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/observations.json)

### Challenge · q4

Parent emits U+1F600, two dots, then U+DE00. Merge emits U+1F600 followed by two dots.

Keep a whole supplementary prefix but split the suffix: abbreviate `😀abc😀` with marker `..` and length 5. Read the result by `String.codePoints()`.

The three retained units allot two to the head and one to the tail. Dropping the partial tail leaves a four-unit result.

Falsifier — The merged tail contains a surrogate code point, the retained face is lost, or its length exceeds five.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/change-plan/receipts/6d1ed3baf05beadc0626623fea3fc81ae371bf171573f47c02f3e3c090b7e194.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[128512, 46, 46, 56832]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/observations.json)
- **fix** · finite original JVM · matched. {"return": "[128512, 46, 46]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/observations.json)

### Remaining defect · q5

Parent produces `ab.` followed by a lone low surrogate. Merge should produce `ab.`, dropping the last character entirely even though `a.😀` fits in four units.

Abbreviate `abc😀` with marker `.` and length 4. Inspect both endpoint code points.

The method’s Javadoc describes room for the marker and the first and last characters. This fixture has room for both intact endpoints. The merged cut correction never reallocates a prefix unit to the suffix.

Falsifier — The merge retains a, the dot and the full final face within four units.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/change-plan/receipts/f6b7fbbdcd35f70d3c2d43acb01aa9a092e0ee152f265ba5152f32cd3017cc15.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[97, 98, 46, 56832]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/observations.json)
- **fix** · finite original JVM · matched. {"return": "[97, 98, 46]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/observations.json)

### Formal obligation · general

Middle abbreviation should avoid splitting UTF-16 surrogate pairs at either retained boundary.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR reports cuts at both ends. The exact smaller fixtures above follow from the head and tail budgets. A maximum-length assertion alone accepts malformed text.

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
The first useful job result arrived 21.3 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-lang-1758-5e7aa9ec/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
