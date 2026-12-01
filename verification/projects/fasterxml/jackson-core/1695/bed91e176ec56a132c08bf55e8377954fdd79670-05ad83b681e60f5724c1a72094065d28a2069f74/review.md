# Proof Workflow review

Close the underlying UTF-8 stream even when pending bytes cannot be written

**Parent `bed91e176ec5`.** Open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

**Landed revision `05ad83b681e6`.** Open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

[Landed comparison](https://github.com/FasterXML/jackson-core/compare/bed91e176ec56a132c08bf55e8377954fdd79670...05ad83b681e60f5724c1a72094065d28a2069f74) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1695) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/java-pr-project-depth/setup-record.json)

## Caller claims

### Intent · q1

Parent throws W on both closes, records write[61,62] twice (hex), no C or release. Landed throws W then returns normally, records write[61,62], C, release in order.

Buffered a,b, stream refuses writes

The output bytes follow UTF-8. A close that unwinds must still release ownership once.

Falsifier — Missing cleanup on landed, a retried write or different first exception.

Independent control — q3

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Variation · q2

Each revision has its intent trace with bytes [62,61] on every attempted write.

Reverse only the input characters to b,a

Reversal changes encoding order without changing ownership or the failure.

Falsifier — Cleanup order changes or the prefix is reordered.

Independent control — q3

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Control · q3

Both write [61,62] once and close once. Parent records write, release, C. Landed records write, C, release. Second close succeeds on both.

Allow writes and closes to succeed

The two implementations place the recycler callback on opposite sides of the underlying close on the success path.

Falsifier — Duplicate output, wrong callback order, or failure after successful close.

Independent control — Independent expected readback: The two implementations place the recycler callback on opposite sides of the underlying close on the success path.

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Challenge · q4

Parent reports W alone and never calls C. Landed reports the original W with exactly [K] in getSuppressed(), then releases the buffer.

Make close of the underlying stream throw a distinct IOException K as well as write throwing W

Java try-with-resources preserves the primary failure and attaches the close failure in order.

Falsifier — W is replaced by K, or K vanishes or appears twice.

Independent control — q3

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Remaining defect · q5

Parent exposes W and never reaches release. Landed closes the stream, invokes the recycler and is predicted to expose R with W absent from its suppressed exceptions.

Retain write failure W and successful stream close. In the recording recycler throw a distinct unchecked R when releasing BYTE_WRITE_ENCODING_BUFFER.

The public recycler override runs in a plain finally. A new cleanup failure can replace the primary write failure even though try-with-resources preserves the separate stream-close failure.

Falsifier — Landed reports W as primary or retains W on R.

Independent control — q3

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Remaining defect · q6

Parent exposes W and never calls stream.close. Landed attempts the close and is predicted to expose IllegalArgumentException from self-suppression, despite the original buffered write failure. Its buffer is still released once.

Let both stream.write and stream.close throw the very same IOException W. Keep the recycler successful.

The generated try-with-resources cleanup calls addSuppressed on the primary failure when close also fails. Throwable rejects adding itself. The distinct-W-and-K Challenge cannot expose this case.

Falsifier — Landed exposes W itself, or fails to release the buffer.

Independent control — q3

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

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

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

Resolve the original tools.jackson:jackson-base:3.1.7-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

- [First setup stop and release matches](setup-stop.json)
- [fetch absent](../../../../../results/2026/12/01/20261201-102337-resolve-7eb2de810b59-jackson-core-1695-f/result.json)

Complete classpath build from this exact Jackson Core revision, its original resources and version template, and the FastDoubleParser 2.0.1 dependency named in its own POM. The original setup stop and its receipts are retained below. Every executed product class in this deployment is compiled from the pinned project sources.

[Job states, qualified conclusions and reproduction details](review.json)
