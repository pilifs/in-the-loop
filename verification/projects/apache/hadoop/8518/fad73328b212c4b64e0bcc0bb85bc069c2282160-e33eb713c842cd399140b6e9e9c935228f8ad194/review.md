# Proof Workflow review

Does a smaller waiting erasure coder retain the larger zero buffer, and does the Java encoder clear the requested parity window?

**Primary intent — the change was observed as predicted, on the parent and on the merge.** First stop, `operation`: the frozen monitor route (`examples/tools/targets/monitor_histories.py`) does not admit the entry `org.apache.hadoop.io.erasurecode.rawcoder.CoderUtil#getEmptyChunk(I)[B`. Its counter model answers "counter requires entry descriptor ()I, found (I)[B" and its other model "synchronized-map requires entry descriptor (Ljava/lang/String;Ljava/lang/String;)Z, found (I)[B". No schedule was covered and no witness produced (0 states, 0 transitions). With admission set aside, as a diagnostic that reaches no verdict, the route's stepper first refuses bytecode index 0 of `getEmptyChunk(I)[B`, `getstatic Field emptyChunk:[B`: "unsupported reachable instruction at 0: getstatic". Asked about each instruction alone it steps 9 of 23; the class monitor at index 16 answers "unbound monitor". The read-source route (`examples/tools/targets/field_order.py`) answers "register two distinct entries on one exact final direct Object receiver", so the plain read outside the monitor has no memory-model evidence.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 3** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`single-pr-hadoop-8518-014646c519af-brief`), 2026-12-08T12:54:29Z: Two claims are added, T4.9 and T4.10: the array the larger caller is given, and what its public encode does, when the smaller caller's whole call runs between the larger caller's leaving the class monitor and its return. T4.1 to T4.3 end their predicted tuples with the initial capacity and the gate event their observer must have seen. T4.6 and T4.8 get predicted strings, so each is a measured history of the caller. The route pins the caller's launch manifest, public/runtime.json, by its SHA-256. Why: Read from the two pinned class files before any history ran: the parent's getEmptyChunk(int) reads the static field a second time for its return after it has left the class monitor (getstatic at index 33, line 53), and the landing returns the local it checked or allocated (aload_1 at index 45, line 63). That predicts, on the parent, a 4097-byte array handed to the caller that asked for 8194 when the smaller caller stores in between, and an ArrayIndexOutOfBoundsException from the public encoder's output reset. The brief's T4.1 lets the owner finish its call before the waiter runs, so it shows the shrunken cache and never the short return; T4.7 predicts the short return only as a model history, and T4.8 is one free-running trial that will almost always miss it. T4.9 and T4.10 hold the larger caller at the first instruction of its return through the JDK's debugger interface, on the unchanged bytecode, and say what each pin gives. T4.1 to T4.3: the fixture requires the waiter to be seen waiting on the actual class monitor and a history whose order was not seen to stay open, so the tuple carries initial=4096 and gate=waiter-blocked and an unseen gate matches neither pin. T4.6 had a prose prediction and no measurement of its own in a review job: the caller now compiles the landed TestCoderUtil from the pinned blob d47bb802aefd, unchanged, calls its before-each reset and the test method, and reports the failing line; its required roles add the observation JVM it runs in. T4.8 had prose that permits two outcomes on the parent: its registered fragments hold for exactly those two and pin the landing's one. The launch manifest writes out the ordered class path of hadoop-common-project/hadoop-common as receipt 0d50af0c2848 records it (python3 jobs/classpath.py write, 96 entries a side, the three jars the task built named by the setup job's own inventory), followed by four jars of the same bundle the landed test needs (junit-jupiter-api 5.13.3, opentest4j 1.3.0, junit-platform-commons 1.13.3, apiguardian-api 1.1.2). No registered statement, domain or control of T4.1 to T4.8 is taken away. No history has run and no job exists; the frozen monitor route was probed on the two cached class files and reads nothing of these predictions. Changes: check, control, observation, prediction, question. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`single-pr-hadoop-8518-014646c519af-brief`), 2026-12-08T12:56:58Z: The domains of T4.9 and T4.10, and the fixture's description of their schedule, say how the waiting caller is seen: by the debugger's own status for the thread (waiting for a monitor) and the monitor it contends for (CoderUtil's class object, owned by L), in getEmptyChunk. Revision 1 said it would be seen at bytecode index 16. No predicted string, statement, basis, falsifier or control changes. Why: A harness stop, diagnosed once and corrected once. After revision 1 the caller was checked on the setup's cached archives (not a job, and not evidence): the fourteen strings of T4.1 to T4.6 and T4.8 came back as registered on both pins, and T4.9 and T4.10 gave unobserved(...) on both pins, because the observer looked for S at index 16, the monitorenter. The debugger's own answers for S at that moment were: status waiting for a monitor, contended monitor the class object of CoderUtil, top frame getEmptyChunk at index 17. HotSpot reports a thread that waits in a monitorenter at the next instruction's index. The method has one monitorenter on both pins (index 16), so a thread waiting for the class monitor in getEmptyChunk stands at it, and it has not entered: L, held at index 17, owns the monitor. The observer now takes the status and the contended monitor as the gate and keeps the frame's method. No tuple of T4.9 or T4.10 has been seen on either pin: all four attempts stopped at the gate before L was let go. The expected strings of every claim are those of revision 1. Changes: check, question. [Record](plan-revisions/2.json)
- Revision 3, by the domain phase (`single-pr-hadoop-8518-014646c519af-brief`), 2026-12-08T13:00:24Z: Two claims are added for the helper's second consumer, the direct-buffer encode: T4.11, a control, the windowed stripe of T4.5 through direct buffers on both pins; and T4.12, what the public direct-buffer encode does under the schedule of T4.9. Nothing registered before changes. Why: Read from the pinned sources, which are the same on both pins outside getEmptyChunk: the encoder clears a byte-array output with System.arraycopy from the zero array (CoderUtil.resetBuffer(byte[], int, int)) and a direct output with a bulk ByteBuffer.put from it (CoderUtil.resetBuffer(ByteBuffer, int)), and RSRawEncoder takes the second path whenever its buffers are direct. The brief's parity rows use arrays and heap buffers, which both go through the array copy, so no registered history reaches the second consumer of the changed helper. On the parent the short array of T4.9 predicts another failure there than the pull request's title names: java.lang.IndexOutOfBoundsException from ByteBuffer.put, which a caller catching ArrayIndexOutOfBoundsException does not catch. The message of that JDK check was read on the pinned JDK with no project class loaded. T4.11 is the serial control that the direct path clears exactly the window it is given on both pins. Registered after the harness check of revision 2 (18 of 18 strings of T4.1 to T4.6 and T4.8 to T4.10 as registered, on the setup's cached archives; not a job, not evidence) and before any direct-buffer history has run. No job exists. Changes: check, control, question. [Record](plan-revisions/3.json)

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

