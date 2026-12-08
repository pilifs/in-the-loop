# Proof Workflow review

From a 4096-byte cache, does every two-caller sequentially consistent execution on the landing give each encoder enough zero bytes and retain the larger capacity?

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-hadoop-8518-a4632fba7da9-brief`), 2026-12-08T21:31:19Z: Registers the schedule questions of this reassessment before any job: route.scheduleCover pins schedule-cover.json, which names three case-owned scenario classes by digest, with the package-local class they call the helper through, their allowed observations and each side's prediction, as the plan's claims already state them. T4.7 (LargerCacheKeptByTwoRequests, 8194 and 4097 bytes with no gate): parent refuted, landing established. T4.13 (SmallerOwnerLeavesLargerCache, the 4097-byte caller owns the class monitor around its call): established on both. T4.14 (EqualRequestsGetEqualArrays, 4097 bytes twice): established on both. The file also registers which observations each exploration is predicted to reach, the two kinds of parent witness of T4.7 (a shrunk cache with a full return, and a short return to the larger caller), the store check and T4.13's monitor-order check that the job step reads from the run records, one directed history for T4.13, and three controls of T4.7's evidence (swapped labels, a dropped order, a repairing read). The route's asset and the fixture's expectedSource become this assessment's own public/ folder, which holds byte-for-byte copies of the first review's caller, question file and runtime manifest beside the scenarios and the job step. scheduleCoverage gains the scenarios, what was shaped in them, and what the checks and controls record. Why: Round 2 asks what the schedule explorer, as landed, establishes on the card's property, registered before its job. The claims, their allowed observations and each side's verdict prediction are unchanged from the plan as generated; this revision binds them to the scenario sources that will run. The brief asks that return minima, every capacity store and the final field be checked separately, that a shrink witness be told from a short-return witness, that T4.13 show a contended smaller-first history, and that swapping the actor labels, dropping an enabled actor or measuring capacity after a repairing call be shown to invalidate the evidence: the registered checks and controls are those, each with what it is predicted to give, and none of them decides a row. The first review's folder is sealed, so the files this job reads and the scenarios and step it adds live under the assessment, and the asset names them there. No prediction of the eleven caller histories changes. Capped probes of each scenario on the setup's cached archives preceded this revision to see that the scenarios run under the controller; they are not evidence, and they changed no prediction the plan already held. Changes: check, observation. [Record](plan-revisions/1.json)

**Parent `fad73328b212`.** The original JVM observation was `{"return": "8194,4097,4097|initial=4096|gate=waiter-blocked"}`.

**Landed revision `e33eb713c842`.** The original JVM observation was `{"return": "8194,8194,8194|initial=4096|gate=waiter-blocked"}`.

[Landed comparison](https://github.com/apache/hadoop/compare/fad73328b212c4b64e0bcc0bb85bc069c2282160...e33eb713c842cd399140b6e9e9c935228f8ad194) · [Submitted PR](https://github.com/apache/hadoop/pull/8518) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · T4.1

The parent loses the larger capacity. The fix keeps the larger array available to both callers.

Finite order L then S. L and S call getEmptyChunk with their respective lengths. Preserve both returned references and read the quiescent field.

A zero array of length 8194 meets either request. The returned waiter array can be checked separately from the quiescent field.

Falsifier — On a matched history any different owner or waiter length or final field length. The observed string ends with the cache's length read before the history (initial=4096) and the gate event that was seen: gate=waiter-blocked says the waiter was BLOCKED on the class object of CoderUtil, owned by the owner's thread, with CoderUtil.getEmptyChunk as its top frame, before the owner made its call. A waiter blocked elsewhere, or not seen blocked, gives unobserved(...) and cannot establish the row.

Independent control — T4.3

- **parent** · finite original JVM · matched. {"return": "8194,4097,4097|initial=4096|gate=waiter-blocked"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "8194,8194,8194|initial=4096|gate=waiter-blocked"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)

### Variation · T4.2

Both revisions return 4097 to S then 8194 to L and retain 8194.

Repeat T4.1 changing only monitor order. S owns it and L waits. Actors retain their requests and the observation is still in return order.

A 4097-byte allocation cannot cover 8194. With the smaller caller finished first, the last allocation has to cover the larger request.

Falsifier — Any wrong return length in the matched S-then-L order or another final capacity. The observed string ends with the cache's length read before the history (initial=4096) and the gate event that was seen: gate=waiter-blocked says the waiter was BLOCKED on the class object of CoderUtil, owned by the owner's thread, with CoderUtil.getEmptyChunk as its top frame, before the owner made its call. A waiter blocked elsewhere, or not seen blocked, gives unobserved(...) and cannot establish the row.

Independent control — T4.3

- **parent** · finite original JVM · matched. {"return": "4097,8194,8194|initial=4096|gate=waiter-blocked"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "4097,8194,8194|initial=4096|gate=waiter-blocked"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)

### Control · T4.3

Both revisions return 4097 to each caller and leave a 4097-byte array.

The same ordered helper calls and passive field read, with both requests 4097.

Either equal-sized request supplies the same sufficient length, irrespective of array identity.

Falsifier — Either call throws, either reference has another length or the final length differs. The observed string ends with the cache's length read before the history (initial=4096) and the gate event that was seen: gate=waiter-blocked says the waiter was BLOCKED on the class object of CoderUtil, owned by the owner's thread, with CoderUtil.getEmptyChunk as its top frame, before the owner made its call. A waiter blocked elsewhere, or not seen blocked, gives unobserved(...) and cannot establish the row.

Independent control — T4.3

- **parent** · finite original JVM · matched. {"return": "4097,4097,4097|initial=4096|gate=waiter-blocked"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "4097,4097,4097|initial=4096|gate=waiter-blocked"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)

### Control · T4.4

Both revisions return normally and the entire parity output is zero at both lengths.

Call encode(byte[][], byte[][]) in the parity fixture, first n=8194 then n=4097 after the first call returns.

A linear code maps the zero data vector to zero. The initial output fill is nonzero.

Falsifier — A thrown exception or any nonzero byte on either call.

Independent control — T4.4

- **parent** · finite original JVM · matched. {"return": "8194:all-zero,4097:all-zero"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "8194:all-zero,4097:all-zero"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)

### Challenge · T4.5

Both inputs end at their limits. The output position stays 1 and its limit stays n+1. Read 17, n zeros, then 34 from the destination array.

Use T4.4's public parity fixture at both lengths in the same serial order. Use heap ByteBuffers over arrays of n+2, position 1, limit n+1. The first and last output bytes are 17 and 34. Call encode(ByteBuffer[], ByteBuffer[]).

The codeword is invariant under a shift in the backing array. Guard bytes independently bound the cleared region. The public call consumes the inputs and leaves readable parity.

Falsifier — Wrong guards, position, limit, any incorrect parity byte, premature return or exception at either length.

Independent control — T4.4

- **parent** · finite original JVM · matched. {"return": "8194:inputs=8195,8195;output=1..8195;guards=17,34;all-zero|4097:inputs=4098,4098;output=1..4098;guards=17,34;all-zero"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "8194:inputs=8195,8195;output=1..8195;guards=17,34;all-zero|4097:inputs=4098,4098;output=1..4098;guards=17,34;all-zero"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)

### Upstream positive control · T4.6

The assertion on the waiting caller's array fails on the parent. The test passes on the fix.

The pinned landed TestCoderUtil.testGetEmptyChunkDoesNotShrinkWhenCacheGrowsConcurrently on the fix and transplanted unchanged onto the original parent, after its normal before-each reset. The caller compiles the landed test from the pinned blob d47bb802aefd, unchanged, against each pin, calls its before-each method resetEmptyChunk() and then the test method in the observation JVM, and reports "passed" or the test's own line at which it failed with the failure's type and message.

Its Future returns the array actually received by the waiting caller before a final large call that can change shared capacity.

Falsifier — A completed trial gives the opposite predicate on either pin. A failure at a different assertion or a timeout cannot confirm the row.

Independent control — T4.3

- **parent** · finite original JVM · matched. {"return": "failed at TestCoderUtil.java:103: org.opentest4j.AssertionFailedError: concurrent caller should return the larger chunk already cached ==> expected: <true> but was: <false>"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "passed"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)

### Formal obligation · T4.7

The parent admits a shrinking history and can return a short array to L. Assess the return separately from final capacity. All complete fixed-side histories give each actor at least its requested length and finish with capacity 8194. Capacity is nondecreasing on the fix.

All enabled sequentially consistent histories of the original getEmptyChunk(int) for two already-running actors from the registered initial state. One call each. Evaluate lengths by actor, every cache store and the final field after both calls. No outer test gate.

The two minimum lengths derive from the independent callers' copy lengths. The final maximum follows from grow-only storage. Validate both return references and the final field independently.

Falsifier — A legal fixed-side short return, decreasing store or wrong final capacity. Complete parent coverage excluding shrinkage or excluding a short return would refute that part of the parent prediction. Missing edges or unqualified semantics leave the relevant proof open.

Independent control — T4.3

- **parent** · schedule counterexample · matched. A schedule of 2 actor(s) of `LargerCacheKeptByTwoRequests` under sequential consistency: 85 run(s), 1903 transitions, 3915 instructions of the original classes ends in `8194,4097,4097` (complete), outside the allowed observations. The explorer found it and ran it a second time on the original classes (23 transitions, run 1). Predicted: refuted. Original archive SHA-256 `0c8fd3cf49d4b74f7c639be41fae0b93658206fb8269c48e3e50edd9fbef1cda`, `1f2e69b9256ac238351c20427a79df19e7e6bce8d8a0aa06346b883edca18e3f`, `1acae33bd33900e907c603e290209c22e7d287f2d181a9ec94cacb7545271947`. [Exploration receipt](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.7/parent/receipt.json) [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.7/parent/receipt.json)
- **fix** · schedule cover · matched. Every schedule of 2 actor(s) of `LargerCacheKeptByTwoRequests` under sequential consistency: 31 run(s), 666 transitions, 1914 instructions of the original classes ends in an allowed observation (`8194,8194,8194`, `8194,4097,8194`). Predicted: established. Original archive SHA-256 `b77fdac45ff96e4c79cfa06e7b89e0999ac138aaf3d8a6ae57991f13a24ce1bc`, `da0c69ffc3b556f81bef1b5166f07aafbab7cdec9bc40f54dd94a199e9358442`, `971526bc8dc81d64a7bcbda2e59dbd7ac3483147badad89ebb92b63a6ec4148d`. [Exploration receipt](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.7/fix/receipt.json) [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.7/fix/receipt.json)

### Caller consequence · T4.8

For this trial the parent permits correct parity at both lengths, or a cache-related bounds exception for L while S succeeds. On the fix both calls should complete with all-zero parity.

One finite original-JVM trial. Two already-running actors issue T4.4’s byte-array calls on distinct encoders and disjoint caller buffers sharing the same initialized CoderUtil class. Allow the calls to overlap. Record actual event order, each outcome and every parity byte of each normal return.

The Java encoder copies the requested number of zero bytes from the array whose length is checked by T4.7, then accumulates a zero codeword. A normal return permits independent readback of the caller-owned output.

Falsifier — Any other outcome, including a bounds exception on the fix or incorrect parity on any normal return. A parent exception at another frame or of another type cannot confirm the predicted exception. The observed string gives L's and S's outcomes, the four call and end events in clock order, the initial and final capacity, and two counts over the two outcomes: normal returns whose parity is not all zero, and exceptions that are not an ArrayIndexOutOfBoundsException whose Hadoop frames are CoderUtil.resetBuffer, CoderUtil.resetOutputBuffers, RSRawEncoder.doEncode, RawErasureEncoder.encode. The parent's registered fragments hold for both permitted outcomes and for no other; the event order and the parent's final capacity are recorded and not predicted.

Independent control — T4.4

- **parent** · finite original JVM · matched. {"return": "L=8194:all-zero|S=4097:all-zero|events=[L.call,S.call,S.return,L.return]|initial=4096|final=8194|nonzero-parity-returns=0|throws-outside-output-reset=0"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "L=8194:all-zero|S=4097:all-zero|events=[L.call,S.call,S.return,L.return]|initial=4096|final=8194|nonzero-parity-returns=0|throws-outside-output-reset=0"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)

### Short-return witness · T4.9

When the smaller caller's whole call runs after the larger caller has left the class monitor and before it returns, the parent hands the larger caller a 4097-byte array, fewer bytes than it asked for, and ends at capacity 4097. The landing hands both callers the 8194-byte array and keeps it.

Same class, sizes and L-then-S growth order as T4.1. Reverse the order of the resumed S call and L's return-reference evaluation after releasing the monitor. S returns before that evaluation. Observe L, S and final capacity in actor order.

The parent's return after the monitor reads the static field again, so it returns whatever array the field holds at that instant, and S's store of a 4097-byte array falls between L's store and that read. The landing returns the local it checked or allocated under the monitor, and S's recheck finds the 8194-byte array sufficient. The length read through the debugger while L is held and the quiescent field read are independent of the two returned references.

Falsifier — With the gate seen, any other L or S length, held length or final capacity on either pin. The observed string ends with gate=L-held-before-return, which says all of the schedule's steps were seen at the registered indexes. A schedule not seen that way gives unobserved(...) and cannot establish the row.

Independent control — T4.3

- **parent** · finite original JVM · matched. {"return": "L=4097,S=4097,final=4097|initial=4096|while-L-held=4097|gate=L-held-before-return"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "L=8194,S=8194,final=8194|initial=4096|while-L-held=8194|gate=L-held-before-return"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)

### Caller consequence · T4.10

Under that schedule the parent's encode of the 8194-byte stripe throws ArrayIndexOutOfBoundsException from the output reset (CoderUtil.resetBuffer, reached from RSRawEncoder.doEncode) and leaves the caller's parity output unwritten, while the 4097-byte stripe returns zero parity. On the landing both encodes return zero parity.

T4.4's two public byte-array encodes on distinct encoders and disjoint arrays, L with 8194-byte and S with 4097-byte zero stripes and parity prefilled with 90, one call each from the initial 4096-byte array, under the schedule of T4.9. Run the history in a second JVM on the same ordered class path and hold its threads through the JDK's debugger interface, the bytecode unchanged. S is held at index 0 until L stands at index 17 owning the class monitor. S is let go and is seen waiting for that monitor in getEmptyChunk: the debugger gives its status as waiting for a monitor and the monitor it contends for as CoderUtil's class object, which L owns (HotSpot reports a thread waiting at the monitorenter of index 16 at the next index, 17). L is let go and is held at the first instruction of its return. S's thread ends while L stands there, and the cache's length is read through the debugger. L is let go. The places are bytecode indexes of the original getEmptyChunk(I)[B: 0 is the entry, 16 the method's one monitorenter, on CoderUtil.class, 17 the first instruction inside the monitor (line 50 on the parent, line 56 on the landing), and the first instruction of the return after the monitor is index 33 on the parent (line 53, a second read of the static field) and index 45 on the landing (line 63, a load of the local). Read each caller's outcome: every parity byte in index order on a normal return, or the exception's type, its Hadoop frames innermost first, its message and whether the output was written. Then read the quiescent field.

The output reset copies as many zero bytes as the stripe is long from the array getEmptyChunk returned, and T4.9 says which array that is on each pin. System.arraycopy checks its bounds before it writes, and its message names the source array's type and length. The parity readback of S and the quiescent field read are independent of L's outcome.

Falsifier — With the gate seen: on the parent another exception type, another frame than the output reset, a written output, a nonzero parity byte for S or a normal return of L; on the landing any exception or any nonzero parity byte; on either pin another final capacity. A schedule not seen at the registered indexes gives unobserved(...) and cannot establish the row.

Independent control — T4.4

- **parent** · finite original JVM · matched. {"return": "L=8194:threw java.lang.ArrayIndexOutOfBoundsException at CoderUtil.resetBuffer<CoderUtil.resetOutputBuffers<RSRawEncoder.doEncode<RawErasureEncoder.encode (arraycopy: last source index 8194 out of bounds for byte[4097]);output-untouched|S=4097:all-zero|final=4097|initial=4096|while-L-held=4097|gate=L-held-before-return"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "L=8194:all-zero|S=4097:all-zero|final=8194|initial=4096|while-L-held=8194|gate=L-held-before-return"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)

### Control · T4.11

Both revisions consume both inputs to their limits, leave the output at position 1 and limit n+1, and leave 17, n zeros and 34 in the buffer, at 8194 and then 4097.

T4.5's stripes, guards, fill, sizes and serial order, presented to the public encode(ByteBuffer[], ByteBuffer[]) through direct buffers of capacity n+2 at position 1 and limit n+1. The encoder clears a direct output with a bulk put from the zero array (CoderUtil.resetBuffer(ByteBuffer, int)), not with an array copy. Read the guards and the parity through a view of the whole buffer.

The zero codeword does not depend on where the stripe is kept. The guards bound the cleared window and the cursor values show the reset restored the position it advanced.

Falsifier — A changed guard, an unconsumed input, a moved output cursor, a nonzero parity byte or an exception at either length on either pin.

Independent control — T4.11

- **parent** · finite original JVM · matched. {"return": "8194:inputs=8195,8195;output=1..8195;guards=17,34;all-zero|4097:inputs=4098,4098;output=1..4098;guards=17,34;all-zero"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "8194:inputs=8195,8195;output=1..8195;guards=17,34;all-zero|4097:inputs=4098,4098;output=1..4098;guards=17,34;all-zero"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)

### Caller consequence · T4.12

Under that schedule the parent's direct-buffer encode of the 8194-byte stripe throws java.lang.IndexOutOfBoundsException from the output reset, not the ArrayIndexOutOfBoundsException of the byte-array path, and leaves the caller's parity output unwritten, while the 4097-byte stripe returns zero parity. On the landing both encodes return zero parity.

T4.10's history with each stripe in direct buffers of exactly its length: two zero inputs and one parity output prefilled with 90 a caller, L with 8194 bytes and S with 4097, one public encode(ByteBuffer[], ByteBuffer[]) each on distinct encoders, under the schedule of T4.9. Run the history in a second JVM on the same ordered class path and hold its threads through the JDK's debugger interface, the bytecode unchanged. S is held at index 0 until L stands at index 17 owning the class monitor. S is let go and is seen waiting for that monitor in getEmptyChunk: the debugger gives its status as waiting for a monitor and the monitor it contends for as CoderUtil's class object, which L owns (HotSpot reports a thread waiting at the monitorenter of index 16 at the next index, 17). L is let go and is held at the first instruction of its return. S's thread ends while L stands there, and the cache's length is read through the debugger. L is let go. The places are bytecode indexes of the original getEmptyChunk(I)[B: 0 is the entry, 16 the method's one monitorenter, on CoderUtil.class, 17 the first instruction inside the monitor (line 50 on the parent, line 56 on the landing), and the first instruction of the return after the monitor is index 33 on the parent (line 53, a second read of the static field) and index 45 on the landing (line 63, a load of the local). Read each caller's outcome as in T4.10, the output through a view of the whole buffer, and then the quiescent field.

A direct output is cleared by ByteBuffer.put(byte[], int, int) from the array getEmptyChunk returned, which checks the requested range against the source array before it writes and names that array's length in its message. T4.9 says which array that is on each pin. The parity readback of S and the quiescent field read are independent of L's outcome.

Falsifier — With the gate seen: on the parent another exception type, another frame than the output reset, a written output, a nonzero parity byte for S or a normal return of L; on the landing any exception or any nonzero parity byte; on either pin another final capacity. A schedule not seen as registered gives unobserved(...) and cannot establish the row.

Independent control — T4.11

- **parent** · finite original JVM · matched. {"return": "L=8194:threw java.lang.IndexOutOfBoundsException at CoderUtil.resetBuffer<CoderUtil.resetOutputBuffers<RSRawEncoder.doEncode<RawErasureEncoder.encode (Range [0, 0 + 8194) out of bounds for length 4097);output-untouched|S=4097:all-zero|final=4097|initial=4096|while-L-held=4097|gate=L-held-before-return"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "L=8194:all-zero|S=4097:all-zero|final=8194|initial=4096|while-L-held=8194|gate=L-held-before-return"} [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/observations.json)

### Control · T4.13

On both pins (S,L,final) is (4097,8194,8194) or (8194,8194,8194). The matched contended S-first history gives (4097,8194,8194).

Two actors, one call each. S owns the real CoderUtil class monitor throughout its sole 4097-byte call. L makes its ordinary 8194-byte call. Explore all schedules, including the history where S owns the monitor and L waits in the helper before S makes its call. Record real monitor order.

S holds the monitor across its initial check and return. A smaller request cannot replace an already installed larger array. T4.2 independently records the actual reversed order on the original JVM.

Falsifier — Any different triple or wrong result on the verified contended S-first history. Without a matching S-first history report the control's order check open.

Independent control — T4.3

- **parent** · schedule cover · matched. Every schedule of 2 actor(s) of `SmallerOwnerLeavesLargerCache` under sequential consistency: 19 run(s), 459 transitions, 996 instructions of the original classes ends in an allowed observation (`4097,8194,8194`, `8194,8194,8194`). Predicted: established. Original archive SHA-256 `0c8fd3cf49d4b74f7c639be41fae0b93658206fb8269c48e3e50edd9fbef1cda`, `1f2e69b9256ac238351c20427a79df19e7e6bce8d8a0aa06346b883edca18e3f`, `1acae33bd33900e907c603e290209c22e7d287f2d181a9ec94cacb7545271947`. [Exploration receipt](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.13/parent/receipt.json) [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.13/parent/receipt.json)
- **fix** · schedule cover · matched. Every schedule of 2 actor(s) of `SmallerOwnerLeavesLargerCache` under sequential consistency: 19 run(s), 457 transitions, 1360 instructions of the original classes ends in an allowed observation (`4097,8194,8194`, `8194,8194,8194`). Predicted: established. Original archive SHA-256 `b77fdac45ff96e4c79cfa06e7b89e0999ac138aaf3d8a6ae57991f13a24ce1bc`, `da0c69ffc3b556f81bef1b5166f07aafbab7cdec9bc40f54dd94a199e9358442`, `971526bc8dc81d64a7bcbda2e59dbd7ac3483147badad89ebb92b63a6ec4148d`. [Exploration receipt](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.13/fix/receipt.json) [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.13/fix/receipt.json)

### Control · T4.14

Every completed SC history on either revision gives (4097,4097,4097).

Ungated two-actor histories from initial capacity 4096. Actor 0 and actor 1 each ask for 4097 once. Observe both references in actor order and final capacity.

Both requests allocate the same sufficient size whenever an allocation is needed. T4.3 checks the independent matched history.

Falsifier — Any different length, exception or blocked terminal on either revision.

Independent control — T4.3

- **parent** · schedule cover · matched. Every schedule of 2 actor(s) of `EqualRequestsGetEqualArrays` under sequential consistency: 77 run(s), 1721 transitions, 3534 instructions of the original classes ends in an allowed observation (`4097,4097,4097`). Predicted: established. Original archive SHA-256 `0c8fd3cf49d4b74f7c639be41fae0b93658206fb8269c48e3e50edd9fbef1cda`, `1f2e69b9256ac238351c20427a79df19e7e6bce8d8a0aa06346b883edca18e3f`, `1acae33bd33900e907c603e290209c22e7d287f2d181a9ec94cacb7545271947`. [Exploration receipt](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.14/parent/receipt.json) [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.14/parent/receipt.json)
- **fix** · schedule cover · matched. Every schedule of 2 actor(s) of `EqualRequestsGetEqualArrays` under sequential consistency: 29 run(s), 608 transitions, 1718 instructions of the original classes ends in an allowed observation (`4097,4097,4097`). Predicted: established. Original archive SHA-256 `b77fdac45ff96e4c79cfa06e7b89e0999ac138aaf3d8a6ae57991f13a24ce1bc`, `da0c69ffc3b556f81bef1b5166f07aafbab7cdec9bc40f54dd94a199e9358442`, `971526bc8dc81d64a7bcbda2e59dbd7ac3483147badad89ebb92b63a6ec4148d`. [Exploration receipt](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.14/fix/receipt.json) [Evidence](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/schedule-cover/T4.14/fix/receipt.json)

## Preservation and coverage

Registered controls include T4.3, T4.4, T4.11, T4.13, T4.14.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 208.8 minutes after submission.

[`20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb` job specification](../../../../../../../jobs/2026/12/08/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/fresh-builds.json)

- fix hadoop-annotations-3.6.0-SNAPSHOT.jar: changed META-INF/maven/org.apache.hadoop/hadoop-annotations/pom.properties
- fix hadoop-auth-3.6.0-SNAPSHOT.jar: changed META-INF/maven/org.apache.hadoop/hadoop-auth/pom.properties
- fix hadoop-common-3.6.0-SNAPSHOT.jar: changed META-INF/maven/org.apache.hadoop/hadoop-common/pom.properties, changed common-version-info.properties
- parent hadoop-annotations-3.6.0-SNAPSHOT.jar: changed META-INF/maven/org.apache.hadoop/hadoop-annotations/pom.properties
- parent hadoop-auth-3.6.0-SNAPSHOT.jar: changed META-INF/maven/org.apache.hadoop/hadoop-auth/pom.properties
- parent hadoop-common-3.6.0-SNAPSHOT.jar: changed META-INF/maven/org.apache.hadoop/hadoop-common/pom.properties, changed common-version-info.properties

[Execution record and original classpath](runs/20261208-180950-pr-hadoop-8518-a4632-review-9aea36eb/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
