# Proof Workflow review

Align 1.0 under Since and check the submitted option-width formula

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the submitted revision.** Submitted head only. The strict standard-output model remains with VF-092.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `340b50c30ef3`.** The original JVM observation was `{"return": "8,8 10,10 12,12 14,14 16,16 18,18 true"}`.

**Submitted revision `b263d66d990f`.** The original JVM observation was `{"return": "10,10 11,11 12,12 14,14 16,16 18,18 true"}`.

[Proposed comparison](https://github.com/apache/commons-cli/compare/340b50c30ef3774403518e4210c17bbf61572635...b263d66d990f30200ed9e647f7f227d9db784330) · [Submitted PR](https://github.com/apache/commons-cli/pull/443) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · aligned

Both revisions align the version and header for all six paddings.

Width 80, one -n with version 1.0, left padding 3 through 8 inclusive. Report zero-based header and version offsets in order.

Compare positions within each rendering.

Falsifier — The row moves independently of the header or either label is missing.

Alternative implementation — The row moves independently of the header or either label is missing.

Distinguishing public observation — Width 80, one -n with version 1.0, left padding 3 through 8 inclusive. Report zero-based header and version offsets in order.

Independent control — Both wide renderings put both labels at offset 17.

Independent control — wide

- **parent** · finite original JVM · matched. {"return": "8,8 10,10 12,12 14,14 16,16 18,18 true"} [Evidence](runs/20261213-142400-pr-commons-cli-443-7-review-301848f4/observations.json)
- **fix** · finite original JVM · matched. {"return": "10,10 11,11 12,12 14,14 16,16 18,18 true"} [Evidence](runs/20261213-142400-pr-commons-cli-443-7-review-301848f4/observations.json)

### Variation · formula

The submitted head follows max(7, p + 2) + p throughout. The parent fails this rule below 5.

Width 80, one -n with version 1.0, left padding 3 through 8 inclusive. Report zero-based header and version offsets in order.

The short option uses p spaces plus two characters. Only the submitted head floors that width at seven.

Falsifier — The width stays fixed at seven even after the prefix outgrows it.

Alternative implementation — The width stays fixed at seven even after the prefix outgrows it.

Distinguishing public observation — Width 80, one -n with version 1.0, left padding 3 through 8 inclusive. Report zero-based header and version offsets in order.

Independent control — Both wide renderings put both labels at offset 17.

Independent control — wide

- **parent** · finite original JVM · matched. {"return": "8,8 10,10 12,12 14,14 16,16 18,18 false"} [Evidence](runs/20261213-142400-pr-commons-cli-443-7-review-301848f4/observations.json)
- **fix** · finite original JVM · matched. {"return": "10,10 11,11 12,12 14,14 16,16 18,18 true"} [Evidence](runs/20261213-142400-pr-commons-cli-443-7-review-301848f4/observations.json)

### Control · wide

Both wide renderings put both labels at offset 17.

Use -n,--number with p = 3.

The 14-character prefix exceeds the floor.

Falsifier — An unconditional header shift moves a long option.

Alternative implementation — An unconditional header shift moves a long option.

Distinguishing public observation — Use -n,--number with p = 3.

Independent control — Both wide renderings put both labels at offset 17.

Independent control — wide

- **parent** · finite original JVM · matched. {"return": "17,17"} [Evidence](runs/20261213-142400-pr-commons-cli-443-7-review-301848f4/observations.json)
- **fix** · finite original JVM · matched. {"return": "17,17"} [Evidence](runs/20261213-142400-pr-commons-cli-443-7-review-301848f4/observations.json)

## Preservation and coverage

Registered controls include wide.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 10.7 minutes after submission.

Earlier stop in `20261213-142400-pr-commons-cli-443-7-review-c41b2ccc`. step 1 (Check registered project claims) exited 1, expected 0

[`20261213-142400-pr-commons-cli-443-7-review-c41b2ccc` job specification](../../../../../../../jobs/2026/12/13/20261213-142400-pr-commons-cli-443-7-review-c41b2ccc.json)

[`20261213-142400-pr-commons-cli-443-7-review-301848f4` job specification](../../../../../../../jobs/2026/12/13/20261213-142400-pr-commons-cli-443-7-review-301848f4.json)

[Execution record and original classpath](runs/20261213-142400-pr-commons-cli-443-7-review-301848f4/execution.json)

The fixed 7 + p prediction was refuted. This successor separates the equality of offsets from the width floor.

[Job states, qualified conclusions and reproduction details](review.json)
