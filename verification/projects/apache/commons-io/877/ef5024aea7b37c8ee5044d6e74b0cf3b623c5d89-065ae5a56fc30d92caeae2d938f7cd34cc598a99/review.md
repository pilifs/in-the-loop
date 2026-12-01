# Proof Workflow review

Keep a writer builder’s charset and encoder in agreement

**Parent `ef5024aea7b3`.** The original JVM observation was `{"throws": "java.lang.NoSuchMethodError"}`.

**Landed revision `065ae5a56fc3`.** The original JVM observation was `{"return": "UTF-16LE"}`.

[Landed comparison](https://github.com/apache/commons-io/compare/ef5024aea7b37c8ee5044d6e74b0cf3b623c5d89...065ae5a56fc30d92caeae2d938f7cd34cc598a99) · [Submitted PR](https://github.com/apache/commons-io/pull/877) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent reports ISO_8859_1 → landed UTF_16LE.

Apply C then E.

The encoder carries its own charset. The last explicit setting should describe the writer the builder will produce.

Falsifier — The getter advertises the earlier charset after E.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — Compare the parent readback for ['1'] with the registered prediction. Expected {'return': 'ISO-8859-1'}, observed {'throws': 'java.lang.NoSuchMethodError'}. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/change-plan/receipts/35922cf6539d66df9d9caa22ac8266377e86d6e76dcdec3b24b461beddcf4e2d.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/change-plan/result.json)

- **parent** · finite original JVM · unexpected difference. {"throws": "java.lang.NoSuchMethodError"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/observations.json)
- **fix** · finite original JVM · matched. {"return": "UTF-16LE"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/observations.json)

### Variation · q2

Both report ISO_8859_1.

Reverse only the setter order to E then C.

C directly updates the builder’s charset.

Falsifier — The landed getter still reflects the superseded UTF-16LE encoder.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — Compare the parent readback for ['2'] with the registered prediction. Expected {'return': 'ISO-8859-1'}, observed {'throws': 'java.lang.NoSuchMethodError'}. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/change-plan/receipts/8dc2de67616336166c16fca9846c8710379b9af3a06e7660ecbad60bf4983147.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/change-plan/result.json)

- **parent** · finite original JVM · unexpected difference. {"throws": "java.lang.NoSuchMethodError"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/observations.json)
- **fix** · finite original JVM · matched. {"return": "ISO-8859-1"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/observations.json)

### Control · q3

Both report Charset.defaultCharset().

Set only the current platform default via setCharset, then call getCharset.

The explicit default is a fixed point of both setter implementations.

Falsifier — A different Charset or a failed setter.

Independent control — Independent expected readback: The explicit default is a fixed point of both setter implementations.

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — Compare the parent readback for ['3'] with the registered prediction. Expected {'return': 'true'}, observed {'throws': 'java.lang.NoSuchMethodError'}. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/change-plan/receipts/15aca80247348bb540415b84f7705c1efdee4b2a52e179490c352a9170899318.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/change-plan/result.json)

- **parent** · finite original JVM · unexpected difference. {"throws": "java.lang.NoSuchMethodError"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/observations.json)
- **fix** · finite original JVM · matched. {"return": "true"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/observations.json)

### Challenge · q4

Parent throws IllegalStateException for the mismatched charset/encoder before writing the character. Landed writes exactly [0xE9,0x00].

On C then E, give the builder a temporary File and call get(), write é, close and read the raw bytes.

UTF-16 little endian encodes U+00E9 in two bytes without a BOM.

Falsifier — A getter claiming UTF-16LE while the bytes use a different encoding, or a landed build failure.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — Compare the parent readback for ['4'] with the registered prediction. Expected {'return': 'IllegalStateException|0'}, observed {'throws': 'java.lang.NoSuchMethodError'}. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/change-plan/receipts/955604e61a7cf572fec2813bd7a0dfdbc99e2db01fe3806dedc67d06fc8a32b6.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/change-plan/result.json)

- **parent** · finite original JVM · unexpected difference. {"throws": "java.lang.NoSuchMethodError"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/observations.json)
- **fix** · finite original JVM · matched. {"return": "[-23, 0]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/observations.json)

### Formal obligation · general

Keep a writer builder’s charset and encoder in agreement

All supported public inputs, configurations and operation histories at this entry.

The landed tests use non-default charsets and encoders separately. The historical mismatch guard and new coordinated setters explain the order-sensitive prediction. ASCII-only or default-charset text may hide the bug.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 4 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 33.5 minutes after submission.

The change-plan attempt `20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1` first stopped at Compare the parent readback for ['1'] with the registered prediction. Expected {'return': 'ISO-8859-1'}, observed {'throws': 'java.lang.NoSuchMethodError'}. [Original receipt](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/change-plan/receipts/35922cf6539d66df9d9caa22ac8266377e86d6e76dcdec3b24b461beddcf4e2d.json)

[`20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-commons-io-877-2838e7d1/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
