# Proof Workflow review

S10 · Middle abbreviation should avoid splitting UTF-16 surrogate pairs at either retained boundary.

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `S10.5` · Parent produces `ab.` followed by a lone low surrogate. Merge should produce `ab.`, dropping the last character entirely even though `a.😀` fits in four units. The parent `e0394dccff43` returned `[97, 98, 46, 56832]`. The merge `4c83821cf01b` returned `[97, 98, 46]`. [Claim](#remaining-defect--s105) · [Evidence](runs/20261215-095518-pr-commons-lang-1758-review-c1e6faf2/observations.json) · candidate [`RC-3d0ecbe3aa`](../../../../../../../review-candidates.md#rc-3d0ecbe3aa)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `e0394dccff43`.** The original JVM observation was `{"return": "[97, 55357, 46, 99]"}`.

**Landed revision `4c83821cf01b`.** The original JVM observation was `{"return": "[97, 46, 99]"}`.

[Landed comparison](https://github.com/apache/commons-lang/compare/e0394dccff43d878051c7cbcbf3255b47858a439...4c83821cf01bfd13314ffb6a026b9c2e96fd2b63) · [Submitted PR](https://github.com/apache/commons-lang/pull/1758) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · S10.1

Parent: `a`, D83D, `.`, `c`. Merge: `a.c`.

Use `a😀bc`.

A budget of four leaves two prefix units and one suffix unit. The cut after the first surrogate would divide one code point.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Cut the prefix by units even when it ends with a high surrogate.

Distinguishing public observation — Use `a😀bc`. Compare the complete registered return or exception.

Independent control — S10.3

Independent control — S10.3

- **parent** · finite original JVM · matched. {"return": "[97, 55357, 46, 99]"} [Evidence](runs/20261215-095518-pr-commons-lang-1758-review-c1e6faf2/observations.json)
- **fix** · finite original JVM · matched. {"return": "[97, 46, 99]"} [Evidence](runs/20261215-095518-pr-commons-lang-1758-review-c1e6faf2/observations.json)

### Variation · S10.2

Both return `cb.a`.

Reverse only the input’s code-point order to `cb😀a`.

The same cuts now fall after `b` and before `a`, both complete code points.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Cut the prefix by units even when it ends with a high surrogate.

Distinguishing public observation — Reverse only the input’s code-point order to `cb😀a`. Compare the complete registered return or exception.

Independent control — S10.3

Independent control — S10.3

- **parent** · finite original JVM · matched. {"return": "[99, 98, 46, 97]"} [Evidence](runs/20261215-095518-pr-commons-lang-1758-review-c1e6faf2/observations.json)
- **fix** · finite original JVM · matched. {"return": "[99, 98, 46, 97]"} [Evidence](runs/20261215-095518-pr-commons-lang-1758-review-c1e6faf2/observations.json)

### Control · S10.3

Both return `ab.e`.

Pass `abcde` with the same marker and budget.

With only one-unit code points the prefix and suffix each fit exactly.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Cut the prefix by units even when it ends with a high surrogate.

Distinguishing public observation — Pass `abcde` with the same marker and budget. Compare the complete registered return or exception.

Independent control — S10.3

Independent control — S10.3

- **parent** · finite original JVM · matched. {"return": "[97, 98, 46, 101]"} [Evidence](runs/20261215-095518-pr-commons-lang-1758-review-c1e6faf2/observations.json)
- **fix** · finite original JVM · matched. {"return": "[97, 98, 46, 101]"} [Evidence](runs/20261215-095518-pr-commons-lang-1758-review-c1e6faf2/observations.json)

### Challenge · S10.4

Parent emits U+1F600, two dots, then U+DE00. Merge emits U+1F600 followed by two dots.

Keep a whole supplementary prefix but split the suffix: abbreviate `😀abc😀` with marker `..` and length 5. Read the result by `String.codePoints()`.

The three retained units allot two to the head and one to the tail. Dropping the partial tail leaves a four-unit result.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Cut the prefix by units even when it ends with a high surrogate.

Distinguishing public observation — Keep a whole supplementary prefix but split the suffix: abbreviate `😀abc😀` with marker `..` and length 5. Read the result by `String.codePoints()`. Compare the complete registered return or exception.

Independent control — S10.3

Independent control — S10.3

- **parent** · finite original JVM · matched. {"return": "[128512, 46, 46, 56832]"} [Evidence](runs/20261215-095518-pr-commons-lang-1758-review-c1e6faf2/observations.json)
- **fix** · finite original JVM · matched. {"return": "[128512, 46, 46]"} [Evidence](runs/20261215-095518-pr-commons-lang-1758-review-c1e6faf2/observations.json)

### Remaining defect · S10.5

Parent produces `ab.` followed by a lone low surrogate. Merge should produce `ab.`, dropping the last character entirely even though `a.😀` fits in four units.

Abbreviate `abc😀` with marker `.` and length 4. Inspect both endpoint code points.

The method’s Javadoc describes room for the marker and the first and last characters. This fixture has room for both intact endpoints. The merged cut correction never reallocates a prefix unit to the suffix.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Cut the prefix by units even when it ends with a high surrogate.

Distinguishing public observation — Abbreviate `abc😀` with marker `.` and length 4. Inspect both endpoint code points. Compare the complete registered return or exception.

Independent control — S10.3

Independent control — S10.3

- **parent** · finite original JVM · matched. {"return": "[97, 98, 46, 56832]"} [Evidence](runs/20261215-095518-pr-commons-lang-1758-review-c1e6faf2/observations.json)
- **fix** · finite original JVM · matched. {"return": "[97, 98, 46]"} [Evidence](runs/20261215-095518-pr-commons-lang-1758-review-c1e6faf2/observations.json)

## Preservation and coverage

Registered controls include S10.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 285.1 minutes after submission.

[`20261215-095518-pr-commons-lang-1758-review-c1e6faf2` job specification](../../../../../../../jobs/2026/12/15/20261215-095518-pr-commons-lang-1758-review-c1e6faf2.json)

[Execution record and original classpath](runs/20261215-095518-pr-commons-lang-1758-review-c1e6faf2/execution.json)

verification/projects/apache/commons-lang/1758/e0394dccff43d878051c7cbcbf3255b47858a439-4c83821cf01bfd13314ffb6a026b9c2e96fd2b63/review.md supplies the original histories. Only the registered child domain is in scope.

[Job states, qualified conclusions and reproduction details](review.json)
