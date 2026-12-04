# Proof Workflow review

Check input ownership, exception identity, cleanup order and recycler return when Jackson parser construction fails.

**Primary intent — covered.** The ten histories cover the pinned source builds on the receipt-bound JVM. A strict ownership claim spans both overloads and every first byte. Other callback histories, filesystems, production binary formats and distribution packaging require separate evidence.

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 113f6a1c10d6 (3.1.7-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree cf06300ed5de (receipt dc1073f2d691). [Setup receipt](verification/readiness/receipts/ce697eca8d954eba0fd390b84094849d19849caeb0ce3539302d57f53d97838b.json)

**Parent `0bbc66d7d41a`.** The original JVM observation was `{"return": "File(decorations=1,E[],91),Path(decorations=1,E[],91)"}`.

**Landed revision `67f2d5fea86c`.** The original JVM observation was `{"return": "File(decorations=1,E[],closed),Path(decorations=1,E[],closed)"}`.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/0bbc66d7d41a0f92f59316b4367fce3b94dca398...67f2d5fea86c02ef951f1513e29c1c579419de46) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1693) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

On the parent, File reads 91, then Path reads 91. On the landing, File throws IOException on read, then Path throws IOException on read. Each construction calls the decorator once and throws its exact E with no suppressed exceptions.

Call the File overload, then the Path overload on the same regular file. Probe each captured stream immediately after its call fails.

The first byte is ASCII [ (91). Jackson opens and owns each handle. The decorator sees the original before any parser reads it.

Falsifier — Either attempt returns a parser, changes E, calls the decorator a different number of times, or gives a different read result at the catch boundary.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/receipts/b23c539e85e911609f18ecabb935acfbda4be0b5309ddab3c2677e52eab9585b.json) · [Change plan](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "File(decorations=1,E[],91),Path(decorations=1,E[],91)"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)
- **fix** · finite original JVM · matched. {"return": "File(decorations=1,E[],closed),Path(decorations=1,E[],closed)"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)

### Variation · q2

On the parent, Path reads 91, then File reads 91. On the landing, Path throws IOException on read, then File throws IOException on read. Each attempt still observes one callback and its original E with an empty suppressed list.

Reverse only the overload order in Q1, calling Path first and File second. Keep the file, bytes, configuration, callback policy and timing of both probes fixed.

Each invocation opens its own stream at byte zero. Its ownership is determined by the argument to that invocation.

Falsifier — Any change to the per-overload outcome after reversal, a missing callback, or a result appearing in the wrong position.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/receipts/fb4e2b0e38c3c5ddc29b5d65c2c0aeba7b2df66c4980764958add3535c9f9c0b.json) · [Change plan](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "Path(decorations=1,E[],91),File(decorations=1,E[],91)"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)
- **fix** · finite original JVM · matched. {"return": "Path(decorations=1,E[],closed),File(decorations=1,E[],closed)"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)

### Control · q3

On both pins, one callback sees the supplied object, the caller catches E[] and then reads 91. The close count at the catch boundary is zero.

Pass a caller-owned, close-counting stream over the same bytes to createParser(ctx, stream). The same decorator saves it and throws E before reading.

The InputStream overload borrows its argument. No parser reaches end of input or receives a close call. The separate counter detects an erroneous close even on an in-memory stream.

Falsifier — A different callback argument or exception, an unreadable stream, a different byte, or any close before the observation.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/receipts/e0501eaddfa47efa7b524c3e2853b6e3e28aa0d57dc0b2d69692b2f40d5dbf20.json) · [Change plan](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "decorations=1,sameInput,catch(E[]),close=0,read=91"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)
- **fix** · finite original JVM · matched. {"return": "decorations=1,sameInput,catch(E[]),close=0,read=91"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)

### Control · q4

Both parsers yield START_ARRAY, VALUE_STRING carrying x, END_ARRAY, null, in order. Parser close succeeds. The initially empty pool contains one recycler afterward.

Pass the UTF-8 byte array for ["x"] to createParser(ctx, bytes) with no decorator and a fresh bounded pool of capacity one. Drain nextToken(), read getString() on the string, close the parser, then inspect the pool.

The JSON array contains exactly one string. EW-1 supplies the independent ordered-token check. The caller owns the pool and can count returned recyclers.