- **parent** · finite original JVM · matched. {"return": "8194,4097,4097|initial=4096|gate=waiter-blocked"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)
- **fix** · finite original JVM · matched. {"return": "8194,8194,8194|initial=4096|gate=waiter-blocked"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)

### Variation · T4.2

Both revisions return 4097 to S then 8194 to L and retain 8194.

Repeat T4.1 changing only monitor order. S owns it and L waits. Actors retain their requests and the observation is still in return order.

A 4097-byte allocation cannot cover 8194. With the smaller caller finished first, the last allocation has to cover the larger request.

Falsifier — Any wrong return length in the matched S-then-L order or another final capacity. The observed string ends with the cache's length read before the history (initial=4096) and the gate event that was seen: gate=waiter-blocked says the waiter was BLOCKED on the class object of CoderUtil, owned by the owner's thread, with CoderUtil.getEmptyChunk as its top frame, before the owner made its call. A waiter blocked elsewhere, or not seen blocked, gives unobserved(...) and cannot establish the row.

Independent control — T4.3

- **parent** · finite original JVM · matched. {"return": "4097,8194,8194|initial=4096|gate=waiter-blocked"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)
- **fix** · finite original JVM · matched. {"return": "4097,8194,8194|initial=4096|gate=waiter-blocked"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)

