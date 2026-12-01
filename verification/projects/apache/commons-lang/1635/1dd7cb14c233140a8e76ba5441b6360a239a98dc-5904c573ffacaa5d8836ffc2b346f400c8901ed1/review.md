# Proof Workflow review

NumberUtils.createNumber(String): Float shortcut can bypass exact decimal parsing

**Parent.** Open. unsupported: prepare (example-targets-runtime): revision parent is failed, not artifacts-ready

**Submitted revision.** Open. unsupported: prepare (example-targets-runtime): revision landed is failed, not artifacts-ready

[Landed comparison](https://github.com/apache/commons-lang/compare/1dd7cb14c233140a8e76ba5441b6360a239a98dc...5904c573ffacaa5d8836ffc2b346f400c8901ed1) · [Submitted PR](https://github.com/apache/commons-lang/pull/1635) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### intent · precise

The runtime class is BigDecimal, with the signed lexical coefficient and scale 18.

code >= 0 && code < 3

Previously registered independent caller and controls of example 375, claims/precise.json.

- **parent** · open · open. unsupported: prepare (example-targets-runtime): revision parent is failed, not artifacts-ready
- **fix** · open · open. unsupported: prepare (example-targets-runtime): revision landed is failed, not artifacts-ready

### control · preserved

The short decimals return the expected Float bits, 17 returns Integer, and 1eE throws NumberFormatException.

code >= 0 && code < 3

Previously registered independent caller and controls of example 375, claims/preserved.json.

- **parent** · open · open. unsupported: prepare (example-targets-runtime): revision parent is failed, not artifacts-ready
- **fix** · open · open. unsupported: prepare (example-targets-runtime): revision landed is failed, not artifacts-ready

## Preservation and coverage

Registered controls include preserved.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)

[`20261201-015531-pr-commons-lang-1635-review-77ccc2e3` job specification](../../../../../jobs/2026/12/01/20261201-015531-pr-commons-lang-1635-review-77ccc2e3.json)

[Execution record and original classpath](runs/20261201-015531-pr-commons-lang-1635-review-77ccc2e3/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
