# Proof Workflow review

Report a trailing UTF-16 encoding error at the read boundary

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent stays at −1. With the ordinary OpenJDK heap ByteBuffer implementation, landed is predicted to return 65 a second time after the exception, although no input remains. The parent `1902a0836dd3` returned `65|-1|-1`. The merge `a49c6036ee0e` returned `65|MalformedInputException|65`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/observations.json) · candidate [`RC-57982523fb`](../../../../../review-candidates.md#rc-57982523fb)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `1902a0836dd3`.** The original JVM observation was `{"return": "65|-1"}`.

**Landed revision `a49c6036ee0e`.** The original JVM observation was `{"return": "65|MalformedInputException"}`.

[Landed comparison](https://github.com/apache/commons-io/compare/1902a0836dd358e95aab9c043c58b42572e65153...a49c6036ee0eff901238c117712d860ede36df60) · [Submitted PR](https://github.com/apache/commons-io/pull/874) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent returns 65 then −1. Landed returns 65 then throws MalformedInputException (a CharacterCodingException).

A then U+D800, single-byte reads

A encodes as 0x41. The unfinished surrogate becomes malformed when the reader reaches EOF. IO-780 describes a discarded encoder result.

Falsifier — A missing prefix byte, normal EOF on landed, or an error before 65.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/change-plan/receipts/15d2a521757ac56403e447d2d13cf5e83fe92c534f97f2e45a7e9006b3f787bf.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "65|-1"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/observations.json)
- **fix** · finite original JVM · matched. {"return": "65|MalformedInputException"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/observations.json)

### Variation · q2

Both throw MalformedInputException on the first read.

Reverse only the order of the two code units

The non-low-surrogate following the high surrogate establishes the error before flush.

Falsifier — Either returns a byte or EOF.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/change-plan/receipts/4e9749ed56ee4f3ae3eaad39a7886ade1f6fc20658235532ac3813a1ae438115.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "MalformedInputException"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/observations.json)
- **fix** · finite original JVM · matched. {"return": "MalformedInputException"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/observations.json)

### Control · q3

Both return F0 90 80 80 in that order, then −1.

Use the valid pair U+D800 U+DC00

The pair is U+10000 under UTF-16 and has that four-byte UTF-8 encoding.

Falsifier — A replacement byte, exception, or different length.

Independent control — Independent expected readback: The pair is U+10000 under UTF-16 and has that four-byte UTF-8 encoding.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/change-plan/receipts/c081b4b358f0ebd38dc20d2e9647108ff5042e56f768672e01309edcf4e950a1.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "240|144|128|128|-1"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/observations.json)
- **fix** · finite original JVM · matched. {"return": "240|144|128|128|-1"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/observations.json)

### Challenge · q4

Both first return 1 with [7,65,7]. The second read returns −1 on the parent and throws on landed. The sentinels remain 7.

Keep the intent input. Use read(byte[],1,1) into a three-byte array initially [7,7,7], twice

Reading a one-byte slice observes the same stream through the offset/count API and isolates the prefix from the next fill.

Falsifier — The slice or its neighbors disagree, or the landed bulk read silently ends.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/change-plan/receipts/209fc118f209123f9f2c667f5ea79bace73265820b436b714f360f8f00bd5086.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1|[7, 65, 7]|-1|[7, 65, 7]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/observations.json)
- **fix** · finite original JVM · matched. {"return": "1|[7, 65, 7]|MalformedInputException|[7, 65, 7]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/observations.json)

### Remaining defect · q5

Parent stays at −1. With the ordinary OpenJDK heap ByteBuffer implementation, landed is predicted to return 65 a second time after the exception, although no input remains.

After the intent's terminal outcome call read() once more on the same receiver

The failed fill throws after compact() and before flip(). OpenJDK's heap compact with zero remaining does not overwrite index zero. ByteBuffer does not specify that unused storage, and the reader does not promise recovery after an encoding error.

Falsifier — Landed throws again or returns EOF without repeating the byte.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/change-plan/receipts/99dda67262db2a1a7348c66d491fbfbf2de65a080e47ef7dc12a6a19026f45f7.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "65|-1|-1"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/observations.json)
- **fix** · finite original JVM · matched. {"return": "65|MalformedInputException|65"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/observations.json)

### Formal obligation · general

Report a trailing UTF-16 encoding error at the read boundary

All supported public inputs, configurations and operation histories at this entry.

The PR reports silent EOF for a lone high surrogate. The landed test checks the exception through the constructor, builder and bulk read. It does not check delivery of the preceding valid byte or the post-error cursor. Those histories are predictions.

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
The first useful job result arrived 30.4 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-commons-io-874-2cd5deaf/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