### Control · T4.3

Both revisions return 4097 to each caller and leave a 4097-byte array.

The same ordered helper calls and passive field read, with both requests 4097.

Either equal-sized request supplies the same sufficient length, irrespective of array identity.

Falsifier — Either call throws, either reference has another length or the final length differs. The observed string ends with the cache's length read before the history (initial=4096) and the gate event that was seen: gate=waiter-blocked says the waiter was BLOCKED on the class object of CoderUtil, owned by the owner's thread, with CoderUtil.getEmptyChunk as its top frame, before the owner made its call. A waiter blocked elsewhere, or not seen blocked, gives unobserved(...) and cannot establish the row.

Independent control — T4.3

- **parent** · finite original JVM · matched. {"return": "4097,4097,4097|initial=4096|gate=waiter-blocked"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)
- **fix** · finite original JVM · matched. {"return": "4097,4097,4097|initial=4096|gate=waiter-blocked"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)

### Control · T4.4

Both revisions return normally and the entire parity output is zero at both lengths.

Call encode(byte[][], byte[][]) in the parity fixture, first n=8194 then n=4097 after the first call returns.

A linear code maps the zero data vector to zero. The initial output fill is nonzero.

Falsifier — A thrown exception or any nonzero byte on either call.

Independent control — T4.4

- **parent** · finite original JVM · matched. {"return": "8194:all-zero,4097:all-zero"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)
- **fix** · finite original JVM · matched. {"return": "8194:all-zero,4097:all-zero"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)

### Challenge · T4.5

Both inputs end at their limits. The output position stays 1 and its limit stays n+1. Read 17, n zeros, then 34 from the destination array.

Use T4.4's public parity fixture at both lengths in the same serial order. Use heap ByteBuffers over arrays of n+2, position 1, limit n+1. The first and last output bytes are 17 and 34. Call encode(ByteBuffer[], ByteBuffer[]).

The codeword is invariant under a shift in the backing array. Guard bytes independently bound the cleared region. The public call consumes the inputs and leaves readable parity.

Falsifier — Wrong guards, position, limit, any incorrect parity byte, premature return or exception at either length.

Independent control — T4.4

- **parent** · finite original JVM · matched. {"return": "8194:inputs=8195,8195;output=1..8195;guards=17,34;all-zero|4097:inputs=4098,4098;output=1..4098;guards=17,34;all-zero"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)
- **fix** · finite original JVM · matched. {"return": "8194:inputs=8195,8195;output=1..8195;guards=17,34;all-zero|4097:inputs=4098,4098;output=1..4098;guards=17,34;all-zero"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)

### Upstream positive control · T4.6

The assertion on the waiting caller's array fails on the parent. The test passes on the fix.

The pinned landed TestCoderUtil.testGetEmptyChunkDoesNotShrinkWhenCacheGrowsConcurrently on the fix and transplanted unchanged onto the original parent, after its normal before-each reset. The caller compiles the landed test from the pinned blob d47bb802aefd, unchanged, against each pin, calls its before-each method resetEmptyChunk() and then the test method in the observation JVM, and reports "passed" or the test's own line at which it failed with the failure's type and message.

Its Future returns the array actually received by the waiting caller before a final large call that can change shared capacity.

Falsifier — A completed trial gives the opposite predicate on either pin. A failure at a different assertion or a timeout cannot confirm the row.

Independent control — T4.3

- **parent** · finite original JVM · matched. {"return": "failed at TestCoderUtil.java:103: org.opentest4j.AssertionFailedError: concurrent caller should return the larger chunk already cached ==> expected: <true> but was: <false>"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)
- **fix** · finite original JVM · matched. {"return": "passed"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)

