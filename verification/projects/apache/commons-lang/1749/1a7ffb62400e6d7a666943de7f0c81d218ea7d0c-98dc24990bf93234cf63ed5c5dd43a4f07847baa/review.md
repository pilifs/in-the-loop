# Proof Workflow review

Reading a bit field that includes the sign bit should return its unsigned field value where the return type can represent it.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `1a7ffb62400e`.** The original JVM returned `{"return": "-1"}`.

**Landed revision `98dc24990bf9`.** The original JVM returned `{"return": "255"}`.

[Landed comparison](https://github.com/apache/commons-lang/compare/1a7ffb62400e6d7a666943de7f0c81d218ea7d0c...98dc24990bf93234cf63ed5c5dd43a4f07847baa) · [Submitted PR](https://github.com/apache/commons-lang/pull/1749) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, `-1`. After, `255`.

Use holder `0xFF123456`.

The selected bit string is eight ones. Its magnitude is 255 independent of the other 24 bits.

Falsifier — Either answer differs from its predicted value.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777/change-plan/receipts/22e6ed68dd6cc857ff9eb78837f6788f063c3d9a7e852c3a17ff31d8ecfc3048.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777/observations.json)
- **fix** · finite original JVM · matched. {"return": "255"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777/observations.json)

### Variation · q2

Both return `127`.

Change only the holder’s top bit from 1 to 0 (`0x7F123456`).

The seven surviving ones give 127, and the sign bit is clear.

Falsifier — Either returns a negative result or any value other than 127.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-94749bad/change-plan/receipts/3d6ae1955371de542f28254927ab2a88b729d4aea80797a06e4ee92cee3551ad.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-94749bad/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "127"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777/observations.json)
- **fix** · finite original JVM · matched. {"return": "127"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777/observations.json)

### Control · q3

Both return `255L`.

Use the corresponding positive `long` holder `0xFF123456L` with the original int-mask receiver.

The int-mask constructor zero-extends the mask to `long`. The selected field is below bit 63.

Falsifier — The long overload disagrees with the unsigned octet value.

Independent control — Independent expected readback: The int-mask constructor zero-extends the mask to `long`. The selected field is below bit 63.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-94749bad/change-plan/receipts/f895dc5356da139ef6120fd5e62a51a694c65e6bba435d25cadbb296bfc561fd.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-94749bad/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "255"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777/observations.json)
- **fix** · finite original JVM · matched. {"return": "255"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777/observations.json)

### Challenge · q4

Both produce holder `0xF000000000001234L`. The parent reads `-1L`. The merge reads `15L`.

With `new BitField(0xF000000000000000L)`, write `15L` using `setValue(0x1234L,15L)`, then read `getValue(long)`.

Packing four ones cannot change the low bits. Extracting the selected nibble should undo the write.

Falsifier — A changed low suffix, a different packed holder, or an incorrect signed/unsigned readback.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-94749bad/change-plan/receipts/6ae010d966ff91e0bba72ae3e14a6f464d146e40564da6d9be83ace71889c2a5.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-94749bad/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "f000000000001234,-1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777/observations.json)
- **fix** · finite original JVM · matched. {"return": "f000000000001234,15"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777/observations.json)

### Formal obligation · general

Reading a bit field that includes the sign bit should return its unsigned field value where the return type can represent it.

All supported inputs and caller histories at this public entry on the two pinned revisions.

`BitFieldTest.testGetValueTopBit` supplies both holder widths and a setter round trip. Comparing only `getRawValue` never executes the shift responsible for sign extension. All predicted outputs are bit arithmetic, not measurements.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

3 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.2 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/change-plan/receipts/47fb928e7197aac8adf5fa41b6db5231f0f17fb6eebb3298d1c78d7465c35bd5.json)

[`20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80.json)

The change-plan attempt `20261201-074000-java-pr-fast-follow-commons-lang-1749-94749bad` first stopped at the JVM did not load the declared caller from the bound entry provider: PublicCaller, expected /tmp/fast-follow-job-5h05bza5/client.jar, observed [], load records ['[0.114s][info   ][class,load ] PublicCaller source: file:/tmp/fast-follow-job-5h05bza5/client.jar']. [Original receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-94749bad/change-plan/receipts/4f8edbeeb8afd4ab3a53a7ea31e2e92f8515582e17b03c10d884c95fb424dee2.json)

[`20261201-074000-java-pr-fast-follow-commons-lang-1749-94749bad` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-lang-1749-94749bad.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-a7b22777/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
