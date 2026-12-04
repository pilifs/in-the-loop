# Proof Workflow review

Preserve eight-byte FarmHash fingerprints at the end of a slice

**Primary intent — the property holds on the parent and on the merge.**

**Parent `616f95b51edc`.** The original JVM observation was `{"return": "f3d2cee53d149ec9|f3d2cee53d149ec9"}`.

**Landed revision `369c3f82fa11`.** The original JVM observation was `{"return": "f3d2cee53d149ec9|f3d2cee53d149ec9"}`.

[Landed comparison](https://github.com/google/guava/compare/616f95b51edc6814c33d2d9e465049bd605f9327...369c3f82fa110b7bd70470bfc495dab005d05ce8) · [Submitted PR](https://github.com/google/guava/pull/8922) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both return `f3d2cee53d149ec9`, the hash of the scalar word `0807060504030201` (hex).

Payload 01 02 03 04 05 06 07 08 after the sentinel

Eight bytes fit exactly. The scalar and slice encode the same value. The independent unsigned arithmetic gives the stated fingerprint.

Falsifier — Rejection at the last valid start, or a different bit pattern.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/receipts/1402faa0be5e5ff643edb8cc9681e121184d162e2c2f65f65b453b7f8d6dc5e1.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "f3d2cee53d149ec9|f3d2cee53d149ec9"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/observations.json)
- **fix** · finite original JVM · matched. {"return": "f3d2cee53d149ec9|f3d2cee53d149ec9"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/observations.json)

### Variation · q2

Both return `2493b47cc124f01c`, matching the scalar word `0102030405060708`.

Reverse only the eight payload bytes to 08 07 06 05 04 03 02 01

The byte order reverses the scalar word. The start, length and sentinel stay fixed.

Falsifier — The old fingerprint survives the reversal or either public entry disagrees.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/receipts/c43c54c07b3bacbbe6c03fd51ac5f10efdd63522e32f4e8df9180b7846bda960.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2493b47cc124f01c|2493b47cc124f01c"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/observations.json)
- **fix** · finite original JVM · matched. {"return": "2493b47cc124f01c|2493b47cc124f01c"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/observations.json)

### Control · q3

Both return the signed long 8581389452482819506.

Hash the four UTF-8 bytes of `test`

The pinned simple-vector test supplies this literal. A four-byte input takes the shorter path.

Falsifier — Either fingerprint differs from the published test vector.

Independent control — Independent expected readback: The pinned simple-vector test supplies this literal. A four-byte input takes the shorter path.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/receipts/ce33fc2c5d167b65b90341b75f7f593ef2c1a530ddc194f8ff0d160f5c9b7daf.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "8581389452482819506"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/observations.json)
- **fix** · finite original JVM · matched. {"return": "8581389452482819506"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/observations.json)

### Challenge · q4

Both return the intent fingerprint and leave position and limit at 9. The sentinel is still 99 at absolute index 0.

Wrap the original nine-byte array in a heap ByteBuffer, set position 1 and limit 9, and pass it to `hashBytes(buffer)`

Only the remaining eight bytes are consumed. The returned hash and public cursor jointly check offset handling.

Falsifier — A correct hash with position 1, consumption of the sentinel, or a different hash.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/receipts/763f28fa0756381a53b2bb3301ead10cef5ad3e410126e368b82117e6a15f826.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "f3d2cee53d149ec9|9|9|99"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/observations.json)
- **fix** · finite original JVM · matched. {"return": "f3d2cee53d149ec9|9|9|99"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/observations.json)

### Formal obligation · general

Preserve eight-byte FarmHash fingerprints at the end of a slice

All supported public inputs, configurations and operation histories at this entry.

The PR describes tests of invalid offsets. The submitted and landed inventories contain just the two implementation files, with no test delta. The word constants above are authoring-time arithmetic, not runtime results. These public observations establish valid-input compatibility. A matching digest alone cannot establish which private backend ran or safety for callers outside the API contract.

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
The first useful job result arrived 22.9 minutes after submission.

[Change-plan attempt 20261201-180000-java-pr-intake-2026-guava-8922-ca77531d](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/change-plan/result.json)

[`20261201-180000-java-pr-intake-2026-guava-8922-ca77531d` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d.json)

[Execution record and original classpath](runs/20261201-180000-java-pr-intake-2026-guava-8922-ca77531d/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
