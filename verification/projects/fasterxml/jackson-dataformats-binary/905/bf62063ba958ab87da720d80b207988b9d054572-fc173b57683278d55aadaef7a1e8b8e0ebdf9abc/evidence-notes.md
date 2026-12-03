# jackson-dataformats-binary-905 calibration review

**Open.** Apache Avro independently produced and decoded two records, verified the writer fingerprint under the reader alias, and distinguished unframed −98. Both original Jackson runtime matrices remain unmeasured.

The Jackson Avro parser and feature enum as consumed by readers of Apache Avro messages. [Upstream pull request](https://github.com/fasterxml/jackson-dataformats-binary/pull/905)

Parent `bf62063ba958ab87da720d80b207988b9d054572` and landed `fc173b57683278d55aadaef7a1e8b8e0ebdf9abc`.

**Remaining obligation.** The 3.4.0-SNAPSHOT build parent is absent, exact-source javac lacks Jackson core, and neither 3.4 release matched. Parent opt-in is unavailable in source. Default and landed opt-in behavior require original decoder artifacts.

[First assessment](first-assessment.md) · [Registered claims, controls and falsifiers](plan.json) · [Source classification](routing.json)

## Method and assistance

Generate a benign writer record and parsing fingerprint independently with Apache Avro, then observe each original Jackson decoder with default and opt-in settings.

Reopened both withheld original build routes and release matches. Requested only the independent Apache Avro writer.

The caller author saw the evaluator notes before registration. The source classifier saw the pinned files and packaging alone.

| Original decoder | Default mode | Single-object opt-in |
|---|---|---|
| Parent | Runtime withheld | Feature absent from the pinned enum |
| Landed | Runtime withheld | Feature present, runtime withheld |

## Registered attempts

| Job | Queue or result | Measured step seconds |
|---|---|---:|
| [20261203-170600-guided-java-pr-calib-jackson-dataformats-8ed2ab5d](../../../../../jobs/2026/12/03/20261203-170600-guided-java-pr-calib-jackson-dataformats-8ed2ab5d.json) | passed | 8.1 |

## Readbacks

- [producer.json](measurements/20261203-170600-guided-java-pr-calib-jackson-dataformats-8ed2ab5d/producer.json)
- [concatenated.avro](measurements/20261203-170600-guided-java-pr-calib-jackson-dataformats-8ed2ab5d/concatenated.avro)
- [reader.avsc](measurements/20261203-170600-guided-java-pr-calib-jackson-dataformats-8ed2ab5d/reader.avsc)
- [record-42.avro](measurements/20261203-170600-guided-java-pr-calib-jackson-dataformats-8ed2ab5d/record-42.avro)
- [record-7.avro](measurements/20261203-170600-guided-java-pr-calib-jackson-dataformats-8ed2ab5d/record-7.avro)
- [unframed.avro](measurements/20261203-170600-guided-java-pr-calib-jackson-dataformats-8ed2ab5d/unframed.avro)
- [writer.avsc](measurements/20261203-170600-guided-java-pr-calib-jackson-dataformats-8ed2ab5d/writer.avsc)

[Proof Workflow report](review.md)

## Suggested refinement

Register producer and consumer separately when one side of a wire comparison cannot be prepared.
