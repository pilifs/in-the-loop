# Proof Workflow review

R02 original public JVM controls for the unchanged strict experiment

[Previous assessment](../empty-builder-registered/review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 204a5f43292d (3.3.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 0dc36e0de6b1 (receipt dab9ccad2008). [Setup receipt](../../../../../../../readiness/receipts/a610eaca6311d4996f73fea41c3485317bd6274eba4bbacd5c37cb1a634da508.json)

**Parent `8059e7453b3b`.** The original JVM observation was `{"return": "ok/0/"}`.

**Landed revision `7dafcba852a8`.** The original JVM observation was `{"return": "bounds/0/"}`.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/8059e7453b3bb578ac48d3ea7e20d786fce2294e...7dafcba852a8d331cb9dc51dd644a05189fb06da) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1772) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

ok/0/ → bounds/0/

Call write(src, 0, -1).

Negative length is invalid. The parent loop exits before copying. The landed range check precedes the loop.

Falsifier — Any parent tuple other than ok/0/ or landed tuple other than bounds/0/, including an unexpected exception.

Alternative implementation — Accept a negative length as a successful empty slice.

Distinguishing public observation — Call write(src, 0, -1).

Independent control — q3

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "ok/0/"} [Evidence](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds/0/"} [Evidence](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/observations.json)

### Variation · q2

ok/0/ → bounds/0/

Reverse only the source byte order to cb and repeat Q1.

Changing byte order leaves the invalid length and the empty destination fixed.

Falsifier — Any parent tuple other than ok/0/ or landed tuple other than bounds/0/, including an unexpected exception.

Alternative implementation — Accept a negative length as a successful empty slice.

Distinguishing public observation — Reverse only the source byte order to cb and repeat Q1.

Independent control — q3

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "ok/0/"} [Evidence](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds/0/"} [Evidence](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/observations.json)

### Control · q3

ok/1/c → ok/1/c

Call write(src, 1, 1).

The half-open slice [1,2) selects the second byte.

Falsifier — Any parent tuple other than ok/1/c or landed tuple other than ok/1/c, including an unexpected exception.

Alternative implementation — Accept a negative length as a successful empty slice.

Distinguishing public observation — Call write(src, 1, 1).

Independent control — q4

Independent control — q4

- **parent** · finite original JVM · matched. {"return": "ok/1/c"} [Evidence](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/observations.json)
- **fix** · finite original JVM · matched. {"return": "ok/1/c"} [Evidence](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/observations.json)

### Control · q4

ok/2/bc → ok/2/bc

Call write(src).

A whole-array write selects both bytes in source order.

Falsifier — Any parent tuple other than ok/2/bc or landed tuple other than ok/2/bc, including an unexpected exception.

Alternative implementation — Accept a negative length as a successful empty slice.

Distinguishing public observation — Call write(src).

Independent control — q3

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "ok/2/bc"} [Evidence](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/observations.json)
- **fix** · finite original JVM · matched. {"return": "ok/2/bc"} [Evidence](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/observations.json)

### Challenge · q5

ok/1/c → bounds/1/c

Repeat Q1, then call write(src, 1, 1) on the same receiver after either exit.

A rejected first write leaves position zero available to the next valid slice.

Falsifier — Any parent tuple other than ok/1/c or landed tuple other than bounds/1/c, including an unexpected exception.

Alternative implementation — Accept a negative length as a successful empty slice.

Distinguishing public observation — Repeat Q1, then call write(src, 1, 1) on the same receiver after either exit.

Independent control — q3

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "ok/1/c"} [Evidence](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds/1/c"} [Evidence](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/observations.json)

### Control · q6

ok/1/22 on each revision.

Fresh ByteArrayBuilder(2), src contains decimal 17 then 34. Call write(src, 1, 1). Read size then the whole array in hex.

Index 1 selects decimal 34, hex 22.

Falsifier — Any exit other than normal, size other than one, or hex other than 22.

Alternative implementation — Accept a negative length as a successful empty slice.

Distinguishing public observation — Fresh ByteArrayBuilder(2), src contains decimal 17 then 34. Call write(src, 1, 1). Read size then the whole array in hex.

Independent control — q4

Independent control — q4

- **parent** · finite original JVM · matched. {"return": "ok/1/22"} [Evidence](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/observations.json)
- **fix** · finite original JVM · matched. {"return": "ok/1/22"} [Evidence](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/observations.json)

## Preservation and coverage

Registered controls include q3, q4, q6.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 21.6 minutes after submission.

[`20261215-093132-pr-jackson-core-1772-review-cb29ff88` job specification](../../../../../../../jobs/2026/12/15/20261215-093132-pr-jackson-core-1772-review-cb29ff88.json)

[Execution record and original classpath](runs/20261215-093132-pr-jackson-core-1772-review-cb29ff88/execution.json)

verification/projects/fasterxml/jackson-core/1772/8059e7453b3bb578ac48d3ea7e20d786fce2294e-7dafcba852a8d331cb9dc51dd644a05189fb06da/assessments/empty-builder-registered/review.md is the replay registration. Strict measurements live in the campaign to avoid a second proof.

[Job states, qualified conclusions and reproduction details](review.json)