### Formal obligation · T4.7

The parent admits a shrinking history and can return a short array to L. Assess the return separately from final capacity. All complete fixed-side histories give each actor at least its requested length and finish with capacity 8194. Capacity is nondecreasing on the fix.

All enabled sequentially consistent histories of the original getEmptyChunk(int) for two already-running actors from the registered initial state. One call each. Evaluate lengths by actor, every cache store and the final field after both calls. No outer test gate.

The two minimum lengths derive from the independent callers' copy lengths. The final maximum follows from grow-only storage. Validate both return references and the final field independently.

Falsifier — A legal fixed-side short return, decreasing store or wrong final capacity. Complete parent coverage excluding shrinkage or excluding a short return would refute that part of the parent prediction. Missing edges or unqualified semantics leave the relevant proof open.

Independent control — T4.3

- **parent** · open · open. First stop, `operation`: the frozen monitor route (`examples/tools/targets/monitor_histories.py`) does not admit the entry `org.apache.hadoop.io.erasurecode.rawcoder.CoderUtil#getEmptyChunk(I)[B`. Its counter model answers "counter requires entry descriptor ()I, found (I)[B" and its other model "synchronized-map requires entry descriptor (Ljava/lang/String;Ljava/lang/String;)Z, found (I)[B". No schedule was covered and no witness produced (0 states, 0 transitions). With admission set aside, as a diagnostic that reaches no verdict, the route's stepper first refuses bytecode index 0 of `getEmptyChunk(I)[B`, `getstatic Field emptyChunk:[B`: "unsupported reachable instruction at 0: getstatic". Asked about each instruction alone it steps 9 of 23; the class monitor at index 16 answers "unbound monitor". The read-source route (`examples/tools/targets/field_order.py`) answers "register two distinct entries on one exact final direct Object receiver", so the plain read outside the monitor has no memory-model evidence. [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/larger-zero-buffer-coverage/parent.json)
- **fix** · open · open. First stop, `operation`: the frozen monitor route (`examples/tools/targets/monitor_histories.py`) does not admit the entry `org.apache.hadoop.io.erasurecode.rawcoder.CoderUtil#getEmptyChunk(I)[B`. Its counter model answers "counter requires entry descriptor ()I, found (I)[B" and its other model "synchronized-map requires entry descriptor (Ljava/lang/String;Ljava/lang/String;)Z, found (I)[B". No schedule was covered and no witness produced (0 states, 0 transitions). With admission set aside, as a diagnostic that reaches no verdict, the route's stepper first refuses bytecode index 0 of `getEmptyChunk(I)[B`, `getstatic Field emptyChunk:[B`: "unsupported reachable instruction at 0: getstatic". Asked about each instruction alone it steps 18 of 33; the class monitor at index 16 answers "unbound monitor". The read-source route (`examples/tools/targets/field_order.py`) answers "register two distinct entries on one exact final direct Object receiver", so the plain read outside the monitor has no memory-model evidence. [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/larger-zero-buffer-coverage/fix.json)

### Caller consequence · T4.8

For this trial the parent permits correct parity at both lengths, or a cache-related bounds exception for L while S succeeds. On the fix both calls should complete with all-zero parity.

One finite original-JVM trial. Two already-running actors issue T4.4’s byte-array calls on distinct encoders and disjoint caller buffers sharing the same initialized CoderUtil class. Allow the calls to overlap. Record actual event order, each outcome and every parity byte of each normal return.

The Java encoder copies the requested number of zero bytes from the array whose length is checked by T4.7, then accumulates a zero codeword. A normal return permits independent readback of the caller-owned output.

