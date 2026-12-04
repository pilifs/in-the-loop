# Proof Workflow review

NumberUtils.createNumber(String): Float shortcut can bypass exact decimal parsing

**Primary intent — the bug reproduced on the parent, and the fix holds on the merge.**

**Parent.** The checker found a counterexample at `precise(code=0)`. The original JVM reproduced it.

**Submitted revision.** The strict native checker established the property for `code >= 0 && code < 3`. code >= 0 && code < 3

[Landed comparison](https://github.com/apache/commons-lang/compare/1dd7cb14c233140a8e76ba5441b6360a239a98dc...5904c573ffacaa5d8836ffc2b346f400c8901ed1) · [Submitted PR](https://github.com/apache/commons-lang/pull/1635) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### intent · precise

The runtime class is BigDecimal, with the signed lexical coefficient and scale 18.

code >= 0 && code < 3

Previously registered independent caller and controls of example 375, claims/precise.json.

- **parent** · qualified counterexample · refuted. Assumption `code >= 0 && code < 3`, assertion `result == 1`, bounds `{"unwind": 256, "maxArrayLength": 16384}`. Original JAR SHA-256 `e83aa9d86adf5d0c613f107c54faedd5f9e57f12cdb4ec308f554537c35e2f38`. [Evidence](runs/20261201-015531-pr-commons-lang-1635-review-ed72bfcb/receipts/precise-parent/20261201T024939Z-272b8a42/result.json) [Adapter correspondence](runs/20261201-015531-pr-commons-lang-1635-review-ed72bfcb/receipts/precise-parent/executions/20261201T024939Z-272b8a42/correspondence.json)
- **fix** · formal proof · established. Assumption `code >= 0 && code < 3`, assertion `result == 1`, bounds `{"unwind": 256, "maxArrayLength": 16384}`. Original JAR SHA-256 `4f6b509b49e10b69de68d29cd4c7c0f378a6ee5f9e97f22778e24290de675d1c`. [Evidence](runs/20261201-015531-pr-commons-lang-1635-review-ed72bfcb/receipts/precise-landed/20261201T024941Z-0c271836/result.json) [Adapter correspondence](runs/20261201-015531-pr-commons-lang-1635-review-ed72bfcb/receipts/precise-landed/executions/20261201T024941Z-0c271836/correspondence.json)

### control · preserved

The short decimals return the expected Float bits, 17 returns Integer, and 1eE throws NumberFormatException.

code >= 0 && code < 3

Previously registered independent caller and controls of example 375, claims/preserved.json.

- **parent** · formal proof · established. Assumption `code >= 0 && code < 3`, assertion `result == 1`, bounds `{"unwind": 256, "maxArrayLength": 16384}`. Original JAR SHA-256 `e83aa9d86adf5d0c613f107c54faedd5f9e57f12cdb4ec308f554537c35e2f38`. [Evidence](runs/20261201-015531-pr-commons-lang-1635-review-ed72bfcb/receipts/preserved-parent/20261201T024942Z-70ab1d94/result.json) [Adapter correspondence](runs/20261201-015531-pr-commons-lang-1635-review-ed72bfcb/receipts/preserved-parent/executions/20261201T024942Z-70ab1d94/correspondence.json)
- **fix** · formal proof · established. Assumption `code >= 0 && code < 3`, assertion `result == 1`, bounds `{"unwind": 256, "maxArrayLength": 16384}`. Original JAR SHA-256 `4f6b509b49e10b69de68d29cd4c7c0f378a6ee5f9e97f22778e24290de675d1c`. [Evidence](runs/20261201-015531-pr-commons-lang-1635-review-ed72bfcb/receipts/preserved-landed/20261201T024942Z-b9391126/result.json) [Adapter correspondence](runs/20261201-015531-pr-commons-lang-1635-review-ed72bfcb/receipts/preserved-landed/executions/20261201T024942Z-b9391126/correspondence.json)

## Preservation and coverage

Registered controls include preserved.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 54.2 minutes after submission.

[`20261201-015531-pr-commons-lang-1635-review-77ccc2e3` job specification](../../../../../jobs/2026/12/01/20261201-015531-pr-commons-lang-1635-review-77ccc2e3.json)

[`20261201-015531-pr-commons-lang-1635-review-ed72bfcb` job specification](../../../../../jobs/2026/12/01/20261201-015531-pr-commons-lang-1635-review-ed72bfcb.json)

[Execution record and original classpath](runs/20261201-015531-pr-commons-lang-1635-review-ed72bfcb/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
