# Proof Workflow review

On both pins the exact fraction (-2^k+1)/2^k truncates to zero through DD.longValue().

## Consumer observations

### Original assessment

The original JVM reproduced the parent counterexample. The landed bytecode satisfies the same bounded property. The registered domain is All eight k in [55,62] at original DD entry through PublicCaller.conforms.

- Parent `b839749b5cbb` — refuted under k >= 55 && k <= 62. Independent JVM control mirror matched. The original JVM reproduced the witness at k=62.
- Fix `1e98cfad5931` — established under k >= 55 && k <= 62. Independent JVM control mirror matched.

[Plan](plan.json) · [Registration](caller-target.json) · [Deployment](original-deployment.json) · [Observer](public/target.json) · [Receipt](../../../../../results/2026/12/03/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746/result.json) · [Parent target](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746/receipts/fraction-parent/20261203T205840Z-2fe1fb6c/result.json) · [Parent control](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/observations.json) · [Fix target](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746/receipts/fraction-fix/20261203T205841Z-e9cf60a1/result.json) · [Fix control](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/observations.json)

**Primary intent — the bug reproduced on the parent, and the fix holds on the merge.** The strict caller target used unwind 32 after the earlier attempt at 32. [parent refuted](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746/receipts/fraction-parent/20261203T205840Z-2fe1fb6c/result.json) · [fix established](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746/receipts/fraction-fix/20261203T205841Z-e9cf60a1/result.json) · [Original plan and scope](plan.json)

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `b839749b5cbb`.** The registered finite prediction was refuted. The original JVM observation was `{"return": "55=-1,56=-1,57=-1,58=-1,59=-1,60=-1,61=-1,62=-1"}`.

**Landed revision `1e98cfad5931`.** The registered finite prediction was established. The original JVM observation was `{"return": "55=0,56=0,57=0,58=0,59=0,60=0,61=0,62=0"}`.

[Landed comparison](https://github.com/apache/commons-numbers/compare/b839749b5cbba8960925774ad5574e4fea3ce75b...1e98cfad5931f9a024d9ad34e1a2face9c43146c) · [Submitted PR](https://github.com/apache/commons-numbers/pull/225) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · negative

The original DD conversion agrees at every exponent with exact integer-fraction truncation toward zero.

k = 55 through 62, DD.ofSum(-1.0, 2^-k).

One caller using the original DD.ofSum and longValue; an independent signed-integer fraction oracle for each exponent.

Falsifier — A nonzero result for any negative fraction, or failure of the controls.

Independent control — mirror

- **parent** · finite original JVM · unexpected difference. {"return": "55=-1,56=-1,57=-1,58=-1,59=-1,60=-1,61=-1,62=-1"} [Evidence](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/observations.json)
- **fix** · finite original JVM · matched. {"return": "55=0,56=0,57=0,58=0,59=0,60=0,61=0,62=0"} [Evidence](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/observations.json)

### Control · mirror

The reflected positive values truncate to zero at all eight exponents.

k = 55 through 62, DD.ofSum(1.0, -2^-k).

One caller using the original DD.ofSum and longValue; an independent signed-integer fraction oracle for each exponent.

Falsifier — A nonzero result for any negative fraction, or failure of the controls.

Independent control — mirror

- **parent** · finite original JVM · matched. {"return": "55=0,56=0,57=0,58=0,59=0,60=0,61=0,62=0"} [Evidence](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/observations.json)
- **fix** · finite original JVM · matched. {"return": "55=0,56=0,57=0,58=0,59=0,60=0,61=0,62=0"} [Evidence](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/observations.json)

### Preservation · integer

Exact minus one remains minus one.

DD.of(-1.0).

One caller using the original DD.ofSum and longValue; an independent signed-integer fraction oracle for each exponent.

Falsifier — A nonzero result for any negative fraction, or failure of the controls.

Independent control — mirror

- **parent** · finite original JVM · matched. {"return": "-1"} [Evidence](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/observations.json)
- **fix** · finite original JVM · matched. {"return": "-1"} [Evidence](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/observations.json)

### Formal obligation · formal

The returned long equals mathematical truncation toward zero for each negative fraction.

All eight k in [55,62] at original DD entry through PublicCaller.conforms.

The exact numerator 1 - 2^k is strictly between -2^k and zero.

Falsifier — An in-domain checked mismatch observed on the original JVM.

Independent control — mirror

- **parent** · finite original JVM · refuted by original JVM. 8 direct predicate readbacks. Violating input(s) 55, 56, 57, 58, 59, 60, 61, 62. The strict native target is **refuted** under `k >= 55 && k <= 62` on 21.0.13+9-LTS. [Qualified target receipt](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746/receipts/fraction-parent/20261203T205840Z-2fe1fb6c/result.json) The retry used unwind 32 and array bound 96. [Earlier attempt at unwind 32](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/native-parent.json) [Evidence](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 8 direct predicate readbacks. The strict native target is **established** under `k >= 55 && k <= 62` on 21.0.13+9-LTS. [Qualified target receipt](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746/receipts/fraction-fix/20261203T205841Z-e9cf60a1/result.json) The retry used unwind 32 and array bound 96. [Earlier attempt at unwind 32](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/native-fix.json) [Evidence](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2/native-fix.json)

## Preservation and coverage

Registered controls include mirror.

The finite observations recorded 1 unexpected differences.

Direct JVM counterexamples refuted the proposed property formal.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 29.7 minutes after submission.

[`20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2` job specification](../../../../../jobs/2026/12/03/20261203-202000-guided-java-pr-calib-commons-numbers-225-cc38bae2.json)

[`20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746` job specification](../../../../../jobs/2026/12/03/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746.json)

[Execution record and original classpath](runs/20261203-202000-guided-java-pr-calib-commons-numbers-225-cd67f746/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
