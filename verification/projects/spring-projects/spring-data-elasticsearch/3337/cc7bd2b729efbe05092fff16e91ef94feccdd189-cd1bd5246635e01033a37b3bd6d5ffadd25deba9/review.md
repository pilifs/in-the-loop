# Proof Workflow review

Spring Data Elasticsearch #3337 · Preserve adjacent nanosecond timestamps

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `D08.5` · Predict success at 643933000 ns → `DateTimeParseException` for the same saved value. The parent `cc7bd2b729ef` returned `2026-08-28T02:58:45.643933Z -> second=1787885925, nano=643933000, next=2026-08-28T02:58:45.643933Z`. The merge `cd1bd5246635` returned `2026-08-28T02:58:45.643933Z -> java.time.format.DateTimeParseException, cause=null, next=2026-08-28T02:58:45.643933000Z`. [Claim](#remaining-defect--d085) · [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json) · candidate [`RC-53fe4f09ad`](../../../../../review-candidates.md#rc-53fe4f09ad)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Use Instant and UTC in a fresh JVM. Observe both precision and readability. D08.6 tests the reverse compatibility direction. Entity-reader fallbacks remain open. Reconstructed Spring Data 4.2.0-SNAPSHOT parent bea433eede5c and Commons bd0ccbb51254. No server execution or later revision is covered.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: spring-data-build at bea433eede5c (4.2.0-SNAPSHOT), spring-data-commons at bd0ccbb51254 (4.2.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 67d817abb14d (receipt 891245a704ec). [Setup receipt](../../../../../readiness/receipts/066e27bc0141376f1428924ecba1fe86231e059824b827b90496a89018913aeb.json)

**Parent `cc7bd2b729ef`.** The original JVM observation was `{"return": "2026-08-28T02:58:45.643933Z -> second=1787885925, nano=643933000"}`.

**Landed revision `cd1bd5246635`.** The original JVM observation was `{"return": "2026-08-28T02:58:45.643933764Z -> second=1787885925, nano=643933764"}`.

[Landed comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/cc7bd2b729efbe05092fff16e91ef94feccdd189...cd1bd5246635e01033a37b3bd6d5ffadd25deba9) · [Submitted PR](https://github.com/spring-projects/spring-data-elasticsearch/pull/3337) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · D08.1

`.643933Z` with 643933000 ns → `.643933764Z` with 643933764 ns. Epoch second unchanged.

Format and parse the fixed instant. Reconstructed Spring Data 4.2.0-SNAPSHOT parent bea433eede5c and Commons bd0ccbb51254.

The fractional part represents exactly 643933764 billionths of one second.

Falsifier — The merged suffix rounds, truncates or parses to a different second.

Alternative implementation — The merged suffix rounds, truncates or parses to a different second.

Distinguishing public observation — Format and parse the fixed instant. `.643933Z` with 643933000 ns → `.643933764Z` with 643933764 ns. Epoch second unchanged.

Independent control — D08.3 · Switch only to `DateFormat.strict_date_optional_time` at the original instant. The sibling format specifies millisecond precision.

Independent control — D08.3

- **parent** · finite original JVM · matched. {"return": "2026-08-28T02:58:45.643933Z -> second=1787885925, nano=643933000"} [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json)
- **fix** · finite original JVM · matched. {"return": "2026-08-28T02:58:45.643933764Z -> second=1787885925, nano=643933764"} [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json)

### Variation · D08.2

`.643933Z` with 643933000 ns → `.643933765Z` with 643933765 ns.

Add exactly one nanosecond to the input. Reconstructed Spring Data 4.2.0-SNAPSHOT parent bea433eede5c and Commons bd0ccbb51254.

Both inputs occupy the same microsecond but differ at the last decimal place.

Falsifier — The merged instants collapse or differ by more than 1 ns.

Alternative implementation — The merged instants collapse or differ by more than 1 ns.

Distinguishing public observation — Add exactly one nanosecond to the input. `.643933Z` with 643933000 ns → `.643933765Z` with 643933765 ns.

Independent control — D08.3 · Switch only to `DateFormat.strict_date_optional_time` at the original instant. The sibling format specifies millisecond precision.

Independent control — D08.3

- **parent** · finite original JVM · matched. {"return": "2026-08-28T02:58:45.643933Z -> second=1787885925, nano=643933000"} [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json)
- **fix** · finite original JVM · matched. {"return": "2026-08-28T02:58:45.643933765Z -> second=1787885925, nano=643933765"} [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json)

### Control · D08.3

Both emit `.643Z` and parse to 643000000 ns.

Switch only to `DateFormat.strict_date_optional_time` at the original instant. Reconstructed Spring Data 4.2.0-SNAPSHOT parent bea433eede5c and Commons bd0ccbb51254.

The sibling format specifies millisecond precision.

Falsifier — The sibling gains or loses precision.

Alternative implementation — The sibling gains or loses precision.

Distinguishing public observation — Switch only to `DateFormat.strict_date_optional_time` at the original instant. Both emit `.643Z` and parse to 643000000 ns.

Independent control — D08.3 · Switch only to `DateFormat.strict_date_optional_time` at the original instant. The sibling format specifies millisecond precision.

Independent control — D08.3

- **parent** · finite original JVM · matched. {"return": "2026-08-28T02:58:45.643Z -> second=1787885925, nano=643000000"} [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json)
- **fix** · finite original JVM · matched. {"return": "2026-08-28T02:58:45.643Z -> second=1787885925, nano=643000000"} [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json)

### Challenge · D08.4

0 → 1, with the original epoch second preserved.

Use JDK `Instant.parse` on each of the two formatted strings. Measure `Duration.between(first,second).toNanos()`. Reconstructed Spring Data 4.2.0-SNAPSHOT parent bea433eede5c and Commons bd0ccbb51254.

An independent ISO reader should be able to recover the exact interval.

Falsifier — The library reads its own output but the independent reader rejects it or sees the wrong delta.

Alternative implementation — The library reads its own output but the independent reader rejects it or sees the wrong delta.

Distinguishing public observation — Use JDK `Instant.parse` on each of the two formatted strings. Measure `Duration.between(first,second).toNanos()`. 0 → 1, with the original epoch second preserved.

Independent control — D08.3 · Switch only to `DateFormat.strict_date_optional_time` at the original instant. The sibling format specifies millisecond precision.

Independent control — D08.3

- **parent** · finite original JVM · matched. {"return": "2026-08-28T02:58:45.643933Z / 2026-08-28T02:58:45.643933Z, seconds=1787885925/1787885925, deltaNs=0"} [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json)
- **fix** · finite original JVM · matched. {"return": "2026-08-28T02:58:45.643933764Z / 2026-08-28T02:58:45.643933765Z, seconds=1787885925/1787885925, deltaNs=1"} [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json)

### Remaining defect · D08.5

Predict success at 643933000 ns → `DateTimeParseException` for the same saved value.

Pass the literal parent output ending `.643933Z` into the nanos converter’s `parse(text,Instant.class)` on each revision. Reconstructed Spring Data 4.2.0-SNAPSHOT parent bea433eede5c and Commons bd0ccbb51254.

The formatter now requires nine fractional digits, giving old six-digit records a possible compatibility break.

Falsifier — The new reader accepts the six-digit text at the original instant.

Alternative implementation — The new reader accepts the six-digit text at the original instant.

Distinguishing public observation — Pass the literal parent output ending `.643933Z` into the nanos converter’s `parse(text,Instant.class)` on each revision. Predict success at 643933000 ns → `DateTimeParseException` for the same saved value.

Independent control — D08.3 · Switch only to `DateFormat.strict_date_optional_time` at the original instant. The sibling format specifies millisecond precision.

Independent control — D08.3

- **parent** · finite original JVM · matched. {"return": "2026-08-28T02:58:45.643933Z -> second=1787885925, nano=643933000, next=2026-08-28T02:58:45.643933Z"} [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json)
- **fix** · finite original JVM · matched. {"return": "2026-08-28T02:58:45.643933Z -> java.time.format.DateTimeParseException, cause=null, next=2026-08-28T02:58:45.643933000Z"} [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json)

### Variation · D08.6

Expect DateTimeParseException on the parent and 643933764 ns in the original second on the landing. Subsequent formatting still follows the local width.

Parse the literal 2026-08-28T02:58:45.643933764Z as an Instant on both nanos readers. Format the independently parsed JDK instant afterward. Reconstructed Spring Data 4.2.0-SNAPSHOT parent bea433eede5c and Commons bd0ccbb51254.

A fixed six-digit formatter cannot consume three more digits. The new pattern admits all nine.

Falsifier — The old reader consumes all nine digits or the new one discards precision.

Alternative implementation — The old reader consumes all nine digits or the new one discards precision.

Distinguishing public observation — Parse the literal 2026-08-28T02:58:45.643933764Z as an Instant on both nanos readers. Format the independently parsed JDK instant afterward. Expect DateTimeParseException on the parent and 643933764 ns in the original second on the landing. Subsequent formatting still follows the local width.

Independent control — D08.3 · Switch only to `DateFormat.strict_date_optional_time` at the original instant. The sibling format specifies millisecond precision.

Independent control — D08.3

- **parent** · finite original JVM · matched. {"return": "2026-08-28T02:58:45.643933764Z -> java.time.format.DateTimeParseException, cause=null, next=2026-08-28T02:58:45.643933Z"} [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json)
- **fix** · finite original JVM · matched. {"return": "2026-08-28T02:58:45.643933764Z -> second=1787885925, nano=643933764, next=2026-08-28T02:58:45.643933764Z"} [Evidence](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/observations.json)

## Preservation and coverage

Registered controls include D08.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 30.6 minutes after submission.

[`20261215-023957-spring-05-data-obser-d08-af0b657a` job specification](../../../../../jobs/2026/12/15/20261215-023957-spring-05-data-obser-d08-af0b657a.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/fresh-builds.json)

- fix spring-data-elasticsearch-6.2.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-data-elasticsearch-6.2.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

## Setup limitation

Surefire 3.6.1 could not execute the selected tests with the pinned Develocity extension. Reconstructed Spring Data 4.2.0-SNAPSHOT parent bea433eede5c and Commons bd0ccbb51254. Exact historical snapshot bytes remain unavailable.

- [Initial consumer stop](../../../../../results/2026/12/15/20261215-010323-resolve-09163a30e1f1-d08-build-the-jars/outputs/verification/readiness/receipts/09163a30e1f1a9e6e9c0a20f40926becb8f7920154238f4025f0ea7ffdc489ed.json)
- [Reconstruction](../../../../../readiness/receipts/891245a704ec43654ee572243c5f00568e3db8fb064569bab37e4a45a9afb34f.json)
- [Build with reconstructed inputs](../../../../../readiness/receipts/066e27bc0141376f1428924ecba1fe86231e059824b827b90496a89018913aeb.json)

[Execution record and original classpath](runs/20261215-023957-spring-05-data-obser-d08-af0b657a/execution.json)

Fresh caller inputs. No prior comparison or result reused. Setup from verification/setups/spring-05-data at 7c86cd3e.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
