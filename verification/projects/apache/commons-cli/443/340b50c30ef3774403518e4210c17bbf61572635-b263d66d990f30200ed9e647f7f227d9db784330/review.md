# Proof Workflow review

Printing help for short options should leave a full padding gap after the Options header and align the version beneath Since.

## What this review found

**Not as predicted on either revision — 1.** Neither revision bore out the prediction: the behaviour, the prediction or the fixture is wrong.

- `all-padding` (Formal obligation) · For a single short option, the version starts beneath Since at the seven-character header width plus left padding. The parent `340b50c30ef3` violated the property at `3`, `4`, `6`, `7`, `8`. The submitted revision `b263d66d990f` violated the property at `6`, `7`, `8`. [Claim](#formal-obligation--all-padding) · [Parent evidence](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/native-parent.json) · [Fix-side evidence](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/native-fix.json) · candidate [`RC-36094a5a33`](../../../../../review-candidates.md#rc-36094a5a33)

**Primary intent — the change was observed as predicted, on the parent and on the submitted revision.**

**Parent.** The original JVM returned `{"return": "8,8"}`.

**Submitted revision.** The original JVM returned `{"return": "10,10"}`.

[Proposed comparison](https://github.com/apache/commons-cli/compare/340b50c30ef3774403518e4210c17bbf61572635...b263d66d990f30200ed9e647f7f227d9db784330) · [Submitted PR](https://github.com/apache/commons-cli/pull/443) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · alignment

One short option with a version and left padding 3. Read the zero-based offsets of Since in the header and the version in the row.

One short or long option, width 80, left padding 3 or 4, ASCII headings and version text.

The Options header is seven characters. Three padding spaces put the version field at column 10. The old option prefix is five characters.

- **parent** · finite original JVM · matched. {"return": "8,8"} [Evidence](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/observations.json)
- **fix** · finite original JVM · matched. {"return": "10,10"} [Evidence](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/observations.json)

### Variation · padding

Change only left padding from 3 to 4.

One short or long option, width 80, left padding 3 or 4, ASCII headings and version text.

Four spaces follow the seven-character header. The old prefix grows from five to six characters.

- **parent** · finite original JVM · matched. {"return": "10,10"} [Evidence](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/observations.json)
- **fix** · finite original JVM · matched. {"return": "11,11"} [Evidence](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/observations.json)

### Control · wide

Use the option -n,--number and left padding 3.

One short or long option, width 80, left padding 3 or 4, ASCII headings and version text.

The prefix occupies 14 characters including leading padding. It is already wider than the header.

- **parent** · finite original JVM · matched. {"return": "17,17"} [Evidence](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/observations.json)
- **fix** · finite original JVM · matched. {"return": "17,17"} [Evidence](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/observations.json)

### Challenge · version

Replace the short version with a longer one, holding the short option and left padding 3 fixed.

One short or long option, width 80, left padding 3 or 4, ASCII headings and version text.

Version width may move Description, but it cancels from the horizontal position of Since.

- **parent** · finite original JVM · matched. {"return": "8,8"} [Evidence](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/observations.json)
- **fix** · finite original JVM · matched. {"return": "10,10"} [Evidence](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/observations.json)

### Formal obligation · all-padding

For a single short option, the version starts beneath Since at the seven-character header width plus left padding.

One ASCII option and version, width 80, padding 3 through 8. The checker uses strict gaps, unwind 32 and maximum array length 96.

The public header has seven characters and the header and row reserve the same version column.

- **parent** · finite original JVM · refuted by original JVM. 6 direct predicate readbacks. Violating input(s) 3, 4, 6, 7, 8. The strict checker remains open at `outside the fragment: reads static field java.lang.System.out`. [Evidence](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/native-parent.json)
- **fix** · finite original JVM · refuted by original JVM. 6 direct predicate readbacks. Violating input(s) 6, 7, 8. The strict checker remains open at `outside the fragment: reads static field java.lang.System.out`. [Evidence](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/native-fix.json)

## Preservation and coverage

Registered controls include wide.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property all-padding.

The changed-method denominator is unknown.

The inventory lists 1 changed method(s) without a method-level observation. [Bytecode coverage](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/inventory.json)

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 29.0 minutes after submission.

[`20261130-001320-pr-commons-cli-443-4-review-da6f2e38` job specification](../../../../../jobs/2026/11/30/20261130-001320-pr-commons-cli-443-4-review-da6f2e38.json)

[`20261130-001320-pr-commons-cli-443-4-review-fa3238f9` job specification](../../../../../jobs/2026/11/30/20261130-001320-pr-commons-cli-443-4-review-fa3238f9.json)

[Execution record and original classpath](runs/20261130-001320-pr-commons-cli-443-4-review-fa3238f9/execution.json)

No profile, previous case or harness for Commons CLI #443 was found in this checkout.

[Job states, qualified conclusions and reproduction details](review.json)
