# Proof Workflow review

Append repeated low-order bytes and preserve the stream position

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `274cd956de35`.** The original JVM observation was `{"return": "absent|3|[65, 65, 66]|[65, 65, 66]|[]"}`.

**Landed revision `774079888218`.** The original JVM observation was `{"return": "true|3|[65, 65, 66]|[65, 65, 66]|[]"}`.

[Landed comparison](https://github.com/apache/commons-io/compare/274cd956de35dc664a2caca200c2d73b2b37efdc...774079888218e1c4e433699a9391a6abaa74bb2d) · [Submitted PR](https://github.com/apache/commons-io/pull/868) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent lookup has NoSuchMethodException, while individual writes yield [65,65,66]. Landed returns the receiver from both calls, size 3 and bytes [65,65,66].

In order append two bytes 0x141, then one byte 0x142 via writeRepeat.

OutputStream.write(int) keeps the low eight bits. Concatenation preserves order.

Falsifier — A wrong size, byte order or receiver.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/change-plan/receipts/b63337401df8d17053fd4d2080702dc80f95e7150b36ad85ced15f85bb7c59fe.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absent|3|[65, 65, 66]|[65, 65, 66]|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|3|[65, 65, 66]|[65, 65, 66]|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/observations.json)

### Variation · q2

Parent still lacks the method and the reference gives [66,65,65]. Landed gives that array with size 3 and both calls return self.

Reverse only the order of the two append requests.

Counts and byte values stay fixed.

Falsifier — Reversal silently yields the original sequence.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/change-plan/receipts/beb67165669e37b039aab93a6c998600a54cd6038ce6bbfb7cf6b1f9ac8ed97e.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absent|3|[66, 65, 65]|[66, 65, 65]|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|3|[66, 65, 65]|[66, 65, 65]|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/observations.json)

### Control · q3

A zero-iteration reference leaves [65] on both. The landed method returns self and keeps size 1. Parent method lookup remains absent.

After writing one 65 with write(int), add zero further copies of 66.

Zero copies are the identity for append.

Falsifier — A byte is added or the earlier byte disappears.

Independent control — Independent expected readback: Zero copies are the identity for append.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/change-plan/receipts/be496b7ca3654eaa197f2c156ab4d22427df6cc38b6aa18b72db141d4fd6e2a8.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absent|1|[65]|[65]|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|1|[65]|[65]|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/observations.json)

### Challenge · q4

Individual writes on the parent and writeRepeat on the merge yield ordered reads 65,65,66,-1.

Read the original accumulated sequence through the stream's public toInputStream and consume to EOF.

The independent input stream traverses every buffer segment.

Falsifier — toByteArray looks correct but the reader truncates or changes a byte.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/change-plan/receipts/7699b8eb759757aa7c96dd16651ad3c91ed3ed63f84e54ddb85a8d0797f8180b.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "absent|3|[65, 65, 66]|[65, 65, 66]|[65, 65, 66, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|3|[65, 65, 66]|[65, 65, 66]|[65, 65, 66, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/observations.json)

### Formal obligation · general

Append repeated low-order bytes and preserve the stream position

All supported public inputs, configurations and operation histories at this entry.

ByteArrayOutputStreamTest asserts counts, return identity and a mixed write order. The tiny initial buffer adds a public readback across a buffer boundary. Method existence alone cannot catch a wrong current position.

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
The first useful job result arrived 30.1 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-commons-io-868-c8436285](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-commons-io-868-c8436285` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-commons-io-868-c8436285.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-commons-io-868-c8436285/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
