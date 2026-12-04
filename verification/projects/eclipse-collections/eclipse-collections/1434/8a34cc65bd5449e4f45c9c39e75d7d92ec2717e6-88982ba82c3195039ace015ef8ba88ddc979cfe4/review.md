# Proof Workflow review

Fixed a bug in addAllAtIndex method. Closes #1433.

**Primary intent — the bug reproduced on the parent, and the fix holds on the merge.**

**Parent.** The checker found a counterexample at `returns(code=2782)`. The original JVM reproduced it.

**Submitted revision.** The strict native checker established the property for `code >= 0 && code < 2865`. code >= 0 && code < 2865

[Landed comparison](https://github.com/eclipse-collections/eclipse-collections/compare/8a34cc65bd5449e4f45c9c39e75d7d92ec2717e6...88982ba82c3195039ace015ef8ba88ddc979cfe4) · [Submitted PR](https://github.com/eclipse-collections/eclipse-collections/pull/1434) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### intent · returns

Every valid insertion reports its change and every invalid index is rejected.

code >= 0 && code < 2865

Previously registered independent caller and controls of example 359, claims/returns.json.

- **parent** · qualified counterexample · refuted. Assumption `code >= 0 && code < 2865`, assertion `result == 1`, bounds `{"unwind": 96, "maxArrayLength": 64}`. Original JAR SHA-256 `c628b4efe382d596b0fd41960019640d2b2be6c63690e5ee7cd82de580b88a8b`. [Evidence](runs/20261201-015531-pr-eclipse-collect-1-review-78c8f944/receipts/returns-parent/20261201T024939Z-26a4b717/result.json) [Adapter correspondence](runs/20261201-015531-pr-eclipse-collect-1-review-78c8f944/receipts/returns-parent/executions/20261201T024939Z-26a4b717/correspondence.json)
- **fix** · formal proof · established. Assumption `code >= 0 && code < 2865`, assertion `result == 1`, bounds `{"unwind": 96, "maxArrayLength": 64}`. Original JAR SHA-256 `10cf64ee6b1c58769a160f870b019fb819b89cba1fa3db01e20f001331b30f75`. [Evidence](runs/20261201-015531-pr-eclipse-collect-1-review-78c8f944/receipts/returns-fix/20261201T024944Z-d8ee26b1/result.json) [Adapter correspondence](runs/20261201-015531-pr-eclipse-collect-1-review-78c8f944/receipts/returns-fix/executions/20261201T024944Z-d8ee26b1/correspondence.json)

### control · ordinary-contents

The three companion indices preserve their expected exact receiver state.

code >= 942 && code < 945

Previously registered independent caller and controls of example 359, claims/ordinary-contents.json.

- **parent** · formal proof · established. Assumption `code >= 942 && code < 945`, assertion `result == 1`, bounds `{"unwind": 96, "maxArrayLength": 64}`. Original JAR SHA-256 `c628b4efe382d596b0fd41960019640d2b2be6c63690e5ee7cd82de580b88a8b`. [Evidence](runs/20261201-015531-pr-eclipse-collect-1-review-78c8f944/receipts/ordinary-contents-parent/20261201T025005Z-505fd983/result.json) [Adapter correspondence](runs/20261201-015531-pr-eclipse-collect-1-review-78c8f944/receipts/ordinary-contents-parent/executions/20261201T025005Z-505fd983/correspondence.json)
- **fix** · formal proof · established. Assumption `code >= 942 && code < 945`, assertion `result == 1`, bounds `{"unwind": 96, "maxArrayLength": 64}`. Original JAR SHA-256 `10cf64ee6b1c58769a160f870b019fb819b89cba1fa3db01e20f001331b30f75`. [Evidence](runs/20261201-015531-pr-eclipse-collect-1-review-78c8f944/receipts/ordinary-contents-fix/20261201T025006Z-3b816712/result.json) [Adapter correspondence](runs/20261201-015531-pr-eclipse-collect-1-review-78c8f944/receipts/ordinary-contents-fix/executions/20261201T025006Z-3b816712/correspondence.json)

## Preservation and coverage

Registered controls include ordinary-contents.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 54.6 minutes after submission.

[`20261201-015531-pr-eclipse-collect-1-review-7d51e2e5` job specification](../../../../../jobs/2026/12/01/20261201-015531-pr-eclipse-collect-1-review-7d51e2e5.json)

[`20261201-015531-pr-eclipse-collect-1-review-78c8f944` job specification](../../../../../jobs/2026/12/01/20261201-015531-pr-eclipse-collect-1-review-78c8f944.json)

[Execution record and original classpath](runs/20261201-015531-pr-eclipse-collect-1-review-78c8f944/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
