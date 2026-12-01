# Proof Workflow review

Publish a segment's field metadata only when the update is eligible

**Parent `fb76d84770a8`.** Open. The ordinary completed-update fixture can observe each FieldInfosFormat publication but cannot identify a still-ineligible field update at the target generation. The broader overlap claim remains open.

**Landed revision `fa859ba65f60`.** Open. The ordinary completed-update fixture can observe each FieldInfosFormat publication but cannot identify a still-ineligible field update at the target generation. The broader overlap claim remains open.

[Landed comparison](https://github.com/apache/lucene/compare/fb76d84770a876284d8b722764e18620a1f01d6d...fa859ba65f605856c39991bbb37016cf37110448) · [Submitted PR](https://github.com/apache/lucene/pull/16989) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent is predicted to advertise tag as BINARY while writing the eligible numeric change. Landed must omit tag in that generation and retain num as NUMERIC.

Order [publish metadata generation, tag becomes eligible]. Inspect only that publication for presence and advertised type of tag.

The only queued tag change belongs to a later generation. The codec's metadata callback exposes what the writer advertises before a subsequent reader consumes it.

Falsifier — The landed metadata lists tag already, or drops num.

Independent control — q3

- **parent** · open · open. The ordinary completed-update fixture can observe each FieldInfosFormat publication but cannot identify a still-ineligible field update at the target generation. The broader overlap claim remains open.
- **fix** · open · open. The ordinary completed-update fixture can observe each FieldInfosFormat publication but cannot identify a still-ineligible field update at the target generation. The broader overlap claim remains open.

### Variation · q2

Both must now include tag as BINARY alongside num as NUMERIC.

Reverse only that relative order to [tag becomes eligible, publish metadata generation]. Keep the target segment, field names and values fixed.

Reversing the cutoff relationship makes the first tag update eligible for this publication.

Falsifier — Landed permanently suppresses the field, or a pin records the wrong type.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/change-plan/receipts/a4e34c358dd2ed6cf5d1b39f8fb5949b7e21d498fa511e79db48a3de67ca291f.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[NUMERIC,BINARY]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/observations.json)
- **fix** · finite original JVM · matched. {"return": "[NUMERIC,BINARY]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/observations.json)

### Control · q3

Both advertise num as NUMERIC and omit tag from the target's field metadata.

Publish only the numeric change in a segment where tag has never been requested. Use a separate seed segment with tag="c".

A field in a different segment cannot establish a local column.

Falsifier — Target metadata registers tag merely because it exists elsewhere in the index.

Independent control — Independent expected readback: A field in a different segment cannot establish a local column.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/change-plan/receipts/3e5d2a24e3d010c59749cc3268a149816e27012184a087e9fc3eaf6a2a37d06c.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[NUMERIC,absent]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/observations.json)
- **fix** · finite original JVM · matched. {"return": "[NUMERIC,absent]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/observations.json)

### Challenge · q4

Both pins should expose A.tag absent in the old snapshot, a in the new, and C.tag=c in both. The new A.num must still be 7.

On a completed update history, capture a DirectoryReader before changing target A.tag, then update it to a, commit and open an independent reader. Read A and seed C by unique term and map the hit to its leaf before each advanceExact.

An advertised field must have usable stored values while the old reader retains its original generation.

Falsifier — The old reader changes, or the new reader advertises tag but cannot retrieve its bytes.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/change-plan/receipts/9fe08d87d96db8558d425f961baa03d444fb9a57e7b0b0f9a478825c3f9bdbc5.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absent,1|c,absent|a,7|c,absent"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/observations.json)
- **fix** · finite original JVM · matched. {"return": "absent,1|c,absent|a,7|c,absent"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/observations.json)

### Formal obligation · general

Publish a segment's field metadata only when the update is eligible

All supported public inputs, configurations and operation histories at this entry.

The PR reports the older writer could close at a subsequent merge. The landed regression checks a usable writer and exact numeric/binary values after overlap. Capturing metadata at its first public codec boundary tests the preceding inconsistency directly. Only the finished case needs to consume the resulting values.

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
The first useful job result arrived 44.0 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
