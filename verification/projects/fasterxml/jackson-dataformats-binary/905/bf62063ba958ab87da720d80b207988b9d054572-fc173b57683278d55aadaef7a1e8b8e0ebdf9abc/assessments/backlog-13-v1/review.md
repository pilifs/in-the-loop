# Proof Workflow review

Read independent Apache Avro messages through both Jackson defaults and the new opt-in

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rebuilt dependencies 6766416eebf0 only. No equivalence with published snapshots or arbitrary schemas.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 5a9cbc103e9c (3.4.0-SNAPSHOT), jackson-parent at d2eda1b8c7b6 (2.24-SNAPSHOT), jackson-annotations at 8bb775f0a0e7 (2.24-SNAPSHOT), jackson-core at f4922d00649a (3.4.0-SNAPSHOT), jackson-databind at de3cb9eb66e9 (3.4.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 6766416eebf0 (receipt 50f09edc537b). [Setup receipt](../../../../../../../readiness/receipts/49ab5418b7bdd078fc64ecf1dbefe90c6117cf092f25107ddf1b43854b9fc0a3.json)

**Parent `bf62063ba958`.** The original JVM observation was `{"return": "feature absent"}`.

**Landed revision `fc173b576832`.** The original JVM observation was `{"return": "1aedafb33a8308fc 2 [7, 42] EOF"}`.

[Landed comparison](https://github.com/fasterxml/jackson-dataformats-binary/compare/bf62063ba958ab87da720d80b207988b9d054572...fc173b57683278d55aadaef7a1e8b8e0ebdf9abc) · [Submitted PR](https://github.com/fasterxml/jackson-dataformats-binary/pull/905) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · wire

The opt-in reads exactly 7 then 42 under the alias. The parent lacks the option.

Two independently framed Meter records read as reading with writer fingerprint 1aedafb33a8308fc.

Apache Avro round-tripped each record with the same reader alias.

Falsifier — The reader consumes only one message, rejects the alias, or returns header bytes as data.

Alternative implementation — The reader consumes only one message, rejects the alias, or returns header bytes as data.

Distinguishing public observation — Two independently framed Meter records read as reading with writer fingerprint 1aedafb33a8308fc.

Independent control — The unframed integer decodes as −98 on both defaults.

Independent control — raw

- **parent** · finite original JVM · matched. {"return": "feature absent"} [Evidence](runs/20261213-142400-pr-jackson-datafor-9-review-0773b7eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "1aedafb33a8308fc 2 [7, 42] EOF"} [Evidence](runs/20261213-142400-pr-jackson-datafor-9-review-0773b7eb/observations.json)

### Variation · single

One message yields one aliased value with opt-in.

Only the first 11-byte frame.

The independent writer recorded 7.

Falsifier — The reader requires a following record or decodes the wrong field.

Alternative implementation — The reader requires a following record or decodes the wrong field.

Distinguishing public observation — Only the first 11-byte frame.

Independent control — The unframed integer decodes as −98 on both defaults.

Independent control — raw

- **parent** · finite original JVM · matched. {"return": "feature absent"} [Evidence](runs/20261213-142400-pr-jackson-datafor-9-review-0773b7eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "1aedafb33a8308fc 1 [7] EOF"} [Evidence](runs/20261213-142400-pr-jackson-datafor-9-review-0773b7eb/observations.json)

### Challenge · default

Both default readers interpret framing and fingerprint as ordinary integers.

Same concatenated input with default settings.

Unsigned varints and zigzag decoding of the header and fingerprint give four extra values per frame.

Falsifier — Either default automatically strips a frame or stops early.

Alternative implementation — Either default automatically strips a frame or stops early.

Distinguishing public observation — Same concatenated input with default settings.

Independent control — The unframed integer decodes as −98 on both defaults.

Independent control — raw

- **parent** · finite original JVM · matched. {"return": "1aedafb33a8308fc 10 [-98, 574, -3714, -28158938, 7, -98, 574, -3714, -28158938, 42] EOF"} [Evidence](runs/20261213-142400-pr-jackson-datafor-9-review-0773b7eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "1aedafb33a8308fc 10 [-98, 574, -3714, -28158938, 7, -98, 574, -3714, -28158938, 42] EOF"} [Evidence](runs/20261213-142400-pr-jackson-datafor-9-review-0773b7eb/observations.json)

### Control · raw

The unframed integer decodes as −98 on both defaults.

Raw two-byte integer equal to the message prefix.

The independent Avro encoder and decoder agree on −98.

Falsifier — A reader mistakes the ordinary integer for a frame and waits for a fingerprint.

Alternative implementation — A reader mistakes the ordinary integer for a frame and waits for a fingerprint.

Distinguishing public observation — Raw two-byte integer equal to the message prefix.

Independent control — The unframed integer decodes as −98 on both defaults.

Independent control — raw

- **parent** · finite original JVM · matched. {"return": "-98"} [Evidence](runs/20261213-142400-pr-jackson-datafor-9-review-0773b7eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "-98"} [Evidence](runs/20261213-142400-pr-jackson-datafor-9-review-0773b7eb/observations.json)

## Preservation and coverage

Registered controls include raw.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 5.5 minutes after submission.

[`20261213-142400-pr-jackson-datafor-9-review-0773b7eb` job specification](../../../../../../../jobs/2026/12/13/20261213-142400-pr-jackson-datafor-9-review-0773b7eb.json)

[Execution record and original classpath](runs/20261213-142400-pr-jackson-datafor-9-review-0773b7eb/execution.json)

The first assessment measured only the Apache producer. Its exact fixtures now reach both Jackson module builds.

[Job states, qualified conclusions and reproduction details](review.json)