Falsifier — Any other outcome, including a bounds exception on the fix or incorrect parity on any normal return. A parent exception at another frame or of another type cannot confirm the predicted exception. The observed string gives L's and S's outcomes, the four call and end events in clock order, the initial and final capacity, and two counts over the two outcomes: normal returns whose parity is not all zero, and exceptions that are not an ArrayIndexOutOfBoundsException whose Hadoop frames are CoderUtil.resetBuffer, CoderUtil.resetOutputBuffers, RSRawEncoder.doEncode, RawErasureEncoder.encode. The parent's registered fragments hold for both permitted outcomes and for no other; the event order and the parent's final capacity are recorded and not predicted.

Independent control — T4.4

- **parent** · finite original JVM · matched. {"return": "L=8194:all-zero|S=4097:all-zero|events=[S.call,L.call,S.return,L.return]|initial=4096|final=8194|nonzero-parity-returns=0|throws-outside-output-reset=0"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)
- **fix** · finite original JVM · matched. {"return": "L=8194:all-zero|S=4097:all-zero|events=[L.call,S.call,S.return,L.return]|initial=4096|final=8194|nonzero-parity-returns=0|throws-outside-output-reset=0"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)

### Variation · T4.9

When the smaller caller's whole call runs after the larger caller has left the class monitor and before it returns, the parent hands the larger caller a 4097-byte array, fewer bytes than it asked for, and ends at capacity 4097. The landing hands both callers the 8194-byte array and keeps it.

