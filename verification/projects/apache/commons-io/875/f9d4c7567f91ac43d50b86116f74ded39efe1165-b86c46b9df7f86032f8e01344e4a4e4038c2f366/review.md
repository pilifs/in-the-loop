# Proof Workflow review

Return each mapped byte as an unsigned int distinct from EOF

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `f9d4c7567f91`.** The original JVM observation was `{"return": "[0, 127, 65408, 65535, -1]"}`.

**Landed revision `b86c46b9df7f`.** The original JVM observation was `{"return": "[0, 127, 128, 255, -1]"}`.

[Landed comparison](https://github.com/apache/commons-io/compare/f9d4c7567f91ac43d50b86116f74ded39efe1165...b86c46b9df7f86032f8e01344e4a4e4038c2f366) · [Submitted PR](https://github.com/apache/commons-io/pull/875) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent [0,127,65408,65535,−1] → landed [0,127,128,255,−1].

File bytes [0x00,0x7F,0x80,0xFF].

InputStream.read reserves −1 for EOF and returns 0…255 for data. Sign-extending −128 and −1 to short explains the parent values.

Falsifier — An oversized int, premature EOF, or wrong order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/change-plan/receipts/8f5ab415a163adbba2b1a31d9fa5b25eaf549c13936ca9ebdb0ec1a2e0348e9d.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0, 127, 65408, 65535, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 127, 128, 255, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/observations.json)

### Variation · q2

Parent [65535,65408,127,0,−1] → landed [255,128,127,0,−1].

Reverse only the bytes to [0xFF,0x80,0x7F,0x00].

The first window now contains the high-bit bytes. The public result still follows file order.

Falsifier — The old order or a sign error tied to the mapped-window boundary.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/change-plan/receipts/8db0191b89f483a6eba3b20b90891ab5b677279c9f0b816bf68e68ef2de8fe2e.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[65535, 65408, 127, 0, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/observations.json)
- **fix** · finite original JVM · matched. {"return": "[255, 128, 127, 0, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/observations.json)

### Control · q3

Both return [0,127,−1].

Use just [0x00,0x7F].

These nonnegative byte values are unchanged by widening.

Falsifier — Either pin changes an ASCII-range value or the final EOF.

Independent control — Independent expected readback: These nonnegative byte values are unchanged by widening.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/change-plan/receipts/fbb11eb578173c62f9b6140941ee56d84c67412465335c1d87609bff203b0287.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0, 127, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 127, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/observations.json)

### Challenge · q4

Both bulk outputs are [0,127,128,255]. Parent singles disagree at positions 2 and 3; landed singles agree everywhere.

Read the original file through fresh streams with readAllBytes() and with individual read() calls. Compare unsigned bulk bytes against the full ints.

Bulk byte transfer and the known on-disk fixture are independent of widening in the single-byte method.

Falsifier — A landed disagreement or corruption in the bulk path.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/change-plan/receipts/55f90c28a66ca8cb636e8e7ce12e22b9cea2a396a6a86049ebcd5f0596f17e01.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0, 127, 128, 255]|[0, 127, 65408, 65535, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0, 127, 128, 255]|[0, 127, 128, 255, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/observations.json)

### Formal obligation · general

Return each mapped byte as an unsigned int distinct from EOF

All supported public inputs, configurations and operation histories at this entry.

The seven-byte upstream regression observes high-bit bytes on both sides of a mapping boundary. Converting the single-byte result back to a Java byte before comparison discards exactly the offending high bits.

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
The first useful job result arrived 32.7 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-commons-io-875-87cc7a83/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
