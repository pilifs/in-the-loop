# Proof Workflow review

Publish a segment's field metadata only when the update is eligible

**Primary intent — open on both revisions.**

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

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/change-plan/receipts/df185d889193901dae7fa274409da07301f98496ef527219b4ed4adb292f4d04.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[NUMERIC,BINARY]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[NUMERIC,BINARY]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/observations.json)

### Control · q3

Both advertise num as NUMERIC and omit tag from the target's field metadata.

Publish only the numeric change in a segment where tag has never been requested. Use a separate seed segment with tag="c".

A field in a different segment cannot establish a local column.

Falsifier — Target metadata registers tag merely because it exists elsewhere in the index.

Independent control — Independent expected readback: A field in a different segment cannot establish a local column.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/change-plan/receipts/685e821f13442aae8599e2f093297895d3945795af0cabc74ebade237cf62d08.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[NUMERIC,absent]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[NUMERIC,absent]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/observations.json)

### Challenge · q4

Both pins should expose A.tag absent in the old snapshot, a in the new, and C.tag=c in both. The new A.num must still be 7.

On a completed update history, capture a DirectoryReader before changing target A.tag, then update it to a, commit and open an independent reader. Read A and seed C by unique term and map the hit to its leaf before each advanceExact.

An advertised field must have usable stored values while the old reader retains its original generation.

Falsifier — The old reader changes, or the new reader advertises tag but cannot retrieve its bytes.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/change-plan/receipts/723a310590e25e53b03b5febb894b74b5eaf514afe29fae8044ae902b5284f95.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absent,1|c,absent|a,7|c,absent"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/observations.json)
- **fix** · finite original JVM · matched. {"return": "absent,1|c,absent|a,7|c,absent"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/observations.json)

### Narrower obligation · q5

Both revisions supply directory, segment, suffix, FieldInfos and IOContext. The observed publication includes the numeric field and omits the unapplied binary field.

Inspect the public FieldInfosFormat.write signature and the target segment’s numeric-only metadata publication on the registered serial history.

The public codec signature defines the observer inputs. An independent completed update and its snapshot readback establish the two exposed boundaries.

Falsifier — An extra cutoff parameter or a binary tag in the numeric-only publication.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/change-plan/receipts/7573ed8eda05438806eaf3a7f8fab337d329f48dfb10c23f98aa5fe32cd22c13.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[Directory, SegmentInfo, String, FieldInfos, IOContext]|[NUMERIC,absent]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[Directory, SegmentInfo, String, FieldInfos, IOContext]|[NUMERIC,absent]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/observations.json)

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

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 44.0 minutes after submission.

Attempt `20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e` used an earlier registration. [Original execution](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/execution.json)

[Change-plan attempt 20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e.json)

[Change-plan attempt 20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-lucene-16989-e2329b4f/execution.json)

**First unbound operation for q1.** Associate the pending packet’s eligibility cutoff with a particular FieldInfosFormat.write callback. The public codec supplied the segment, suffix and field metadata. The serial observations establish the numeric-only and completed-update boundaries. The receipt carries no corresponding pending-packet cutoff. [First independent caller output](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/observations.json) · [Numeric-only publication receipt](runs/20261201-142000-java-pr-project-dept-lucene-16989-4aaa1f1e/change-plan/receipts/3e5d2a24e3d010c59749cc3268a149816e27012184a087e9fc3eaf6a2a37d06c.json)

[Job states, qualified conclusions and reproduction details](review.json)