L and S call getEmptyChunk with 8194 and 4097 through the package adapter, one call each, from the initial 4096-byte array. Run the history in a second JVM on the same ordered class path and hold its threads through the JDK's debugger interface, the bytecode unchanged. S is held at index 0 until L stands at index 17 owning the class monitor. S is let go and is seen waiting for that monitor in getEmptyChunk: the debugger gives its status as waiting for a monitor and the monitor it contends for as CoderUtil's class object, which L owns (HotSpot reports a thread waiting at the monitorenter of index 16 at the next index, 17). L is let go and is held at the first instruction of its return. S's thread ends while L stands there, and the cache's length is read through the debugger. L is let go. The places are bytecode indexes of the original getEmptyChunk(I)[B: 0 is the entry, 16 the method's one monitorenter, on CoderUtil.class, 17 the first instruction inside the monitor (line 50 on the parent, line 56 on the landing), and the first instruction of the return after the monitor is index 33 on the parent (line 53, a second read of the static field) and index 45 on the landing (line 63, a load of the local). Read L's returned length, S's returned length, the cache's length while L is held, and the quiescent field after both returns.

The parent's return after the monitor reads the static field again, so it returns whatever array the field holds at that instant, and S's store of a 4097-byte array falls between L's store and that read. The landing returns the local it checked or allocated under the monitor, and S's recheck finds the 8194-byte array sufficient. The length read through the debugger while L is held and the quiescent field read are independent of the two returned references.

Falsifier — With the gate seen, any other L or S length, held length or final capacity on either pin. The observed string ends with gate=L-held-before-return, which says all of the schedule's steps were seen at the registered indexes. A schedule not seen that way gives unobserved(...) and cannot establish the row.

Independent control — T4.3

- **parent** · finite original JVM · matched. {"return": "L=4097,S=4097,final=4097|initial=4096|while-L-held=4097|gate=L-held-before-return"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)
- **fix** · finite original JVM · matched. {"return": "L=8194,S=8194,final=8194|initial=4096|while-L-held=8194|gate=L-held-before-return"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)

### Caller consequence · T4.10

Under that schedule the parent's encode of the 8194-byte stripe throws ArrayIndexOutOfBoundsException from the output reset (CoderUtil.resetBuffer, reached from RSRawEncoder.doEncode) and leaves the caller's parity output unwritten, while the 4097-byte stripe returns zero parity. On the landing both encodes return zero parity.

T4.4's two public byte-array encodes on distinct encoders and disjoint arrays, L with 8194-byte and S with 4097-byte zero stripes and parity prefilled with 90, one call each from the initial 4096-byte array, under the schedule of T4.9. Run the history in a second JVM on the same ordered class path and hold its threads through the JDK's debugger interface, the bytecode unchanged. S is held at index 0 until L stands at index 17 owning the class monitor. S is let go and is seen waiting for that monitor in getEmptyChunk: the debugger gives its status as waiting for a monitor and the monitor it contends for as CoderUtil's class object, which L owns (HotSpot reports a thread waiting at the monitorenter of index 16 at the next index, 17). L is let go and is held at the first instruction of its return. S's thread ends while L stands there, and the cache's length is read through the debugger. L is let go. The places are bytecode indexes of the original getEmptyChunk(I)[B: 0 is the entry, 16 the method's one monitorenter, on CoderUtil.class, 17 the first instruction inside the monitor (line 50 on the parent, line 56 on the landing), and the first instruction of the return after the monitor is index 33 on the parent (line 53, a second read of the static field) and index 45 on the landing (line 63, a load of the local). Read each caller's outcome: every parity byte in index order on a normal return, or the exception's type, its Hadoop frames innermost first, its message and whether the output was written. Then read the quiescent field.

The output reset copies as many zero bytes as the stripe is long from the array getEmptyChunk returned, and T4.9 says which array that is on each pin. System.arraycopy checks its bounds before it writes, and its message names the source array's type and length. The parity readback of S and the quiescent field read are independent of L's outcome.

Falsifier — With the gate seen: on the parent another exception type, another frame than the output reset, a written output, a nonzero parity byte for S or a normal return of L; on the landing any exception or any nonzero parity byte; on either pin another final capacity. A schedule not seen at the registered indexes gives unobserved(...) and cannot establish the row.

Independent control — T4.4

- **parent** · finite original JVM · matched. {"return": "L=8194:threw java.lang.ArrayIndexOutOfBoundsException at CoderUtil.resetBuffer<CoderUtil.resetOutputBuffers<RSRawEncoder.doEncode<RawErasureEncoder.encode (arraycopy: last source index 8194 out of bounds for byte[4097]);output-untouched|S=4097:all-zero|final=4097|initial=4096|while-L-held=4097|gate=L-held-before-return"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)
- **fix** · finite original JVM · matched. {"return": "L=8194:all-zero|S=4097:all-zero|final=8194|initial=4096|while-L-held=8194|gate=L-held-before-return"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)

### Control · T4.11

Both revisions consume both inputs to their limits, leave the output at position 1 and limit n+1, and leave 17, n zeros and 34 in the buffer, at 8194 and then 4097.

T4.5's stripes, guards, fill, sizes and serial order, presented to the public encode(ByteBuffer[], ByteBuffer[]) through direct buffers of capacity n+2 at position 1 and limit n+1. The encoder clears a direct output with a bulk put from the zero array (CoderUtil.resetBuffer(ByteBuffer, int)), not with an array copy. Read the guards and the parity through a view of the whole buffer.

The zero codeword does not depend on where the stripe is kept. The guards bound the cleared window and the cursor values show the reset restored the position it advanced.

Falsifier — A changed guard, an unconsumed input, a moved output cursor, a nonzero parity byte or an exception at either length on either pin.

Independent control — T4.11

- **parent** · finite original JVM · matched. {"return": "8194:inputs=8195,8195;output=1..8195;guards=17,34;all-zero|4097:inputs=4098,4098;output=1..4098;guards=17,34;all-zero"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)
- **fix** · finite original JVM · matched. {"return": "8194:inputs=8195,8195;output=1..8195;guards=17,34;all-zero|4097:inputs=4098,4098;output=1..4098;guards=17,34;all-zero"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)

### Caller consequence · T4.12

Under that schedule the parent's direct-buffer encode of the 8194-byte stripe throws java.lang.IndexOutOfBoundsException from the output reset, not the ArrayIndexOutOfBoundsException of the byte-array path, and leaves the caller's parity output unwritten, while the 4097-byte stripe returns zero parity. On the landing both encodes return zero parity.

T4.10's history with each stripe in direct buffers of exactly its length: two zero inputs and one parity output prefilled with 90 a caller, L with 8194 bytes and S with 4097, one public encode(ByteBuffer[], ByteBuffer[]) each on distinct encoders, under the schedule of T4.9. Run the history in a second JVM on the same ordered class path and hold its threads through the JDK's debugger interface, the bytecode unchanged. S is held at index 0 until L stands at index 17 owning the class monitor. S is let go and is seen waiting for that monitor in getEmptyChunk: the debugger gives its status as waiting for a monitor and the monitor it contends for as CoderUtil's class object, which L owns (HotSpot reports a thread waiting at the monitorenter of index 16 at the next index, 17). L is let go and is held at the first instruction of its return. S's thread ends while L stands there, and the cache's length is read through the debugger. L is let go. The places are bytecode indexes of the original getEmptyChunk(I)[B: 0 is the entry, 16 the method's one monitorenter, on CoderUtil.class, 17 the first instruction inside the monitor (line 50 on the parent, line 56 on the landing), and the first instruction of the return after the monitor is index 33 on the parent (line 53, a second read of the static field) and index 45 on the landing (line 63, a load of the local). Read each caller's outcome as in T4.10, the output through a view of the whole buffer, and then the quiescent field.

A direct output is cleared by ByteBuffer.put(byte[], int, int) from the array getEmptyChunk returned, which checks the requested range against the source array before it writes and names that array's length in its message. T4.9 says which array that is on each pin. The parity readback of S and the quiescent field read are independent of L's outcome.

Falsifier — With the gate seen: on the parent another exception type, another frame than the output reset, a written output, a nonzero parity byte for S or a normal return of L; on the landing any exception or any nonzero parity byte; on either pin another final capacity. A schedule not seen as registered gives unobserved(...) and cannot establish the row.

Independent control — T4.11

- **parent** · finite original JVM · matched. {"return": "L=8194:threw java.lang.IndexOutOfBoundsException at CoderUtil.resetBuffer<CoderUtil.resetOutputBuffers<RSRawEncoder.doEncode<RawErasureEncoder.encode (Range [0, 0 + 8194) out of bounds for length 4097);output-untouched|S=4097:all-zero|final=4097|initial=4096|while-L-held=4097|gate=L-held-before-return"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)
- **fix** · finite original JVM · matched. {"return": "L=8194:all-zero|S=4097:all-zero|final=8194|initial=4096|while-L-held=8194|gate=L-held-before-return"} [Evidence](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/observations.json)

## Preservation and coverage

Registered controls include T4.3, T4.4, T4.11.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 868.5 minutes after submission.

[First failed operation](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/first-stop.json)

[`20261207-223657-pr-hadoop-8518-01464-review-16146219` job specification](../../../../../jobs/2026/12/07/20261207-223657-pr-hadoop-8518-01464-review-16146219.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/fresh-builds.json)

- fix hadoop-annotations-3.6.0-SNAPSHOT.jar: changed META-INF/maven/org.apache.hadoop/hadoop-annotations/pom.properties
- fix hadoop-auth-3.6.0-SNAPSHOT.jar: changed META-INF/maven/org.apache.hadoop/hadoop-auth/pom.properties
- fix hadoop-common-3.6.0-SNAPSHOT.jar: changed META-INF/maven/org.apache.hadoop/hadoop-common/pom.properties, changed common-version-info.properties
- parent hadoop-annotations-3.6.0-SNAPSHOT.jar: changed META-INF/maven/org.apache.hadoop/hadoop-annotations/pom.properties
- parent hadoop-auth-3.6.0-SNAPSHOT.jar: changed META-INF/maven/org.apache.hadoop/hadoop-auth/pom.properties
- parent hadoop-common-3.6.0-SNAPSHOT.jar: changed META-INF/maven/org.apache.hadoop/hadoop-common/pom.properties, changed common-version-info.properties

[Execution record and original classpath](runs/20261207-223657-pr-hadoop-8518-01464-review-16146219/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