Falsifier — A wrong token, value or order, a close exception, or a final pooledCount() other than one.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/receipts/145a7f2f48c2bf807e0b238b58d442729720250dc6bbfd12224e8d0e600abad1.json) · [Change plan](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "pool=0,START_ARRAY,VALUE_STRING(x),END_ARRAY,null,close=ok,pool=1"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)
- **fix** · finite original JVM · matched. {"return": "pool=0,START_ARRAY,VALUE_STRING(x),END_ARRAY,null,close=ok,pool=1"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)

### Challenge · q5

Both give the sequence decorate, read, close, release, catch E. Each event occurs once. The suppressed objects on E are exactly [C, R] in that order.

Use the byte-array decorator to return a stream. Its first read throws E. Its close records the call and throws C. The recording pool throws R when the recycler is returned.

The stream was created for these bytes. The stream and pool report their own calls. Java appends each distinct secondary exception to the primary in the order supplied.

Falsifier — The catch sees another object, either callback is skipped or repeated, or callbacks or suppressed exceptions appear in a different order.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/receipts/1a0ab0bd9c2b33e63377b1e5073b459c4f032bb4cfaced6a251207565e0b3e74.json) · [Change plan](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "decorate,read,close,release,catch(E[C,R])"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)
- **fix** · finite original JVM · matched. {"return": "decorate,read,close,release,catch(E[C,R])"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)

### Challenge · q6

The parent records decorate, backend, release, catch E[]. The landing records decorate, backend, close, release, catch E[]. Close counts are zero and one respectively.

Call the inherited byte-array overload on a minimal BinaryTSFactory backend. Its byte-array decorator supplies a close-counting stream. The backend records entry with that stream and immediately throws E. Stream close and pool release succeed.

Only the decorator created a stream. The abstract binary base owns this handoff even when a format rejects its input before the first read.

Falsifier — Bypassing the stream backend, a read, a changed primary, a different close count, or a different event order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/receipts/82a6063de09da45bfb32dabeb112722a313705af8dafd14a26fbb10f0de20640.json) · [Change plan](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "decorate,backend(sameStream),release,catch(E[])"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)
- **fix** · finite original JVM · matched. {"return": "decorate,backend(sameStream),close,release,catch(E[])"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)

### Remaining defect · q7

On both pins, after one read and one close attempt the public call throws IllegalArgumentException distinct from E. E has no suppressed exceptions. This masks the original read failure.

Return an in-memory stream for the byte array as in Q5. This time both its first read and its close throw the very same E. Use a pool whose release succeeds. Inspect the throwable leaving createParser and E.getSuppressed().

The caller supplied the one exception object. Java rejects adding a throwable to its own suppressed list. Both close handlers attempt that operation.

Falsifier — The caller receives E, receives another class, finds a suppressed exception on E, or counts a different number of reads or closes.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/receipts/663f91bf0bc1117ae091122abc7f845c0511f78d42ec705b5877660538770794.json) · [Change plan](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "read=1,close=1,catch=IllegalArgumentException!=E,E[]"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)
- **fix** · finite original JVM · matched. {"return": "read=1,close=1,catch=IllegalArgumentException!=E,E[]"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)

### Remaining defect · q8

The pool goes from zero to one on the parent and stays at zero on the landing. Both calls attempt one stream close and throw IllegalArgumentException. The landing loses the recycler return that the parent performed.

Repeat Q7 independently with a fresh JsonRecyclerPools.newBoundedPool(1). Read pooledCount() before the call and after catching the exception. Use fresh stream and exception objects.

One invocation acquires a recycler from this private pool. Its size after failure observes the return independently of exception text. In the parent the outer context handler still runs when the inner stream handler throws.

Falsifier — A final count other than one on the parent or zero on the landing, a different exception class, or a different close count.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/receipts/0529e56096e8d1c56bab09cecb71b8f0b2fdb93c967b0a319b0c73ca58c267cb.json) · [Change plan](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "pool=0,close=1,catch=IllegalArgumentException,pool=1"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)
- **fix** · finite original JVM · matched. {"return": "pool=0,close=1,catch=IllegalArgumentException,pool=0"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)

### Remaining defect · q9

Both record decorate, read, close wrapper, catch E[C]. The subsequent raw.read() returns 91. A wrapper close was attempted once while the actual file handle remained readable.

On File, save the raw stream. Return a FilterInputStream over it whose first bulk read throws E without consuming a byte and whose close records one call then throws C before closing the delegate. Probe the raw stream at catch. Close the raw handle in a finally block after the probe.

