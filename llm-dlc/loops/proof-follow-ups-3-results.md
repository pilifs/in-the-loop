# 12c · XXH32 stripe-boundary equivalence on Commons Codec and lz4-java

[Brief 12c](12c-proof-follow-ups-3.md) · Product run `proof-follow-ups-3` · Predecessors [12](proof-follow-ups-brief.md) and [12b](proof-follow-ups-2-results.md) · 2026-12-14

| Release | Stripe-boundary equivalence on the registered caller | Plan and collected receipts |
|---|---|---|
| Commons Codec 1.14 (`af7b94750e21`) | **Established**: all 262,144 selectors return 1, from classes in their initial state. | [plan][CP] · [fix application][CA] |
| Commons Codec 1.13 (`beafa49f88be`) | **Refuted**. Witness: selector 32768 (seed 0, one 16-byte update), where the one-shot value is `0xf4379fd5` and the read returns `0x7e130e81`. Exactly the 65,536 selectors with a 16-byte payload return -3. Established in its place: the read is the model's signed-length read, and the other 196,608 selectors return 1. | [plan][CP] · [parent application][CA] |
| lz4-java 1.7.1 (`45639f68a3c4`) and 1.8.0 (`78eae489e816`) | **Established** under the warm premise: all 262,144 selectors return 1 once an earlier `XXHashFactory.safeInstance()` has returned in the JVM. Also established from classes in their initial state under six stated statements about class lookup. A strict cold start stays **open** ([VF-118][cold]). | [plan][LP] · [both applications][LA] |

All four bindings are **qualified** by the kernel step. Neither review is **published** yet: publication is on the canonical line and waits for the watcher's landing (what to run is in [VF-NEW-proof-follow-ups-3-review-publication][pub]).

## Stopping point

The brief stops when both proofs are qualified and published in the ordinary review path, each with its exact revisions, premise and replay command, or when a proof meets a blocker that needs the user.

- **Qualified: reached.** Both kernel jobs passed. Each checked all 61 registered propositions with foundational axioms only (`propext`, `Quot.sound`, `Classical.choice`), rejected the false control, and qualified both sides of its comparison. The run read both jobs back with the publisher's own validator (`project_lean.validate_attempt`, which writes nothing): one model identity on both projects, four qualified applications.
- **Published: not reached, and not this run's to reach.** `brief_queue.py project-publish` from the run's workspace answers "awaiting canonical case": a review is prepared from the canonical line, and the two cases are in commits this run prepared and the watcher has not admitted. The brief has the run land nothing. What lifts it is the landing and then two commands from the integration checkout, written out in [VF-NEW-proof-follow-ups-3-review-publication][pub]. Until then there is no `review.md`; the revisions, premise and receipts are in each case's `plan.json` and `runs/JOB/`.
- **No proof was unsuccessful.** The one refutation, Codec 1.13, is the registered prediction and carries its witness. The one open row, a strict cold start of the lz4 factory, is VF-118 and was not this brief's to close.
- **Not part of this work**, as the brief says: Codec's JVM census, the Jackson confirmation and the lz4 block-format readings of 12b, and filing anything upstream.

[CP]: ../../verification/projects/apache/commons-codec/releases/beafa49f88be397f89b78d125d2c7c52b0114006-af7b94750e2178b8437d9812b28e36ac87a455f2/assessments/stripe-boundary-codec/plan.json
[CA]: ../../verification/projects/apache/commons-codec/releases/beafa49f88be397f89b78d125d2c7c52b0114006-af7b94750e2178b8437d9812b28e36ac87a455f2/assessments/stripe-boundary-codec/runs/20261214-013000-stripe-boundary-code-first-9fea6a9f/applications.json
[LP]: ../../verification/projects/lz4/lz4-java/releases/45639f68a3c46df4ddb17ec28ce05738272e3349-78eae489e8163e4df56735a79dd8ef9c4f4ec056/assessments/stripe-boundary-lz4-warm/plan.json
[LA]: ../../verification/projects/lz4/lz4-java/releases/45639f68a3c46df4ddb17ec28ce05738272e3349-78eae489e8163e4df56735a79dd8ef9c4f4ec056/assessments/stripe-boundary-lz4-warm/runs/20261214-014000-stripe-boundary-lz4-first-27454a7b/applications.json
[pub]: ../../verification/findings.md
[cold]: ../../verification/findings.md#vf-118-strict-cold-execution-stops-at-the-safe-xxh-factorys-class-lookup

## What is proved, and by what

