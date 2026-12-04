# Proof Workflow review

Close the underlying UTF-8 stream even when pending bytes cannot be written

## What this review found

**Changed by the merge, and registered as a defect — 2.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent exposes W and never reaches release. Landed closes the stream, invokes the recycler and is predicted to expose R with W absent from its suppressed exceptions. The parent `bed91e176ec5` returned `[write6162]|[W[]]`. The merge `05ad83b681e6` returned `[write6162, close, release]|[R[]]`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json) · candidate [`RC-7b7aa07c58`](../../../../../review-candidates.md#rc-7b7aa07c58)
- `q6` · Parent exposes W and never calls stream.close. Landed attempts the close and is predicted to expose IllegalArgumentException from self-suppression, despite the original buffered write failure. Its buffer is still released once. The parent `bed91e176ec5` returned `[write6162]|[W[]]`. The merge `05ad83b681e6` returned `[write6162, close, release]|[IllegalArgumentException[]]`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json) · candidate [`RC-90e7f11e8c`](../../../../../review-candidates.md#rc-90e7f11e8c)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `bed91e176ec5`.** The original JVM observation was `{"return": "[write6162, write6162]|[W[], W[]]"}`.

**Landed revision `05ad83b681e6`.** The original JVM observation was `{"return": "[write6162, close, release]|[W[], ok]"}`.

[Landed comparison](https://github.com/FasterXML/jackson-core/compare/bed91e176ec56a132c08bf55e8377954fdd79670...05ad83b681e60f5724c1a72094065d28a2069f74) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1695) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent throws W on both closes, records write[61,62] twice (hex), no C or release. Landed throws W then returns normally, records write[61,62], C, release in order.

Buffered a,b, stream refuses writes

The output bytes follow UTF-8. A close that unwinds must still release ownership once.

Falsifier — Missing cleanup on landed, a retried write or different first exception.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/receipts/1af1a5adfa08c6773e94525b45c2f26176303a1c0c4fa320dfaa8e6482021d40.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[write6162, write6162]|[W[], W[]]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json)
- **fix** · finite original JVM · matched. {"return": "[write6162, close, release]|[W[], ok]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json)

### Variation · q2

Each revision has its intent trace with bytes [62,61] on every attempted write.

Reverse only the input characters to b,a

Reversal changes encoding order without changing ownership or the failure.

Falsifier — Cleanup order changes or the prefix is reordered.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/receipts/77179b7dc5dc8da1c0b6c8686ba68dd24b77c6843fe54216aa50d51c75115edb.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[write6261, write6261]|[W[], W[]]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json)
- **fix** · finite original JVM · matched. {"return": "[write6261, close, release]|[W[], ok]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json)

### Control · q3

Both write [61,62] once and close once. Parent records write, release, C. Landed records write, C, release. Second close succeeds on both.

Allow writes and closes to succeed

The two implementations place the recycler callback on opposite sides of the underlying close on the success path.

Falsifier — Duplicate output, wrong callback order, or failure after successful close.

Independent control — Independent expected readback: The two implementations place the recycler callback on opposite sides of the underlying close on the success path.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/receipts/664871ea01a68dd67b15526b37476e362be1183ad4b6ed67375208bd3563b060.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[write6162, release, close]|[ok, ok]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json)
- **fix** · finite original JVM · matched. {"return": "[write6162, close, release]|[ok, ok]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json)

### Challenge · q4

Parent reports W alone and never calls C. Landed reports the original W with exactly [K] in getSuppressed(), then releases the buffer.

Make close of the underlying stream throw a distinct IOException K as well as write throwing W

Java try-with-resources preserves the primary failure and attaches the close failure in order.

Falsifier — W is replaced by K, or K vanishes or appears twice.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/receipts/f6a6e177528d2eaf04cd09484c03c77b88ce9189737db03ca219c1753d5cf7e2.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[write6162]|[W[]]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json)
- **fix** · finite original JVM · matched. {"return": "[write6162, close, release]|[W[K]]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json)

### Remaining defect · q5

Parent exposes W and never reaches release. Landed closes the stream, invokes the recycler and is predicted to expose R with W absent from its suppressed exceptions.

Retain write failure W and successful stream close. In the recording recycler throw a distinct unchecked R when releasing BYTE_WRITE_ENCODING_BUFFER.

The public recycler override runs in a plain finally. A new cleanup failure can replace the primary write failure even though try-with-resources preserves the separate stream-close failure.

Falsifier — Landed reports W as primary or retains W on R.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/receipts/fb5b8735b439a3b5578809ae0386cc0804e51db724c3f0669e784dbab248c3f3.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[write6162]|[W[]]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json)
- **fix** · finite original JVM · matched. {"return": "[write6162, close, release]|[R[]]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json)

### Remaining defect · q6

Parent exposes W and never calls stream.close. Landed attempts the close and is predicted to expose IllegalArgumentException from self-suppression, despite the original buffered write failure. Its buffer is still released once.

Let both stream.write and stream.close throw the very same IOException W. Keep the recycler successful.

The generated try-with-resources cleanup calls addSuppressed on the primary failure when close also fails. Throwable rejects adding itself. The distinct-W-and-K Challenge cannot expose this case.

Falsifier — Landed exposes W itself, or fails to release the buffer.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/receipts/a31138955d702b2ff171eff9fff302c0e05dd58218ca1b07526dfb82fade18d9.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[write6162]|[W[]]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json)
- **fix** · finite original JVM · matched. {"return": "[write6162, close, release]|[IllegalArgumentException[]]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/observations.json)

### Formal obligation · general

Close the underlying UTF-8 stream even when pending bytes cannot be written

All supported public inputs, configurations and operation histories at this entry.

UTF8WriterTest checks checked and unchecked write failures, buffer release and a harmless second close. The suppressed-exception identity check and complete callback order are predictions. Merely checking that close throws misses resource ownership.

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
The first useful job result arrived 81.6 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91.json)

## Setup limitation

Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

- [First setup stop and release matches](setup-stop.json)
- [fetch absent](../../../../../results/2026/12/01/20261201-102337-resolve-7eb2de810b59-jackson-core-1695-f/result.json)

The supplemental build uses the same revision pair as the [original input lock](../../../../../setups/java-pr-project-depth/input-lock.json). [Original setup record](../../../../../setups/java-pr-project-depth/setup-record.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-jackson-core-1695-8f0d8e91/execution.json)

Complete classpath build from this exact Jackson Core revision, its original resources and version template, and the FastDoubleParser 2.0.1 dependency named in its own POM. The original setup stop and its receipts are retained below. Every executed product class in this deployment is compiled from the pinned project sources.

[Job states, qualified conclusions and reproduction details](review.json)
