# Proof Workflow review

Resetting a byte-order-mark stream can change which remaining bytes a caller reads. Compare the public stream against an independent byte table on both original versions.

**Primary intent — the bug reproduced on the parent, and the fix holds on the merge.**

**Parent.** The checker found a counterexample at `bytes(code=13)`. The original JVM reproduced it.

**Submitted revision.** The strict native checker established the property for `code >= 0 && code < 36`. 36 registered histories across payload, BOM presence, include policy and reset mode. Selector range 0 through 35. Array and unwind bounds 96.

[Landed comparison](https://github.com/apache/commons-io/compare/16bcc65a493123dfc1eeba7b3943a69acf03e47c...4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce) · [Submitted PR](https://github.com/apache/commons-io/pull/879) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · bytes

The remaining bytes follow the BOM policy and rewind to the selected mark.

36 registered histories across payload, BOM presence, include policy and reset mode. Selector range 0 through 35. Array and unwind bounds 96.

A separate byte table predicts the suffix after each reset. Both public read paths and the checked adapter must agree.

- **parent** · qualified counterexample · refuted. Assumption `code >= 0 && code < 36`, assertion `result == 1`, bounds `{"unwind": 96, "maxArrayLength": 96}`. Original JAR SHA-256 `5f1fad346ceabd2c670e2a40b844ec80b6c63ec8f2ce03ce3b5debb88850506a`. [Evidence](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/receipts/bytes-parent/20261130T002805Z-cddf9034/result.json) [Adapter correspondence](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/receipts/bytes-parent/executions/20261130T002805Z-cddf9034/correspondence.json)
- **fix** · formal proof · established. Assumption `code >= 0 && code < 36`, assertion `result == 1`, bounds `{"unwind": 96, "maxArrayLength": 96}`. Original JAR SHA-256 `a9c4200fce16a66172da44a6e7ae276099647d4d84770e15825eddcb628523a4`. [Evidence](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/receipts/bytes-fix/20261130T002808Z-8f3ce9d4/result.json) [Adapter correspondence](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/receipts/bytes-fix/executions/20261130T002808Z-8f3ce9d4/correspondence.json)

### Control · explicit-mark

An explicit mark/read/reset preserves the full payload under the BOM policy.

36 registered histories across payload, BOM presence, include policy and reset mode. Selector range 0 through 35. Array and unwind bounds 96.

An explicit mark after the initial BOM decision must preserve its selected position on both sides.

- **parent** · formal proof · established. Assumption `code >= 0 && code < 36 && code % 3 == 2`, assertion `result == 1`, bounds `{"unwind": 96, "maxArrayLength": 96}`. Original JAR SHA-256 `5f1fad346ceabd2c670e2a40b844ec80b6c63ec8f2ce03ce3b5debb88850506a`. [Evidence](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/receipts/explicit-mark-parent/20261130T002811Z-21aca6b7/result.json) [Adapter correspondence](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/receipts/explicit-mark-parent/executions/20261130T002811Z-21aca6b7/correspondence.json)
- **fix** · formal proof · established. Assumption `code >= 0 && code < 36 && code % 3 == 2`, assertion `result == 1`, bounds `{"unwind": 96, "maxArrayLength": 96}`. Original JAR SHA-256 `a9c4200fce16a66172da44a6e7ae276099647d4d84770e15825eddcb628523a4`. [Evidence](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/receipts/explicit-mark-fix/20261130T002812Z-f13700b0/result.json) [Adapter correspondence](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/receipts/explicit-mark-fix/executions/20261130T002812Z-f13700b0/correspondence.json)

### Challenge · eof

Reading after the last byte returns EOF.

36 registered histories across payload, BOM presence, include policy and reset mode. Selector range 0 through 35. Array and unwind bounds 96.

The public stream must keep reporting EOF after exhaustion, independently of its BOM inclusion policy.

- **parent** · formal proof · established. Assumption `code >= 0 && code < 36`, assertion `result == 1`, bounds `{"unwind": 96, "maxArrayLength": 96}`. Original JAR SHA-256 `5f1fad346ceabd2c670e2a40b844ec80b6c63ec8f2ce03ce3b5debb88850506a`. [Evidence](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/receipts/eof-parent/20261130T002814Z-a3c651b9/result.json) [Adapter correspondence](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/receipts/eof-parent/executions/20261130T002814Z-a3c651b9/correspondence.json)
- **fix** · formal proof · established. Assumption `code >= 0 && code < 36`, assertion `result == 1`, bounds `{"unwind": 96, "maxArrayLength": 96}`. Original JAR SHA-256 `a9c4200fce16a66172da44a6e7ae276099647d4d84770e15825eddcb628523a4`. [Evidence](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/receipts/eof-fix/20261130T002816Z-12801e44/result.json) [Adapter correspondence](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/receipts/eof-fix/executions/20261130T002816Z-12801e44/correspondence.json)

## Preservation and coverage

Registered controls include explicit-mark.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 14.0 minutes after submission.

[`20261130-001416-pr-commons-io-879-0f-review-d861f463` job specification](../../../../../jobs/2026/11/30/20261130-001416-pr-commons-io-879-0f-review-d861f463.json)

[Execution record and original classpath](runs/20261130-001416-pr-commons-io-879-0f-review-d861f463/execution.json)

Reuses example 338’s typed claims, independently specified 36-row control table, original build records, public driver and checked projection. Historic verifier receipts are comparison oracles only.

[Job states, qualified conclusions and reproduction details](review.json)