The claim on each release is about one public caller, `streams.Partitions#history(int)`, compiled once and bound by the digest of its class. For a selector `0 <= code < 262144` it takes seed 0 or -1 and a payload of 0 through 17 bytes, feeds a 15-byte prefix to a new stream, reads it, resets, feeds an empty update, then feeds the payload in the ordered partition the selector's bits name, and reads twice. It returns 1 only when every read equals the scalar XXH32 of the bytes consumed since the last reset and its arrays are unchanged. The 262,144 selectors are every seed, length and partition.

Three layers carry a result, and each says what it trusts.

1. **A Lean model, checked by the kernel.** [`StripeStream.lean`](../../lib/benchmark/stripe-stream/StripeStream.lean) defines the stream as a seed, four 32-bit lanes, a folded flag, a total and the ordered live tail, with the scalar `oneShot` written from the specification. It proves that any partition of the input leaves the same state (`all_partitions`, `update_scan`, `fold_stripes`), that a reset starts again (`reset_digest`), and what each of three reads returns:
   - `laneValue`, which asks whether a stripe was folded, equals `oneShot` on every input (`lane_digest`);
   - `totalValue`, which asks whether the total is at least 16, equals `oneShot` on every input (`total_digest`);
   - `lengthValue`, which asks whether the signed 32-bit total is greater than 16, equals `oneShot` when the length is not 16 and is under 2³¹ (`length_test_digest`), and on the registered 16-byte payload returns `0x7e130e81` where `oneShot` is `0xf4379fd5` (`boundary_vector`).

   A second module, `StripeWords`, is written by [the program that builds the checker's terms](../../verification/experiments/proof-follow-ups/stripe_lean.py). It states each word form the checker compares (rotation, little-endian load, round, stripe, convergence, tail word, tail byte, avalanche, a tail of each length 0 through 15, and 16, 17, 32 and 33 bytes of stripes) as equal to the model's function, and each rewrite and unit law the checker applies while it builds a term. The [recipe](../../lib/benchmark/stripe-stream/xxh32-stripe-stream.lean-recipe.json) registers 61 propositions and one false control: the 1.13 read stated as if it returned the one-shot value at 16 bytes.

2. **A transition checker, in Python, with no solver.** [`stream_machine.py`](../../verification/experiments/proof-follow-ups/stream_machine.py) executes the released class files. [`stripe_relation.py`](../../verification/experiments/proof-follow-ups/stripe_relation.py) puts a receiver in a state related to a model state, with unknown seed, lanes, total, tail bytes, input bytes and an unknown byte in every buffer cell past the tail. It runs the released constructor, `update`, read or `reset` on it and requires the state it leaves to be the model's next state as the *same term*, cell by cell: the buffer is the same array, the input is not written, and no buffer cell past the live tail is read. [`history_cover.py`](../../verification/experiments/proof-follow-ups/history_cover.py) then runs the caller's own bytecode from its first instruction over 36 leaves that tile the guard (one for each seed and length, the cut bits left free). It follows both sides where the caller tests a free bit, joins paths that come back to the caller's loop in the same state, and carries the number of selectors behind each result, so the counts add up to the whole guard by themselves.

   The checker is trusted code, and nothing here proves it. Four things hold it to account: the kernel-checked bridge for its term forms; a test that runs the executor against the JVM on 636 calls of a separate class; the controls below, each of which it must notice at a named transition; and the original JVM's own count over every history, which must equal the cover's.

3. **A binder, in the shared Lean step.** [`stripe_stream_binding`](../../lib/python/lean_application.py) qualifies a release only when all of this holds: the collected record of each registered arm is the registered one (job, collector digest, record digest, registration, worker, envelope); every class the checker read has the digest of that class in the release archive; the relation was established with the read the registration names; the cover matches the registered prediction selector for selector; every rewrite used is a proposition the kernel checked; every control was noticed; and the original JVM counted the same failed histories as the cover. The kernel job then requires all 61 propositions checked with foundational axioms only and the control rejected.

JDK operations taken by their specification, not executed: `System.arraycopy`, `byte[].clone` and `Arrays.equals(byte[], byte[])`. For the lz4 factory there are also the class lookups, reflective field reads and `java.util.Random` calls that the six statements under *The warm premise* describe, and the `StringBuilder` calls that join the class names it looks up. Each record lists the ones its run met (`trustedOperations`). `Integer.rotateLeft` and `Object.<init>` are executed from the JDK's own class files.

## Claims, bounds and premises

| Release | Revision | Claim | Start | Outcome | Selectors | CPU time | Peak memory |
|---|---|---|---|---|---|---|---|
| Commons Codec 1.13 | `beafa49f88be` | signed-length-read | a receiver the caller constructs on classes in their initial state | established | 196,608 return 1, 65,536 return -3, first at 32768 | 4.3 s (32.9 s elapsed) | 99 MiB |
| Commons Codec 1.14 | `af7b94750e21` | stripe-boundary-equivalence | a receiver the caller constructs on classes in their initial state | established | 262,144 return 1 | 4.5 s (33.5 s elapsed) | 100 MiB |
| lz4-java 1.7.1 | `45639f68a3c4` | stripe-boundary-equivalence | warm: an earlier XXHashFactory.safeInstance() returned in this JVM | established | 262,144 return 1 | 4.7 s (8.6 s elapsed) | 99 MiB |
| lz4-java 1.8.0 | `78eae489e816` | stripe-boundary-equivalence | warm: an earlier XXHashFactory.safeInstance() returned in this JVM | established | 262,144 return 1 | 4.8 s (8.8 s elapsed) | 100 MiB |

The times are CPU seconds of each job's whole process tree, with the elapsed time beside them. Each job pinned itself to one CPU and several ran together on the same one, so elapsed time includes waiting for it. Every arm ran under 1 CPU, 4 GiB for the process tree and 600 s, with no network.

- **Bounds.** The registered family is finite and covered whole: 2 seeds, payloads of 0 through 17 bytes, every ordered partition, after a 15-byte prefix, a read, a reset and an empty update. The cover unrolls nothing by a bound: it runs the caller's loops to their end on each leaf. The receiver relation is not bounded in the receiver's state: seed, lanes, total, tail and input bytes are unknowns.
- **Codec 1.13.** The relation holds with `lengthValue`, the read that tests the signed 32-bit total. The kernel proves that read equal to the one-shot value except at exactly 16 bytes, and proves the two values of the witness. The cover finds the 65,536 selectors, 32,768 for each seed, all in the two leaves of a 16-byte payload, and the original JVM fails on the same count. The [landed JVM witness](../../verification/experiments/proof-follow-ups/stripe/witness.json) read both values at selectors 32768 and 49152 on the release itself.
- **Codec 1.14.** The relation holds with `laneValue`, the read that tests the folded flag.
- **lz4-java.** The relation holds with `totalValue`, the read that tests a `long` total of at least 16, on `StreamingXXHash32JavaSafe` and its superclass `AbstractStreamingXXHash32Java`. This is the same model and the same checked propositions as Codec: only the read and the classes differ.

| Release | Read related to | Update shapes | Reads | Resets | Scalar shapes | Rewrites used | JDK operations taken by specification | Instructions visited |
|---|---|---|---|---|---|---|---|---|
| Commons Codec 1.13 | `lengthValue` | 1,088 | 32 | 16 | 68 | byte_mask, long_byte_mask, low_mask, low_or, low_shift, low_zext, sign_twice, unsigned_widening | System.arraycopy | 612 |
| Commons Codec 1.14 | `laneValue` | 2,176 | 32 | 32 | 68 | byte_mask, unsigned_widening | System.arraycopy | 618 |
| lz4-java 1.7.1 | `totalValue` | 1,088 | 32 | 16 | 68 | byte_mask, long_count | System.arraycopy | 710 |
| lz4-java 1.8.0 | `totalValue` | 1,088 | 32 | 16 | 68 | byte_mask, long_count | System.arraycopy | 710 |

An update shape is one tail length 0 through 15, one chunk length 0 through 33, one offset 0 or 1 and, where the release has the flag, one flag value. A read is one tail length and one side of the release's own test. The scalar shapes are the caller's own `Scalar32.digest` against the model's `oneShot` at lengths 0 through 33 and both offsets, so the value the caller compares with is the model's too.

## The warm premise, and the cold and post-allocation rows beside it

Example [653](../../examples/653-lz4-warm-streaming-xxh32/README.md) registers the warm successor to example 649: the same caller, byte for byte and class digest for class digest, under the premise that an earlier `XXHashFactory.safeInstance()` returned in this JVM. The caller's first instruction after its guard looks the factory up again, so the proof starts at the caller's first instruction with that premise and follows its second lookup, the public allocation, the reset, the updates and the reads.

The premise is derived and then observed. [`warm_premise.py`](../../verification/experiments/proof-follow-ups/warm_premise.py) runs the factory's first call on its own bytecode from classes in their initial state, along every side of each branch its values leave open, under six statements:

1. one thread runs the entry method, so a monitor is free and no other write reaches the factory's fields;
2. the classes of the ordered class path are defined by one application loader, which `Class.getClassLoader` returns;
3. `ClassLoader.loadClass(name)` returns the first class of that name on the ordered class path, or throws `ClassNotFoundException`;
4. `Class.getField(name).get(null)` initialises the class and returns its public static field;
5. `java.util.Random` returns unknown bytes and an unknown int;
6. no agent, reflection or native code writes the library's private state.

The factory's randomized self-checks are not bypassed. The random bytes and the seed are unknowns, the one-shot and streaming digests of both the 32-bit and the 64-bit product are computed on the released bytecode, and each pair comes out as the same term. So the first call has one path and it returns: no successful initialization admitted by these statements leaves other fields than the ones below.

| Release | Paths of the first call | Classes looked up by name | Singleton fields | Original JVM, application loader | Other loader | Other release's record | Other receiver class |
|---|---|---|---|---|---|---|---|
| lz4-java 1.7.1 | returns | XXHash32JavaSafe, StreamingXXHash32JavaSafe$Factory, XXHash64JavaSafe, StreamingXXHash64JavaSafe$Factory | `hash32`: XXHash32JavaSafe, `hash64`: XXHash64JavaSafe, `impl`: JavaSafe, `streamingHash32Factory`: StreamingXXHash32JavaSafe$Factory, `streamingHash64Factory`: StreamingXXHash64JavaSafe$Factory | agrees, 262144 failures 0 | told apart | told apart | told apart |
| lz4-java 1.8.0 | returns | XXHash32JavaSafe, StreamingXXHash32JavaSafe$Factory, XXHash64JavaSafe, StreamingXXHash64JavaSafe$Factory | `hash32`: XXHash32JavaSafe, `hash64`: XXHash64JavaSafe, `impl`: JavaSafe, `streamingHash32Factory`: StreamingXXHash32JavaSafe$Factory, `streamingHash64Factory`: StreamingXXHash64JavaSafe$Factory | agrees, 262144 failures 0 | told apart | told apart | told apart |

The prologue job makes the same first call on the original JVM and prints what it holds. Each class the derivation names is the class the JVM holds, from the release archive, defined by the application loader, and all 262,144 histories after it return 1. One observed heap is one witness; the derivation is what covers every admitted initialization. Three things are told apart from the premise: the same program under its own `URLClassLoader` (another defining loader), a record that names the other release's archive (a stale snapshot), and a record whose receiver is `StreamingXXHash32JavaUnsafe` (another receiver class).

The rows, kept apart:

| Row | lz4-java 1.7.1 | lz4-java 1.8.0 |
|---|---|---|
| **Cold, strict.** The baseline checker on classes in their initial state, with no statement about the JDK | open: it refuses `ClassLoader.loadClass(String)` at `XXHashFactory.classInstance:164` | open: the same at `classInstance:166` |
| **Cold, under the six statements.** The caller from classes in their initial state, where its lookup is the factory's first call | established: 262,144 return 1 | established: 262,144 return 1 |
| **Warm.** The caller after an earlier first call returned: the registered claim | established: 262,144 return 1 | established: 262,144 return 1 |
| **Post-allocation.** A receiver put directly into an arbitrary related state, with no factory: the receiver relation | established: 1,088 update shapes, 32 reads, 16 resets, the constructor | the same |

The post-allocation row does not discharge the warm one and is not used for it: the warm cover runs the factory's second lookup and `newStreamingHash32` on their bytecode. The cold row under the six statements is new evidence on VF-118 and does not close it as a strict result: statements 3 and 4 are exactly what the strict checker declines to assume. What would lift it: a model of `ClassLoader.loadClass` and of reflective static field reads in the strict checker, or a decision to accept those two statements as a named assumption of its verdict.

## Baseline checker and transitions, matched

Both arms take the same compiled caller (one class digest for each family), the same guard `code >= 0 && code < 262144`, the same assertion `result == 1`, the same public entry, the same release archive and the same JDK 21.0.13 modules. The baseline is the pinned `jvmcontract` of brief 12's setup (`8bdee8ee5809`), native engine, strict gaps, unwind 160, array length 128, in one run. It has no way to state a heap that an earlier call left, so on lz4-java the pair with the same start is the baseline against the cold row under the six statements.

| Release | Arm | Start of the caller | Outcome | CPU time | Peak memory |
|---|---|---|---|---|---|
| Commons Codec 1.13 | baseline checker, one run | classes in their initial state | refuted: `history(code=32768)` returns -3 (331,566 variables, 1,087,549 clauses) | 27.9 s (57.8 s elapsed) | 233 MiB |
| Commons Codec 1.13 | transitions | classes in their initial state | refuted: 196,608 return 1, 65,536 return -3 | 4.3 s (32.9 s elapsed) | 99 MiB |
| Commons Codec 1.14 | baseline checker, one run | classes in their initial state | established (343,960 variables, 1,130,582 clauses) | 33.9 s (63.7 s elapsed) | 271 MiB |
| Commons Codec 1.14 | transitions | classes in their initial state | established: 262,144 return 1 | 4.5 s (33.5 s elapsed) | 100 MiB |
| lz4-java 1.7.1 | baseline checker, one run | classes in their initial state | open: the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-reference-method:java.lang.ClassLoader.loadClass(Ljava/lang/String;)Ljava/lang/Class;@jdk-21.0.13 (java.lang.ClassLoader.loadClass(java.lang.String) at net.jpountz.xxhash.XXHashFactory.classInstance:164) (2,616 variables, 8,407 clauses) | 1.5 s (5.6 s elapsed) | 99 MiB |
| lz4-java 1.7.1 | transitions | classes in their initial state, under the stated environment | established: 262,144 return 1 | within the row below | |
| lz4-java 1.7.1 | transitions | after the factory's first call returned | established: 262,144 return 1 | 4.7 s (8.6 s elapsed) | 99 MiB |
| lz4-java 1.8.0 | baseline checker, one run | classes in their initial state | open: the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-reference-method:java.lang.ClassLoader.loadClass(Ljava/lang/String;)Ljava/lang/Class;@jdk-21.0.13 (java.lang.ClassLoader.loadClass(java.lang.String) at net.jpountz.xxhash.XXHashFactory.classInstance:166) (2,616 variables, 8,407 clauses) | 1.5 s (5.4 s elapsed) | 99 MiB |
| lz4-java 1.8.0 | transitions | classes in their initial state, under the stated environment | established: 262,144 return 1 | within the row below | |
| lz4-java 1.8.0 | transitions | after the factory's first call returned | established: 262,144 return 1 | 4.8 s (8.8 s elapsed) | 100 MiB |

- On Codec both arms decide both releases inside the envelope and agree. The baseline's proof of 1.14 is one propositional formula of 343,960 variables and 1,130,582 clauses, bounded by its unwinding; it found `history(code=65184)` on 1.13 and shrank it to 32768 in 71 runs. The transition arm takes between a sixth and an eighth of the CPU time and under half the memory, counts every failing selector, and leaves a relation that does not depend on the caller.
- On lz4-java the baseline stops in 1.5 s at the class lookup, and the transition arm decides the row with the same start only by assuming what that lookup does.
- The worker's own status word for the baseline on Codec 1.13 reads `open` in the collected record. It looked for the verdict under a word the checker does not use. The record's `verdict` (`violation`) and counterexample are the checker's, the table reads those, and the worker is corrected for later runs.

## Controls

Each control changes one instruction of one method in a copy of the release, keeps every name and the method's length, and goes through the relation, the cover and the original JVM on all 262,144 histories. The changed bytes are in each job's record.

| Release | Change | Where | The relation stops at | Selector cover | Original JVM | Noticed |
|---|---|---|---|---|---|---|
| Commons Codec 1.13 | none: the released archive | | | 196,608 return 1, 65,536 return -3 | 65,536 failed histories | counts agree: True |
| Commons Codec 1.13 | a reset that leaves the earlier tail live | `XXHash32.reset`, instruction at 11 | reset(live 1) | 262,144 return -2 | 262,144 failed histories | True |
| Commons Codec 1.13 | the copy that completes a stripe takes one byte fewer | `XXHash32.update`, instruction at 63 | update(live 1, length 15, offset 0) | stops: read of a dead cell [15] | 196,604 failed histories | True |
| Commons Codec 1.13 | the digest is widened with its sign | `XXHash32.getValue`, instruction at 189 | read(live 0, total at most 16) | 262,144 return -1 | 262,144 failed histories | True |
| Commons Codec 1.13 | the little-endian read shifts its second byte by nine | `XXHash32.fromLittleEndian`, instruction at 39 | update(live 0, length 16, offset 0) | 262,144 return -1 | 262,144 failed histories | True |
| Commons Codec 1.13 | caller and scalar compiled from other source | | | 2 return -1 |  | True |
| Commons Codec 1.14 | none: the released archive | | | 262,144 return 1 | 0 failed histories | counts agree: True |
| Commons Codec 1.14 | a reset that leaves the earlier tail live | `XXHash32.reset`, instruction at 11 | reset(live 1) | 262,144 return -2 | 262,144 failed histories | True |
| Commons Codec 1.14 | the copy that completes a stripe takes one byte fewer | `XXHash32.update`, instruction at 64 | update(live 1, length 15, offset 0) | stops: read of a dead cell [15] | 196,602 failed histories | True |
| Commons Codec 1.14 | the digest is widened with its sign | `XXHash32.getValue`, instruction at 187 | read(live 0, no stripe folded) | 262,144 return -1 | 262,144 failed histories | True |
| Commons Codec 1.14 | the little-endian read shifts its second byte by nine | `XXHash32.getInt`, instruction at 16 | update(live 0, length 16, offset 0) | 262,144 return -1 | 262,144 failed histories | True |
| Commons Codec 1.14 | caller and scalar compiled from other source | | | 2 return -1 |  | True |
| lz4-java 1.7.1 | none: the released archive | | | 262,144 return 1 | 0 failed histories | counts agree: True |
| lz4-java 1.7.1 | a reset that leaves the earlier tail live | `AbstractStreamingXXHash32Java.reset`, instruction at 53 | reset(live 1) | 262,144 return -2 | 262,144 failed histories | True |
| lz4-java 1.7.1 | the copy that completes a stripe takes one byte fewer | `StreamingXXHash32JavaSafe.update`, instruction at 75 | update(live 1, length 15, offset 0) | stops: read of a dead cell [15] | 196,602 failed histories | True |
| lz4-java 1.7.1 | the factory's self-check throws on equal digests | `XXHashFactory.<init>`, instruction at 243 | nowhere: the receiver is unchanged | premise unavailable | throws AssertionError | True |
| lz4-java 1.7.1 | the little-endian read shifts its second byte by nine | `SafeUtils.readIntLE`, instruction at 16 | update(live 0, length 16, offset 0) | 262,144 return -1 | 262,144 failed histories | True |
| lz4-java 1.7.1 | caller and scalar compiled from other source | | | 2 return -1 |  | True |
| lz4-java 1.7.1 | a false statement after the entry returned | | |  | the JVM run fails with the statement's own message | True |
| lz4-java 1.8.0 | none: the released archive | | | 262,144 return 1 | 0 failed histories | counts agree: True |
| lz4-java 1.8.0 | a reset that leaves the earlier tail live | `AbstractStreamingXXHash32Java.reset`, instruction at 53 | reset(live 1) | 262,144 return -2 | 262,144 failed histories | True |
| lz4-java 1.8.0 | the copy that completes a stripe takes one byte fewer | `StreamingXXHash32JavaSafe.update`, instruction at 75 | update(live 1, length 15, offset 0) | stops: read of a dead cell [15] | 196,602 failed histories | True |
| lz4-java 1.8.0 | the factory's self-check throws on equal digests | `XXHashFactory.<init>`, instruction at 243 | nowhere: the receiver is unchanged | premise unavailable | throws AssertionError | True |
| lz4-java 1.8.0 | the little-endian read shifts its second byte by nine | `SafeUtils.readIntLE`, instruction at 16 | update(live 0, length 16, offset 0) | 262,144 return -1 | 262,144 failed histories | True |
| lz4-java 1.8.0 | caller and scalar compiled from other source | | | 2 return -1 |  | True |
| lz4-java 1.8.0 | a false statement after the entry returned | | |  | the JVM run fails with the statement's own message | True |

- **The earlier witnesses hold again.** The reset that leaves the tail live fails at selector 0 with -2 on every release. The stripe-completing copy that takes one byte fewer fails at selector 49152 with -3 where the release returns 1 (Codec 1.14 and both lz4 releases); on Codec 1.13, which already fails every 16-byte history, the control is read at 17 bytes (selector 65537).
- **A missing crossing byte is caught twice.** The relation stops at the first update that crosses a stripe with a live tail, and the cover stops by itself at a read of a buffer cell past the live tail.
- **A signed final widening** stops the Codec relation at the first read. The kernel also checks that sign extension and zero extension differ at `0x80000000` (`widening_differs`).
- **A factory self-check that throws** leaves the receiver relation untouched and makes the warm premise unavailable: the derivation's only path throws `AssertionError`, as the JVM launch does.
- **A swapped helper and a replaced caller** are refused by digest: the binder holds each class a record read to the bytes of the release archive, and the caller to its registered class.
- **A false statement about the same returns** (`result == 0`) is refuted at selector 0 by the transition arm on every release, and the lz4 driver's own false statement after a return fails the JVM run. Selectors -1 and 262144 throw `IllegalArgumentException` at the caller's guard.

## What the relation covers beyond the registered family, and what it does not

The reviews qualify the registered family and nothing wider. The relation itself says more, and this is where it stops.

- Each of its shapes starts from an arbitrary related state, so the shapes compose: after any number of updates of at most 33 bytes each, at offset 0 or 1, with any seed, the receiver is related to the model's state for the concatenated input, and by the kernel's `lane_digest` and `total_digest` its read is the one-shot value (on Codec 1.13, by `length_test_digest`, when the total is not 16 and is under 2³¹). That composition is an argument on this page. No job checked it as a statement of its own.
- A single update of more than 33 bytes is not covered: the release's loop over whole stripes is run for one and two stripes, not proved for any number.
- Offsets other than 0 and 1, an input array that is the receiver's own buffer, the one-byte `update(int)`, lz4's `asChecksum()` view and use from two threads are outside the relation.
- A total past 2³¹ on Codec, or past 2⁶² on lz4-java, is outside the read shapes.

## Reviews and replay

| Comparison | Assessment | Parent to fix | Kernel job | Model | Applications |
|---|---|---|---|---|---|
| [apache/commons-codec](../../verification/projects/apache/commons-codec/releases/beafa49f88be397f89b78d125d2c7c52b0114006-af7b94750e2178b8437d9812b28e36ac87a455f2/assessments/stripe-boundary-codec/comparison.json) | `stripe-boundary-codec` | 1.13 `beafa49f88be397f89b78d125d2c7c52b0114006` to 1.14 `af7b94750e2178b8437d9812b28e36ac87a455f2` | [`20261214-013000-stripe-boundary-code-first-9fea6a9f`](../../verification/projects/apache/commons-codec/releases/beafa49f88be397f89b78d125d2c7c52b0114006-af7b94750e2178b8437d9812b28e36ac87a455f2/assessments/stripe-boundary-codec/runs/20261214-013000-stripe-boundary-code-first-9fea6a9f/model.json) | `c5c5d0e0b696`, 61/61 checked | parent `44eaf9fee6df`, fix `3a6a637fa32c`, both qualified |
| [lz4/lz4-java](../../verification/projects/lz4/lz4-java/releases/45639f68a3c46df4ddb17ec28ce05738272e3349-78eae489e8163e4df56735a79dd8ef9c4f4ec056/assessments/stripe-boundary-lz4-warm/comparison.json) | `stripe-boundary-lz4-warm` | 1.7.1 `45639f68a3c46df4ddb17ec28ce05738272e3349` to 1.8.0 `78eae489e8163e4df56735a79dd8ef9c4f4ec056` | [`20261214-014000-stripe-boundary-lz4-first-27454a7b`](../../verification/projects/lz4/lz4-java/releases/45639f68a3c46df4ddb17ec28ce05738272e3349-78eae489e8163e4df56735a79dd8ef9c4f4ec056/assessments/stripe-boundary-lz4-warm/runs/20261214-014000-stripe-boundary-lz4-first-27454a7b/model.json) | the same identity, 61/61 checked | parent `6a4eaec4f0a7`, fix `54797e24f309`, both qualified |

Each side of a plan names its release archive by digest, its premise, its read, the registration and the worker digest, and the collected record of each arm by job, collector digest and record digest. The lz4 plan names the earlier refusal of the MurmurHash3 model on the same pair (`h5-lz4-wrong-consumer`) as its previous review. It runs the kernel itself: inside a run there is no published Codec review to take the validated model from.

From the repository root:

```sh
codec=verification/projects/apache/commons-codec/releases/beafa49f88be397f89b78d125d2c7c52b0114006-af7b94750e2178b8437d9812b28e36ac87a455f2/assessments/stripe-boundary-codec
lz4=verification/projects/lz4/lz4-java/releases/45639f68a3c46df4ddb17ec28ce05738272e3349-78eae489e8163e4df56735a79dd8ef9c4f4ec056/assessments/stripe-boundary-lz4-warm

# Read what is registered and collected. No job runs.
python3 jobs/lean.py find --algorithm xxh32
python3 jobs/lean.py plan "$codec/plan.json"
python3 verification/experiments/proof-follow-ups/stripe_tables.py
( cd llm-dlc/tools && python3 -m unittest test_stripe_application )

# Run it again, as jobs under the same envelope: the 14 arms, then the kernel and both bindings of each plan.
python3 jobs/pipeline.py submit --manifest verification/experiments/proof-follow-ups/stripe.manifest.json
python3 jobs/lean.py submit "$codec/plan.json" --replica
python3 jobs/lean.py submit "$lz4/plan.json" --replica

# After the landing, from the integration checkout: publish, then read the reviews.
python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/apache/commons-codec/compare/beafa49f88be397f89b78d125d2c7c52b0114006...af7b94750e2178b8437d9812b28e36ac87a455f2 --assessment stripe-boundary-codec
python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/lz4/lz4-java/compare/45639f68a3c46df4ddb17ec28ce05738272e3349...78eae489e8163e4df56735a79dd8ef9c4f4ec056 --assessment stripe-boundary-lz4-warm
python3 jobs/lean.py show "$codec"
python3 jobs/lean.py show "$lz4"
```

The arm jobs need the prepared inputs of brief 12's setup (readiness `dc3926ea3d90` for the transition, controls and prologue arms, `06e8d8264ad7` for the baseline checker and the kernel). A replica of a plan runs the kernel again and binds the same collected arm records; new arm records need a new plan, which [`stripe_plan.py`](../../verification/experiments/proof-follow-ups/stripe_plan.py) writes.

## Cost

| Work | Jobs | CPU time | Elapsed, summed | Peak memory |
|---|---|---|---|---|
| Arms: transition, baseline, controls and prologue on four releases | 14 | 131 s | 477 s | 271 MiB (the baseline on Codec 1.14) |
| Kernel and both bindings, Commons Codec | 1 | 13.5 s | 17.4 s | 3.0 GiB |
| Kernel and both bindings, lz4-java | 1 | 10.3 s | 13.8 s | 3.2 GiB |
| Readiness resolution for the baseline checker and the kernel | 1 | the watcher's | | |

Every arm stayed far inside 1 CPU, 4 GiB and 600 s: the longest took 63.7 s elapsed. The runner's own preparation of each job, an export of the source tree, took longer than the jobs. Before registration the work used capped probes only: Lean compiles of a few seconds each, two kernel checks of the whole recipe (10 s and 14 s) and one baseline run of 31 s. What the session itself cost is in the run's record.

## Left open, and for the user

- **Publish the two reviews after the landing** ([VF-NEW-proof-follow-ups-3-review-publication][pub]). The same entry records what the run met on the writer-managed line: nothing drains review intake, a plan inside a run cannot reuse a model from a review of the same run, and collected results reached this run only by merging the canonical line into its own, twice, with no conflict.
- **VF-118 stays open as a strict result.** Its entry has what this run adds and what would close it.
- **Nothing to file upstream.** Codec's 16-byte boundary is what 1.14 changed, and no defect was found in lz4-java 1.7.1 or 1.8.0 on the registered family. Filing is the user's call in any case.
- **The transition checker is trusted and unproved.** What would justify more: a need to rely on it without the JVM's count beside it. A second executor, or one that emits a checkable trace, would take it out of the trusted base.
- **One update of more than 33 bytes is outside the relation.** A proof of the release's stripe loop for any number of stripes would lift that, and with it arbitrary inputs in arbitrary chunks. It is worth a brief only if a caller needs it.
- **The kernel jobs peak at 3.0 and 3.2 GiB of their 4 GiB limit**, against the 2 GiB that `jobs/lean.py` writes as their estimate. A larger bridge module would not fit.
- **Elapsed times are not comparable across rows.** The worker pins itself to the lowest CPU it is given, so arms that ran together shared one CPU. The CPU times are each job's own. A later comparison should take its CPU from the runner.
- **Development runs came before the registration.** The checker and its controls were written against these four releases, so their results were seen before `stripe.json` was committed; the registration says which. The predictions are the landed JVM censuses, and the baseline arm had none. The registered jobs are the first runs under the envelope.
- **The arm batch's job ids begin with 09:00**, a time written before its submission at about 00:50 UTC. Each job's receipt has the time it ran.
- **Two tests fail in this workspace for reasons of the run, not of the change**: `jobs/test_script_inventory.py` until a landing renders the inventory for the run's new scripts, and one case of `llm-dlc/tools/test_review_phase.py`, which `brief_queue.py` refuses inside a run's loop.

