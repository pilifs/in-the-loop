# Proof Workflow review

Persist the layout header before the first event

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both are predicted to produce [A,B] with no header. The landed change still leaves an empty pre-created log without the header required for a self-contained layout. Both revisions returned `A B`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/observations.json) · candidate [`RC-9f21d7d0da`](../../../../../review-candidates.md#rc-9f21d7d0da)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `df88b41665bd`.** The original JVM observation was `{"return": "A\nB\n"}`.

**Landed revision `ea28f5a78b22`.** The original JVM observation was `{"return": "H\nA\nB\n"}`.

The additional runtime on both original revisions passed its offline setup operation `b79bcaeddc6a`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/apache/logging-log4j2/compare/df88b41665bdd92287dbf203eb40fb5139992fb2...ea28f5a78b22c342fa11087adec1d34f356f7f8d) · [Submitted PR](https://github.com/apache/logging-log4j2/pull/4469) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent file has lines [A,B]. Landed has [H,A,B]. Every line ends in one LF.

Create a previously nonexistent file, write A then B

The factory requests a header at creation. The issue and test describe the first header being sent to a null output stream.

Falsifier — Wrong, duplicate or misplaced header, lost line or different bytes.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/change-plan/receipts/7a14b03221de7059af43e44a2a6c9ee2163dc1fb694cc126ba8d337a8e880c35.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "A\nB\n"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/observations.json)
- **fix** · finite original JVM · matched. {"return": "H\nA\nB\n"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/observations.json)

### Variation · q2

Parent lines [B,A], landed [H,B,A], with the same line terminators.

Reverse only the two data writes to B then A

Header delivery precedes all data writes. Caller order controls the body.

Falsifier — Data reversal also reorders the header or either line is missing.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/change-plan/receipts/7ab9d003ab95993c5950d78ad12a5fafa291cd50ef9580b4b47d71146a4fcad1.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "B\nA\n"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/observations.json)
- **fix** · finite original JVM · matched. {"return": "H\nB\nA\n"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/observations.json)

### Control · q3

Both have [X,A,B].

Prepopulate the path with X followed by LF; leave append=true

Reopening an existing nonempty append target must preserve its existing header/body.

Falsifier — A second header, truncation or reordered data.

Independent control — Independent expected readback: Reopening an existing nonempty append target must preserve its existing header/body.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/change-plan/receipts/1ea7aaf9ffb2da26f44cf34842cf497627737f996c6a9b4933a80c05b5a7035e.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "X\nA\nB\n"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/observations.json)
- **fix** · finite original JVM · matched. {"return": "X\nA\nB\n"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/observations.json)

### Challenge · q4

Parent [A,B], landed [H,A,B]. No bytes follow the final LF.

Keep the intent fixture and read the released output of MemoryMappedFileManager.getFileManager instead

Both managers implement the same layout contract through different physical write paths. Closing a mapping should leave the logical byte length.

Falsifier — The opening bytes or post-close length differ between the two managers on landed.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/change-plan/receipts/1b70717bd98558f1e5d59ceea9b397e1a8447eb7df247c27564b66923658f69d.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "A\nB\n"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/observations.json)
- **fix** · finite original JVM · matched. {"return": "H\nA\nB\n"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/observations.json)

### Remaining defect · q5

Both are predicted to produce [A,B] with no header. The landed change still leaves an empty pre-created log without the header required for a self-contained layout.

Append to a previously created zero-length file with the same layout

The factory tests file existence, not whether any bytes have been written. The tests prepopulate their existing-file case with nonempty content.

Falsifier — Landed writes H before A on an existing empty path.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/change-plan/receipts/4017fdaf9039b348049bfa03412123c5944ae9f35d0e6684066dd72109e8d7c7.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "A\nB\n"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/observations.json)
- **fix** · finite original JVM · matched. {"return": "A\nB\n"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/observations.json)

### Formal obligation · general

Persist the layout header before the first event

All supported public inputs, configurations and operation histories at this entry.

The PR reports that three header-requiring matrix entries failed before the fix and the existing append case passed. Its tests independently read whole files. Merely observing a nonempty file misses both header position and truncation.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 38.9 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4469-ca90e793/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
