# Proof Workflow review

Append into a partially filled ByteBuffer without losing its cursor

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `567c0ec92533`.** The original JVM observation was `{"return": "2|2|0,3|[9, 1, 2]"}`.

**Landed revision `eb6bfcfe314b`.** The original JVM observation was `{"return": "2|2|3,8|[9, 1, 2]"}`.

[Landed comparison](https://github.com/apache/parquet-java/compare/567c0ec92533ef34f87b8bd9005f10e3c9fdc83d...eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e) · [Submitted PR](https://github.com/apache/parquet-java/pull/3870) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both return 2 and consume 2. Parent leaves (position,limit)=(0,3), landed (3,8). Absolute bytes 0..2 are [9,1,2] on both.

One source [1,2] at destination position 1

Two bytes of input extend a one-byte prefix. The issue supplies this exact cursor discrepancy.

Falsifier — The count or bytes differ, or the landed limit shrinks.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/change-plan/receipts/4ec298c0e876c3829c604bede8e37161b3711fe07e276790cfbea1ba678f2117.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2|2|0,3|[9, 1, 2]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/observations.json)
- **fix** · finite original JVM · matched. {"return": "2|2|3,8|[9, 1, 2]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/observations.json)

### Variation · q2

Same counts and cursors on each respective revision. Absolute bytes become [9,2,1].

Reverse only the source bytes to [2,1]

The stream copies bytes in encounter order independently of cursor bookkeeping.

Falsifier — Data are reordered or reversing them changes the cursor.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/change-plan/receipts/5b7cf79090e7e7e24c7b4002e73c025336bd772c4cec00917f4872afa12d9692.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2|2|0,3|[9, 2, 1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/observations.json)
- **fix** · finite original JVM · matched. {"return": "2|2|3,8|[9, 2, 1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/observations.json)

### Control · q3

Both return 2 and leave (3,8) with [9,1,2].

Keep the payload [1,2], split into two one-byte sources

The public multi-buffer path already appends. The contract does not vary with physical segmentation.

Falsifier — Either path returns a different count, cursor or prefix.

Independent control — Independent expected readback: The public multi-buffer path already appends. The contract does not vary with physical segmentation.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/change-plan/receipts/f46e3a9b778f8e7ca26a03397481ce60ba77cb663f239f9bceeed4897c8e745a.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2|2|3,8|[9, 1, 2]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/observations.json)
- **fix** · finite original JVM · matched. {"return": "2|2|3,8|[9, 1, 2]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/observations.json)

### Challenge · q4

Parent yields [7], landed [9,1,2,7].

Following the intent read, put byte 7 then flip once and drain via ByteBuffer.get()

Relative put uses the returned cursor and flip bounds the readable interval. A count-only check cannot observe the lost prefix.

Falsifier — The independent consumer sees extra, lost or overwritten bytes on landed.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/change-plan/receipts/e5c2695243b287f2ac487c0c729a85b32741e2fb4b8b6e2ad3642bf9154d6c90.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[7]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/observations.json)
- **fix** · finite original JVM · matched. {"return": "[9, 1, 2, 7]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/observations.json)

### Formal obligation · general

Append into a partially filled ByteBuffer without losing its cursor

All supported public inputs, configurations and operation histories at this entry.

Issue #3869 and the PR report twelve failing single-buffer cases and twelve passing multi-buffer controls before the fix, then all twenty-four passing. Those are upstream results. Two further public boundaries follow from the source. With unread source bytes and destination position=limit=2, both return 0. The parent flips to (0,2) and landed keeps (2,2). With an exhausted source and a fresh destination at position 1, limit 8, parent returns 0 and flips to (0,1). Landed returns −1 and retains (1,8). The second consumer, boundary states and byte-order reversal remain predictions.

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
The first useful job result arrived 81.7 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf.json)

## Setup limitation

Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

- [First setup stop and release matches](setup-stop.json)
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-parquet-jav-fc06d523/result.json)

The supplemental build uses the same revision pair as the [original input lock](../../../../../setups/java-pr-project-depth/input-lock.json). [Original setup record](../../../../../setups/java-pr-project-depth/setup-record.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-parquet-java-3870-5de011cf/execution.json)

JDK-only transitive source closure compiled directly from each locked Git revision. The original setup stop and its receipts are retained below. Every executed product class in this deployment is compiled from the pinned project sources.

[Job states, qualified conclusions and reproduction details](review.json)
