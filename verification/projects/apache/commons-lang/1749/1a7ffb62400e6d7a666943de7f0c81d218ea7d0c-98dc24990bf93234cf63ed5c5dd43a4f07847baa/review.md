# Proof Workflow review

Reading a bit field that includes the sign bit should return its unsigned field value where the return type can represent it.

**Parent.** The original JVM returned `{"return": "-1"}`.

**Submitted revision.** The original JVM returned `{"return": "255"}`.

[Landed comparison](https://github.com/apache/commons-lang/compare/1a7ffb62400e6d7a666943de7f0c81d218ea7d0c...98dc24990bf93234cf63ed5c5dd43a4f07847baa) · [Submitted PR](https://github.com/apache/commons-lang/pull/1749) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Before, `-1`. After, `255`.

Use holder `0xFF123456`.

The selected bit string is eight ones. Its magnitude is 255 independent of the other 24 bits.

Falsifier — Either answer differs from its predicted value.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — the JVM did not load the declared caller from the bound entry provider. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/change-plan/receipts/47fb928e7197aac8adf5fa41b6db5231f0f17fb6eebb3298d1c78d7465c35bd5.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/observations.json)
- **fix** · finite original JVM · matched. {"return": "255"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/observations.json)

### Variation · q2

Both return `127`.

Change only the holder’s top bit from 1 to 0 (`0x7F123456`).

The seven surviving ones give 127, and the sign bit is clear.

Falsifier — Either returns a negative result or any value other than 127.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — the JVM did not load the declared caller from the bound entry provider. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/change-plan/receipts/1c666327d57de11fd7acb266328201e75f4d2ee2b6bc366cb3a76e7958420826.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "127"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/observations.json)
- **fix** · finite original JVM · matched. {"return": "127"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/observations.json)

### Control · q3

Both return `255L`.

Use the corresponding positive `long` holder `0xFF123456L` with the original int-mask receiver.

The int-mask constructor zero-extends the mask to `long`. The selected field is below bit 63.

Falsifier — The long overload disagrees with the unsigned octet value.

Independent control — Independent expected readback: The int-mask constructor zero-extends the mask to `long`. The selected field is below bit 63.

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — the JVM did not load the declared caller from the bound entry provider. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/change-plan/receipts/1e0a4e19d1a2024507099441b3d85f3a729d7ba96d670153af74a3e728026aa0.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "255"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/observations.json)
- **fix** · finite original JVM · matched. {"return": "255"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/observations.json)

### Challenge · q4

Both produce holder `0xF000000000001234L`. The parent reads `-1L`. The merge reads `15L`.

With `new BitField(0xF000000000000000L)`, write `15L` using `setValue(0x1234L,15L)`, then read `getValue(long)`.

Packing four ones cannot change the low bits. Extracting the selected nibble should undo the write.

Falsifier — A changed low suffix, a different packed holder, or an incorrect signed/unsigned readback.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — the JVM did not load the declared caller from the bound entry provider. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/change-plan/receipts/bb8a25d1ea19fd7da566f7b84adbd1d3d6789726b6e61ac00787c6d3d4904d71.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "f000000000001234,-1"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/observations.json)
- **fix** · finite original JVM · matched. {"return": "f000000000001234,15"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/observations.json)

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

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.2 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/change-plan/receipts/47fb928e7197aac8adf5fa41b6db5231f0f17fb6eebb3298d1c78d7465c35bd5.json)

[`20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-lang-1749-b09f7f80/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
