# Proof Workflow review

Punctuation in literal filename components should match itself in the regular expression that recognizes an archive and extracts its index.

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · The generic regex is predicted to miss the real name on both pins. The fixed-date regex should miss it on the parent but match and capture `7` on the merge. The parent `c74b5f592959` returned `r-2003+05-7|false|miss`. The merge `a82d3fa6e3a9` returned `r-2003+05-7|false|1,7`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/observations.json) · candidate [`RC-7c2907a2fd`](../../../../../review-candidates.md#rc-7c2907a2fd)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `c74b5f592959`.** The original JVM returned `{"return": "miss"}`.

**Landed revision `a82d3fa6e3a9`.** The original JVM returned `{"return": "1,7"}`.

[Landed comparison](https://github.com/qos-ch/logback/compare/c74b5f592959c2df6740b3a3cf1c951f561d02b3...a82d3fa6e3a928a81bf01e0639c45feb362a203a) · [Submitted PR](https://github.com/qos-ch/logback/pull/1077) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, no match. After, a match with exactly one capture whose value is `7`.

Match `app.(7).log`.

The two parentheses are literal filename characters. Only `%i` contributes a numeric capture.

Falsifier — The parent matches it or the merge rejects it, changes the capture number, or returns punctuation in the captured index.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/change-plan/receipts/db6d82b71999ac0c89ad4a7d97b1012ce640491fe1c18451dbe9c47edfd86896.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "miss"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,7"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/observations.json)

### Variation · q2

Before, a match with group 1 equal to `7`. After, no match.

Change only the candidate basename to `app.7.log`.

Unescaped parentheses become regex grouping, consuming no characters in the old pattern. Literal parentheses must consume both.

Falsifier — The merged regex accepts the filename missing both parentheses.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/change-plan/receipts/dc5e92b4995a4fb5619bb5e52413be914ad292e107cbc95c33847e1830734d06.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2,7"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/observations.json)
- **fix** · finite original JVM · matched. {"return": "miss"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/observations.json)

### Control · q3

Both match with one capture containing `7`.

Use `app-%i-log` and candidate `app-7-log`.

The literal hyphens have no regex meaning outside a character class.

Falsifier — Either rejects the filename or shifts the numeric capture.

Independent control — Independent expected readback: The literal hyphens have no regex meaning outside a character class.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/change-plan/receipts/3c14032421fde18e824f3a5fd1c54b2c5d7285a9adb9355e6f1e5c7921c8f646.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1,7"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,7"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/observations.json)

### Challenge · q4

Before, compiling the unbalanced directory parenthesis fails with `PatternSyntaxException`. After, both full patterns match `dir(x/foo+[2003.05.20].(7).txt`, and the fixed-date capture is `7`.

Use `dir(x/foo+[%d{yyyy.MM.dd,UTC}].(%i).txt` and instant `2003-05-20T12:00:00Z`. Render index 7 with `convertMultipleArguments(instant,7)`, then compile both `toRegex()` and the fixed-date regex and match the rendered filename.

The renderer supplies a real producible path. Matching it tests the separate generic, fixed-date and formatting APIs together.

Falsifier — A merged regex cannot compile, fails to match that rendering, or gives a wrong fixed-date counter.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/change-plan/receipts/d57c288071c8304b8eb2ca142d326c658f35d70f34bc775e254c1991042ff4b6.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "PatternSyntaxException"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/observations.json)
- **fix** · finite original JVM · matched. {"return": "dir(x/foo+[2003.05.20].(7).txt|true|1,7"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/observations.json)

### Remaining defect · q5

The generic regex is predicted to miss the real name on both pins. The fixed-date regex should miss it on the parent but match and capture `7` on the merge.

Put the plus inside the date format instead: pattern `r-%d{yyyy+MM,UTC}-%i`, same instant and index 7. Compare generic and fixed-date regexes against the rendered `r-2003+05-7`.

Generic `toRegex()` delegates the whole date to its own formatter. The new fixed-date branch escapes the already formatted string. A plus used as a date separator must survive literally.

Falsifier — The generic merged regex also matches the rendered plus-separated name, or the fixed-date readback differs.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/change-plan/receipts/cc75a1c7344dcc3431aafe0184a75ffe8357241ddc8ba4fd5a9bb08636dde63f.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "r-2003+05-7|false|miss"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/observations.json)
- **fix** · finite original JVM · matched. {"return": "r-2003+05-7|false|1,7"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/observations.json)

### Formal obligation · general

Punctuation in literal filename components should match itself in the regular expression that recognizes an archive and extracts its index.

All supported inputs and caller histories at this public entry on the two pinned revisions.

`FileNamePatternTest` checks metacharacters and the capture. The linked issues report failures during appender startup, archive cleanup and restart. The public regex and formatter reveal the naming error without rolling or overwriting files. The date-format-plus case extends beyond the merged regression.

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
The first useful job result arrived 31.4 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-logback-1077-474b7dd7/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