Jackson opened the raw stream. Wrapper and delegate are different objects, and the caller can test each independently. Ownership of the raw handle matters even when a decorator fails during cleanup.

Falsifier — The raw read throws IOException, the wrapper closes a different number of times, or the primary or its suppressed list differs.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/receipts/098c448544ef13dab815cc7b3c2116c8957443864a35dda6f8d36d3f339f4df9.json) · [Change plan](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "decorate,read,closeWrapper,catch(E[C]),raw=91"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)
- **fix** · finite original JVM · matched. {"return": "decorate,read,closeWrapper,catch(E[C]),raw=91"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)

### Remaining defect · q10

Both record decorate, read, catch the same A. At catch the close count is zero and the pool is empty. Neither resource was released during this ordinary Java assertion failure.

Return the counting in-memory stream for the byte array. Make only its first read throw a fresh AssertionError A. Its close would succeed. Use a fresh empty bounded pool of capacity one.

The factory accepted a decorator-created stream and acquired one recycler. Resource ownership survives a failed read. The pinned cleanup guards catch RuntimeException, and AssertionError extends Error.

Falsifier — Either resource is released by the catch boundary, the call returns a parser, or the caller catches a different throwable.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/receipts/0f2ae22fb5ea6d1fcc65185d65027294845928505db7630f81b8bc60b0f7ab77.json) · [Change plan](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "decorate,read,catch(A),close=0,pool=0"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)
- **fix** · finite original JVM · matched. {"return": "decorate,read,catch(A),close=0,pool=0"} [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/observations.json)

### Formal obligation · owned-input-first-byte

For each revision, does each invocation call the decorator once, propagate its original exception with empty suppression, and leave the actual handle throwing IOException on the first read at catch?

One fresh local regular file of five bytes, with first byte 0 through 255 and remaining bytes 22 78 22 5d (hex). One stock JsonFactory call through File (0) or Path (1), with a decorator that captures and throws before reading. The 512 input pairs assume successful file preparation and caller cleanup, unwind 32 and array bound 96.

The factory opens the stream before any byte is inspected. File ownership is independent of its contents. Q3 checks the borrowed stream, and the JVM reads back byte values 0, 91 and 255 through each owned overload.

Falsifier — Any in-domain invocation returning a parser, calling the decorator other than once, delivering a different exception or suppression, or leaving the captured handle readable.

Independent control — q3

- **parent** · finite original JVM · refuted by original JVM. 6 direct predicate readbacks. Violating input(s) 0 0, 0 91, 0 255, 1 0, 1 91, 1 255. The strict checker remains open at `the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-static-method:java.nio.file.Files.createTempFile(Ljava/lang/String;Ljava/lang/String;[Ljava/nio/file/attribute/FileAttribute;)Ljava/nio/file/Path;@jdk-21.0.13 (java.nio.file.Files.createTempFile(java.lang.String, java.lang.String, java.nio.file.attribute.FileAttribute[]) at PublicCaller.closesOwnedInput:400). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised)`. [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 6 direct predicate readbacks. The strict checker remains open at `the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-static-method:java.nio.file.Files.createTempFile(Ljava/lang/String;Ljava/lang/String;[Ljava/nio/file/attribute/FileAttribute;)Ljava/nio/file/Path;@jdk-21.0.13 (java.nio.file.Files.createTempFile(java.lang.String, java.lang.String, java.nio.file.attribute.FileAttribute[]) at PublicCaller.closesOwnedInput:400). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised)`. [Evidence](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/native-fix.json)

## Preservation and coverage

Registered controls include q3, q4.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property owned-input-first-byte.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 568.3 minutes after submission.

[Change-plan attempt 20261203-223929-pr-jackson-core-1693-review-b5e939ed](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/change-plan/result.json)

[`20261203-223929-pr-jackson-core-1693-review-b5e939ed` job specification](../../../../../jobs/2026/12/03/20261203-223929-pr-jackson-core-1693-review-b5e939ed.json)

[Execution record and original classpath](runs/20261203-223929-pr-jackson-core-1693-review-b5e939ed/execution.json)

Q4 adapts the ordered byte-array drain in example 555 at 1c5d83f566f8be9c47af89f2c9adfe0b888ae833. The failure histories adapt throwable identity and suppression recording from the #1695 writer caller at e998e90c89436f0926af7357d5a12257b4ee7151. Q6 adapts the toy backend from this comparison’s landed upstream test. All caller results are measured on this comparison.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
