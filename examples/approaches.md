# Verifying Java below the source: approaches

Status: brainstorm / research plan. Each approach names the tools that
[`setup/ubuntu/install.sh`](setup/ubuntu/install.sh) installs for it.

## Starting point

Anthropic and Theorem ([LLM-assisted formal verification at scale](https://www.anthropic.com/research/formal-verification),
Oct 2026) proved that 239 OSS-Fuzz entry points in 123 libraries never crash on any input under 64 MB.
They did not verify source code. They verified **compiled RISC-V binaries** against a Rocq model
of a Linux process ([theorem-labs/rocq-linux-process-semantics](https://github.com/theorem-labs/rocq-linux-process-semantics)).
Claude wrote the proofs, and the Rocq kernel checked them. The pipeline:

1. Take an existing fuzz target, an entry point where any crash is a bug.
2. Compile it to a static riscv64 binary.
3. Generate the statement from three parts: the binary, the ISA and OS semantics, and "halts with status 0 or 2".
4. An agent writes the proof. When a proof is blocked by a real bug, the agent patches the code and the statement is regenerated.

Three properties of that design are worth copying for the JVM:

- **The fuzz harness is the spec.** No one writes a spec by hand. "This test never fails, on all inputs" is the theorem.
- **The artifact you ship is what you prove.** Verifying a binary sidesteps trust in the compiler. The trusted base is the semantics, the kernel checker, and the hardware.
- **Proofs about shared code are reusable.** Runtime and library code shared across targets is proven once and reused, the way Mathlib is.

[OSS Verify](https://github.com/theorem-labs/oss-verify) already accepts `language: jvm`. It supports
halts statements only, and notes that "JVM binaries are not byte-reproducible yet". How it turns a JVM target into a
riscv64 binary is not documented publicly. That open question shapes several approaches below.


## Exhaustive integer domains on a JVM

`python3 examples/tools/build.py ID --finite-domain` checks a frozen static entry with one Java int parameter, an int or long result and a bounded integer guard. It extracts a covering interval of up to 4,096 values from mandatory top-level comparisons, then runs the full Java guard and assertion at every point. Each point gets a fresh application class loader on the revision's ordered dependencies. The execution records the exact JDK and the process-wide settings. An adapter also needs agreement with independent direct JVM observations across its declared table.

Each task writes its own observations, timings and byte identities under the batch in `records/finite-proofs`. A separate fresh JVM must reproduce a refutation on the named entry. `python3 examples/tools/targets/workflow_handoff.py handoff ID --markdown` shows this bounded JVM evidence alongside the native search. Examples 314, 319 and 325 exercise exceptional array state, operation histories and compiler lowering.

`python3 examples/tools/build.py ID --native-selectors TASK[,TASK...]` checks a static `(int) -> int` property with the assertion `result == 1` on its original prepared classpath. The checker derives a covering signed interval from the guard. It inspects the compiled admission predicates and verifies that each specialized method passes its exact constant directly to the frozen entry. Every admitted selector must have a complete strict native proof to establish the claim. One native counterexample suffices when it also reproduces on the original JVM entry. The handoff links the checker output, bytecode and coverage for each result. Examples 339 and 345 use this route on upstream library JARs.

A selector run writes two files for each admitted selector, `calls/KEY/cases/p17/native.json` and `stderr`: 5,730 files in one folder for one claim of example 359. At its end the run replaces each `cases/` folder with `cases.tar.gz` beside it, holding the same bytes under the same names (`python3 examples/tools/targets/case_pack.py pack ID` does the same for a record left loose), and the validator reads a case from the folder or from the pack, comparing its digest either way. A result's `raw` path keeps naming the case as the run wrote it. `sync.py check` reports a `cases/` folder of more than 50 loose files as an error that names this command, and warns when an example's `records/` passes 2,000 files or one of its folders 1,000 entries (`case_pack.py budget`). Nothing is fetched to check a packed record; `case_pack.py verify ID --against DIR` compares one with an unpacked copy, such as the sealed original that `python3 llm-dlc/tools/artifacts.py fetch` restores.

`--array-induction CONTRACT` checks a compiled loop's entry, back edge, frame, return and termination obligations for every legal Java array length. Its retained SMT query includes the signed index arithmetic and an arbitrary heap observation. The method is the library's ([`lib/python/jvm_array_induction.py`](../lib/README.md#array-induction)), and `--compare` proves a contract again without writing to the example and says whether the stored result is repeated. `--monitor-histories CONTRACT` explores the selected synchronized Java operations and compares all completed two-thread histories to a sequential oracle. Examples 336–337 and 342–343 record their array and scheduling bounds.

For a native property task, `checkedLemmas` names a local helper contract. The run binds its digest and checks the helper at the caller's bounds. A caller proof using it must state the proved summary. This permits comparing strategies for the same source claim and revision. [Measured recursive callers](331-floor-tiling-proof-reuse/records/reuse/comparison.json)

## What "crash" means for Java

Memory safety is mostly given on the JVM, so a Java statement must say something else. Candidates, weakest first:

| Statement | Meaning for `fuzzerTestOneInput(byte[])` (Jazzer) |
|---|---|
| **Halts** | Terminates within a fuel or step budget on every input below N bytes |
| **No uncaught throwable** | No `RuntimeException` or `Error` escapes, so no NPE, AIOOBE, CCE, ArithmeticException, or `AssertionError` from `assert`/`abort` |
| **No resource blowup** | Heap and stack stay within budget, so no `OutOfMemoryError` or `StackOverflowError` |
| **Functional** | Output agrees with a reference model, such as RFC conformance in the zlib case study, or a Cryptol or Lean spec |
| **Protocol** | Each node's handler refines an action of a TLA+ or P spec (see level D) |

## Level A: source (baseline for comparison)

| Approach | Tools |
|---|---|
| JML contracts proved deductively | KeY (installed). OpenJML has no ARM64 build. |
| Write in Dafny, verify, compile to Java | Dafny |
| Pluggable type systems (nullness, units, locks) | Checker Framework, as a Gradle dependency |

These are useful as a control group: the same function verified at the source level, then at levels B and C.
That makes it easy to show what each lower level adds, and what it costs.

## Level B: JVM bytecode

### B1. JVM bytecode semantics in a proof assistant (the flagship)

This mirrors the post directly, with Theorem's RISC-V semantics replaced by a **JVM bytecode semantics**:

```
.class --(ASM/SootUp exporter, Gradle task)--> Lean terms --+
JVM semantics (Lean, written with Claude) --------------------+--> theorem: ∀ input < N bytes, no uncaught throwable
Jazzer harness ("this fuzz test always passes") --------------+         proof: Claude; checked by the Lean kernel
```

- **Language: Lean 4.** It installs cleanly on ARM64, and it gives an executable semantics for free, which B2 needs.
  The semantics can also be written in Rocq to share infrastructure with Theorem's process model (`install.sh rocq`).
- **Start small:** int and long arithmetic, arrays, objects, static and virtual calls, exceptions, and `java.lang` stubs.
  Grow the subset as demos need it.
- **Lower trust:** class files are imported by a small, auditable exporter. Lean never trusts `javac`.
- **Language-agnostic:** one bytecode semantics covers Java, Kotlin, Scala and Clojure. Source verifiers cannot.

### B2. Validate the semantics against real JVMs

A proof is only as good as its semantics. The post's answer was empirical:
their Rust Python interpreter matched CPython on 99.95% of 1.7M random programs,
and Claude-written x86 semantics turned up hundreds of errors in the official docs. For the JVM:

- Make the Lean semantics executable, and run it as an interpreter on generated class files.
- Generate class files with ASM, or let **Jazzer** mutate them guided by coverage of the Lean interpreter.
- Compare observable behaviour with HotSpot, OpenJ9 and GraalVM.
  Every disagreement is a bug in the semantics, in a JVM, or in the JVMS text.

### B3. Reuse existing mechanized JVMs

| Model | Notes |
|---|---|
| **Jinja / JinjaThreads** (Isabelle AFP) | Source and bytecode semantics, a verified compiler, and the Java Memory Model. Install with `install.sh isabelle`. |
| **ACL2 M1–M6** (J Moore) | M6 executes real class files. Install with `install.sh acl2`. |

Question for these: is it cheaper to extend one of them than to write B1 from scratch with Claude?

### B4. Bytecode to an intermediate verification language

Lift bytecode to an intermediate representation, and let an existing verifier generate verification conditions:

- `.class` → SootUp Jimple → **Boogie** (the approach of the *ByteBack* research tool) or Why3.
  Boogie and Dafny are installed.
- **SAW** `jvm_verify`: proves that bytecode is equivalent to a Cryptol spec, which suits crypto and codecs.
  SAW only ships x86-64 Linux builds, so on ARM64 it has to run under emulation (qemu binfmt is installed).

### B5. Model checking and bounded checking of bytecode

| Tool | What it checks |
|---|---|
| **JBMC** (installed with CBMC) | Bounded model checking of bytecode for exceptions and assertions, with an SMT backend |
| **Java PathFinder** | Explicit-state model checking of thread interleavings: deadlocks and races. Built per demo. |
| **Lincheck** (Gradle dependency) | Linearizability of concurrent data structures |

These give fast, cheap counterexamples. Run them before attempting a B1 proof.

Findings (October 2026): JBMC 6.11 does not handle pattern-matching bytecode as it ships. It treats the `typeSwitch`
invokedynamic of a pattern `switch` as an unknown value, so it reports spurious failures, and it has no models for
`List.of`, `List.copyOf` or record `equals`. A bytecode pre-pass that lowers `typeSwitch` to `instanceof` chains is a
prerequisite for state machines like `OrderLifecycle`. Plain arithmetic, branches and exceptions in Java 25 class files
work, and `java.lang.Math` works when its real bytecode is put on JBMC's classpath instead of its models; B9 relies on that.

### B8. Behavioural contracts (POC in [`tools/contracts`](tools/contracts/README.md))

Treat verification as a contract that changes only when the developer intends it to. For a method, the contract is
the outcome of every input, derived from the bytecode and checked in. The build fails on any drift, and the pull-request
diff of the contract shows reviewers each changed case. The proof has three steps:

1. Purity is proved from bytecode, by a closed-world walk through sealed hierarchies with a small trusted JDK list.
2. The input domain is derived from types: enums, booleans, records and sealed interfaces are finite.
3. Every input is executed.

It runs in `./gradlew check` and emits SARIF for GitHub and SonarQube. On Box Office it caught a refactor that changed
null handling, which the agent that wrote the refactor believed was equivalent ([examples 001 to 005](README.md)). On Crosscut
it catches a transaction rollback rule rewritten without its `Error` half ([025](025-transaction-that-commits-after-an-error/README.md)) and a circuit breaker that closes on
its first good probe ([026](026-half-open-breaker-that-closes-on-the-first-good-probe/README.md)), each as a one- or two-line diff of the contract. On Mica, a JVM's own kernels, it catches
a type checker that lets an uninitialized object pass as an `Object` ([038](038-verifier-object-fast-path-accepts-uninitialized-objects/README.md), two of 289 pairs) and an access control
without the receiver rule for `protected` ([039](039-protected-access-without-the-receiver-rule/README.md), one of 120 cases), and shows JEP 181's nestmate access as a four-line
diff ([040](040-nestmate-private-access-reviewed-as-a-contract-diff/README.md)).

### B9. Regression verification (POC in [`tools/contracts`](tools/contracts/README.md#regression-verification-methods-with-unbounded-inputs))

The same contract idea for methods whose inputs are not finite, such as a `long` price and an `int` seat count. The
statement is "the new bytecode behaves as the old bytecode on every input, except the inputs the developer declared
as changed", and it is proved with JBMC (B5) rather than by execution: both versions are compiled into one program,
a generated harness asserts the statement, and the solver either proves it or produces an input on which the two
versions differ, which the tool replays on both versions: jvmcontract in its own bytecode interpreter, the Box
Office Java verifier on the JVM. A result records which in its `replay` field, and how the checker ran in `search`. The developer's declaration (`seats >= 8`, say) is Java, so it is
checked by the compiler and committed with the change as its scope. This is the "measure the patch" idea of the post:
prove how few inputs a change touches. [Examples 006 to 008](README.md) show a rounding refactor refuted, a feature
proved confined to its declared inputs, and a declared scope shown to be wrong; [027](027-switch-rewrite-of-the-retry-policy-drops-the-unlisted-5xx/README.md) refutes a switch
rewrite of a retry policy that drops the 5xx statuses it did not name. On Mica, [035](035-nan-compared-with-equals-turns-fcmpl-into-fcmpg/README.md) refutes a NaN check
written as `== Float.NaN` with a NaN witness (floats are bit-vectors to the solver), [036](036-switch-lowering-costs-in-int-overflow-on-wide-labels/README.md) refutes javac's
switch-lowering heuristic computed in `int`, and [037](037-table-size-rewritten-with-leading-zeros-proved-equal/README.md) proves the JDK 11 rewrite of `tableSizeFor` equal to the
JDK 8 one on all 2^32 inputs, with the JDK's own bytecode of `Integer.numberOfLeadingZeros` in the proof. On Crosscut, [120](120-retry-after-rewritten-around-unchanged-refill-helpers/README.md) proves a
rewrite of a `Retry-After` kernel around two unchanged refill helpers in a second where the proof had not finished in a minute: a callee both
versions call unchanged is taken as one function in both, so the solver relates how the versions use it and never sees its 64-bit division.
A helper that changed is taken as one function too when a proof of its own says its two versions agree: with a proof cache
(`approach.cache`, the tool's `--cache`, a fresh directory under the build), the tool's own checker proves a changed pure helper of the target
first, over every input, and names that proof by its claim key among the caller's assumptions; a helper whose proof fails stays as written
([proved-helpers](README.md#tag-proved-helpers): [160](160-a-refill-helper-rewritten-as-whole-periods-proved-once-and-one-function-in-its-caller/README.md)
and [161](161-a-refill-helper-aligned-to-the-clock-s-grid-refuted-alone-and-its-caller-sends-a-client-back-early/README.md)).
A signature change is a relation between the versions rather than a difference: on Quorum, [121](121-tie-break-parameters-grouped-by-kind-proved-under-the-reordering/README.md) proves a
tie-break whose parameters were regrouped and whose body became a comparison chain equal to the previous version called with the arguments in their old order
(`previousArguments`, the tool's `--before-arguments`; a method renamed or moved is named with `--before-target`).
A result that changed its type or meaning is related to the previous one by a stated relation that takes the place of equality
(`resultsAgreeWhen`, the tool's `--results-agree-when`): on Crosscut, [123](123-cache-expiry-as-the-time-left-proved-expired-exactly-when-none-is-left/README.md) proves a
cache's expire-after-write boolean turned into the time left expired exactly when none is left, and [122](122-cache-expiry-in-milliseconds-left-expires-entries-in-their-last-millisecond/README.md)
finds the same rewrite in milliseconds expiring entries that have a fraction of a millisecond to go.
A method over integers can be checked by the tool's own bounded model checker instead of JBMC (`approach.engine: native`, the tool's `--engine native`),
which explores the harness path by path with a bundled SAT solver and looks for a violating input in the same small ranges first: on Crosscut,
[124](124-partitioner-rewritten-with-floormod-moves-every-negative-key/README.md) refutes a partitioner rewritten with `floorMod`, the
witness found in the second stage of the search because every non-negative hash agrees, and
[125](125-jwt-skew-moved-to-the-clock-proved-equal-by-the-tools-own-checker/README.md) proves a JWT validator's skew moved from the
window to the clock, under the module's precondition as the scope, in a fraction of a second. On the token bucket's refill, each path
carrying a model of its condition so that a branch costs the checker one solver call,
[132](132-a-refill-that-counts-periods-from-the-epoch-credits-a-token-for-a-nanosecond/README.md) finds the whole periods counted from
the epoch crediting a token for a nanosecond, within the module's precondition, and
[133](133-a-refill-capped-by-the-room-left-proved-equal-within-the-modules-precondition/README.md) proves the sum capped by the room
left equal to the capped sum there, with the overflow outside it shown when the scope is left out.
A method of a record whose components are primitive, or one taking or returning such a record, is proved on the components: the harness
builds the record from them in each version through its constructor, so that an input the constructor rejects is outside the statement and the
proof is over the record's invariant. On Crosscut, [126](126-backoff-loop-replaced-by-a-shift-overflows-on-the-records-components/README.md)
refutes a backoff's doubling loop replaced by a shift, on the receiver `Backoff[baseMillis=1, capMillis=1]`, and
[127](127-backoff-loop-replaced-by-a-guarded-shift-proved-equal-on-the-records-components/README.md) proves the same rewrite with the shift
kept short of overflow equal to the loop (`approach.unwind` raises the unwinding bound for the loop's turns).
A static method that became a method of a record, or took one as a parameter (an "introduce parameter object" refactor), is related to its previous
version by `previousArguments` over the components, `this.start, this.size, failedIndex`: the record is built in the new version only and the
previous version gets the components. On Crosscut, [128](128-batch-commit-made-a-records-method-loses-the-failed-index-check/README.md) finds a batch
commit's guard moved into the record's constructor without the part about the failed index, which was never a component, and
[129](129-batch-commit-made-a-records-method-proved-equal-on-the-batchs-components/README.md) proves the same refactor with the check kept.

A record whose components changed (one added, removed or retyped), or a record's method made static, is related to its previous version by building the
previous record from the new parameters, with a constructor call first among the expressions of `previousArguments`:
`new Backoff(this.baseMillis, this.capMillis), attempt`. The previous record is built under `before/` in the same handler as the new one, so an input
either constructor rejects is outside the statement. On Crosscut, [130](130-backoff-with-a-multiplier-counts-a-negative-attempt-down-to-the-cap/README.md)
finds the negative attempt a backoff that gained a multiplier counts down to the cap, and [131](131-backoff-with-a-multiplier-proved-equal-to-the-doubling-record-for-a-multiplier-of-two/README.md)
proves the same change with the loop kept counting up, both with the multiplier of two as the scope of what was not meant to change.
A record *result* whose components changed, or a result that became a record, is related by `resultsAgreeWhen` over the components,
`previous.startNanos == result.startNanos && previous.count == result.count`, each record's components read into the relation. On Crosscut's
request counter, [134](134-a-window-counter-that-advances-by-one-window-leaves-its-start-behind-a-quiet-client/README.md) finds the counter
record, given a previous window's count, advancing by one window where the request fell two or more ahead, and
[135](135-a-window-counter-with-the-previous-count-proved-equal-on-the-start-and-the-count/README.md) proves the start and the count of the
counter with the previous window's count equal to the fixed window's, on every input.
The tool's own checker leaves a division to the solver under what holds of every division and builds its circuit only where a model got it
wrong, and does not wait for the solver on a branch side it cannot decide in the time its calls took so far: on the same counter,
[136](136-a-window-start-aligned-by-masking-opens-a-window-per-request-unless-the-window-is-a-power-of-two/README.md) finds the window's start
aligned by a mask opening a window per request on a window of three, and proves the mask unchanged on power-of-two windows when that is the
scope, and [137](137-a-window-start-aligned-by-a-mask-on-power-of-two-windows-and-by-the-remainder-elsewhere-proved-equal/README.md) proves the
mask on power-of-two windows with the remainder elsewhere equal on every input in half a second, where JBMC does not finish in a minute.
A multiplication is left to the solver the same way, and a quotient times its divisor is the dividend less the remainder, so
[138](138-a-window-start-computed-as-the-window-s-index-times-its-length-proved-equal-to-the-remainder-form/README.md) proves the start
computed as the window's index times its length equal to the remainder form in a tenth of a second, the division identity neither engine
proved in a minute before, and [139](139-a-window-index-held-in-an-int-refuses-every-request-after-two-billion-windows/README.md) finds
the same index held in an `int` wrapping two billion windows in, where the record's constructor refuses the negative start.
Arrays of primitives are in its fragment too, a cell per index up to the bound, read by a choice among the cells and written by a
conditional update of each: on Mica's `lookupswitch` bisection,
[140](140-a-half-open-bisection-that-answers-the-empty-table-first-throws-for-a-key-above-the-last-match/README.md) finds a half-open
rewrite that answers the empty table first and then reads past the end of a one-match table for a key above its match, and
[141](141-a-lookupswitch-bisection-rewritten-half-open-proved-equal-to-the-closed-form-on-every-sorted-table/README.md) proves the
half-open form equal to the closed one on every strictly sorted table of up to eight matches in two seconds, where JBMC's formula over
the symbolic array takes a hundred. Once a search has grown past a few hundred paths, the checker merges the paths that meet after an `if` or at a loop
header into one, keeping the models of each, so a loop whose body branches three ways is a few paths per iteration rather than
their product: the ASCII fast path of
Mica's constant-pool encoder, which JBMC could not finish at the default bound in 2.8 GB, is
[142](142-an-ascii-fast-path-for-the-constant-pool-encoder-proved-equal-to-the-previous-version-at-bound-eight/README.md), proved equal
to the previous version in 7 s and 76 MB, and
[143](143-an-ascii-fast-path-that-admits-u0080-writes-it-in-one-byte-which-the-properties-allow/README.md), the same fast path off by one
at the top of ASCII, refuted on a one-character string where the encoder's properties hold of both versions.
A scope can leave a proof nothing to cover, and the tool says so: a statement that skips inputs before the calls is
probed with its calls replaced by the assertion's failure, and when that too is proved no input in the domain reaches
the calls. [144](144-a-short-table-scan-declared-as-the-intended-change-whose-proof-covers-no-table-at-the-default-bound/README.md)
declares a short-table scan as the intended change, `matches.length <= 8`, and at the default bound of eight on the
arrays is verified vacuously, with the line that says it; [145](145-the-bound-raised-past-the-scan-limit-the-bisection-proved-unchanged-on-the-tables-the-scope-admits/README.md)
raises the bound to twelve (`approach.maxArrayLength`) and proves the bisection unchanged on the tables the scope admits.

### B10. Capability contracts (POC in [`tools/contracts`](tools/contracts/README.md#capability-contracts-what-a-module-can-do))

A different property under the same lockfile-and-diff workflow: what a module is *able to do*. From the compiled
classes, list every call to a JDK entry point that reaches beyond pure computation (the clock, randomness, files, the
network, processes, environment, threads, reflection, class loading, native code, serialization, JNDI, scripting),
grouped by capability, together with the libraries the module calls. Check it in; fail the build when it changes.
The claim is one of absence: bytecode that never names the entry points of a capability cannot exercise it, and the
ways around that (reflection, method handles, class loaders, native code) are capabilities on the list themselves.
It is a sound closed-world check, not a heuristic, and it is cheap. [Example 009](009-codec-loads-classes-named-by-payload/README.md) catches a codec that
starts loading classes named by Kafka payloads, the mechanism of the Jackson deserialization CVEs, with no CVE database;
[028](028-retry-that-sleeps-on-the-caller-thread/README.md) catches a `Thread.sleep` added to a retry policy that was pure so that it could run on any thread;
[041](041-math-intrinsics-through-method-handles-give-the-interpreter-reflection/README.md) catches a bytecode interpreter that starts resolving host methods by a name from the guest's constant pool.

### B11. Property proofs (in [`lib/`](../lib/README.md#how-a-property-proof-works))

A property check asks whether a method meets a stated guarantee for every input in the declared domain,
within the given bounds. The guarantee can be a postcondition, a law or a rule about when the method throws.
For example, a developer can bound a retry delay with `result >= baseMillis && result <= capMillis` in
`properties.contract`. A generated bytecode harness assumes the precondition, calls the method and checks the property.

The B11 label alone does not tell you what was covered. Read the [record of the attempt](../lib/README.md#proof-output)
for the engine, assumptions and outcome. In [338](338-commons-io-bom-reset/receipts/bytes-fix/20261120T195057Z-abe53116/result.json)
the native checker proved the byte claim on the fix for codes 0 through 35. In [015](015-rounded-half-is-not-a-majority/result.json)
JBMC found a counterexample at `n = 2` and the interpreter confirmed it. A check can also leave the question
open or stop without a verdict.

[Examples 015 to 018, 022 and 071](README.md) prove quorum intersection, backoff
bounds, the monotonicity and symmetry of a hybrid logical clock, the antisymmetry of last-writer-wins and the election
restriction of Raft's vote rule, and refute five plausible rewrites of them. [Examples 023, 024 and 031 to 033](README.md) do the same for a Kafka partitioner, a
JWT validator's clock skew, a token bucket's refill, a batch listener's commit and a cache's expiry. [Examples 034, 044
and 045](README.md) state three sentences of the JVM specification as properties: `idiv` by -1 negates (so
`Integer.MIN_VALUE / -1` returns the dividend without an exception), no byte of a modified UTF-8 constant is zero, and the
bisection of a `lookupswitch` stays in bounds for every size a `Code` attribute allows, which is the assumption that makes
`(low + high) / 2` safe there and nowhere else. [Examples 046 to 048](README.md) quantify over arrays, in JML's syntax
(`\forall int i; 0 <= i && i < a.length; ...`), which the tool compiles to loops in the harness: the full correctness of
the `lookupswitch` bisection on every sorted table up to a bound, which entry of an exception table a thrown exception
reaches, and that no byte an encoder writes is zero or in `0xf0` to `0xff`, read from the buffer after the call.
[Examples 049 to 052](README.md) use JML's generalized quantifiers, `\sum`, `\num_of` and `\max`, which fold a value over
the range: the stack map frame offsets as `k` plus the sum of the deltas (with a law stated by calling the reader on the
previous frame), the length of a `Code` attribute, constant pool numbering around a `long`, and `max_stack` as the largest
prefix sum, a `\max` over a `\sum`. The refuting inputs of 050 and 051 are shrunk by the tool, which runs the harness
class in its own interpreter on smaller inputs until none fails, so the witness on the page is one nested attribute of
length zero, and one `long` constant at position 0. [Examples 053 and 054](README.md) declare the exceptional behaviour,
as JML's `signals` clause does: `throws: ArithmeticException when divisor == 0` says that the method throws exactly
there and returns everywhere else, and the prover covers both paths, so that an `idiv` which drops its zero check is
proved to throw where the check did, and a class file check which rejects a handler range ending at `code_length` is
refuted on a method of one byte. Until then the exception was assumed away (`assume: divisor != 0`), and the
exceptional path was the tests' alone.
[Examples 055 and 056](README.md) state what a method that writes into an array did to it, against what it received,
with JML's `\old`: `(\forall int i; result <= i && i < out.length; out[i] == \old(out[i]))` is a frame condition, the
bytes past what the encoder wrote are as they were, which refutes an encoder that zero-terminates the string into the
caller's buffer; and `keys[j] == \old(keys[i]) && offsets[j] == \old(offsets[i])` under a `\forall` and an `\exists`,
with the keys sorted, is an in-place sort proved a permutation that keeps each offset with its key, which refutes a
sort whose comparison is a difference, on two keys just over 2^31 apart. The harness copies the arrays before the
call, as long as the bound on them, and the block sets the unwinding bound a sort of four pairs needs (`unwind: 5`).

A method may have several properties, as `VoteRule#grant` in 071 has three. Each is proved in its own harness and
recorded with its own outcome and evidence, and the change passes only when every one holds: one refuted property
fails it, and one the prover could not decide leaves it unverified, while the others' results stay on the page
([`examples/README.md`](README.md#run-an-example)).

A limit found while writing them: JBMC's SAT backend proves linear arithmetic, comparisons, shifts and a single
division quickly, and gets stuck on identities between divisions and multiplications, such as "the parts of an
amount split `n` ways add up to the amount" with `floorDiv` inside a loop, which did not finish in four minutes.
Properties of that kind need an SMT backend or a deductive prover (level A), and are better stated as laws the
solver can check without reasoning about division.

### B12. Boundary contracts (in [`lib/`](../lib/README.md#how-a-boundary-contract-is-checked))

The lockfile idea applied to the part of a Spring Boot service that is not in its control flow. The framework
enters a service through annotations (`@PostMapping`, `@KafkaListener`, `@Scheduled`, `@EventListener`, `@Bean`,
`@ConfigurationProperties`) and through the keys of `application.yaml`, and what it promises to do around each entry is an annotation too (`@Transactional`,
`@PreAuthorize`, `@Valid`, `@Cacheable`, `@Async`, `@Retryable`), applied by a proxy in front of the bean. No unit
test exercises a proxy, so a dropped guard, a widened route, a changed rollback rule or a new scheduled job is
invisible until production. The tool reads the `RUNTIME` annotations from the class files and writes them out as one
contract per module: a block per bean, a line per entry point with its route composed from the class and method
mappings, the handler's signature with its parameter annotations, and the advice on it, checked in and diffed on
every build like the other contracts.

The same reading finds where an annotation does not do what it says, which is the class of Spring bug that expert
developers know by name and still ship: a `@Transactional` or `@PreAuthorize` method called on `this` from the same
bean (the call never reaches the proxy; found by a walk back over the bytecode to the receiver, lambdas included),
advice on a private, static or final method or a final class (the CGLIB proxy cannot intercept it), a `@Transactional`
method whose declared checked exception commits (Spring rolls back on unchecked exceptions only, unless `rollbackFor`
names it), an `@Async` method whose non-`Future` result is lost, a `@Cacheable` method returning nothing, and
constraints on the parameters of a method that is neither a request handler nor on a `@Validated` bean, or on a
non-public method of one, a request body whose type carries constraints taken without `@Valid`, and a `@Valid` or
`@Validated(G.class)` on a body with constraints in groups it does not validate, a handler parameter that cannot bind
to the request (a `@PathVariable` whose name is a variable of no template of its route, a name the compiler did not
record for a binder that needs one, a `required = false` binder on a primitive), two handlers whose routes match
the same requests, an exception of the module's own that a route can throw and nothing turns into a response (no
`@ExceptionHandler` takes it, no `@ResponseStatus` on it: a 500), and two `@ExceptionHandler` methods for one type in
one advice. Each is a `!` line in the contract, so introducing one changes the contract and the pull request
shows it.

Then what switches each kind of annotation on: `@Scheduled` needs `@EnableScheduling`, `@Async` `@EnableAsync`,
`@Cacheable` `@EnableCaching`, `@PreAuthorize` `@EnableMethodSecurity`; `@Transactional`, `@KafkaListener` and method
validation are switched on by an auto-configuration when its conditions hold, `@Valid` by a Bean Validation provider
on the class path. The activation block names, per family the module uses, the configuration that carries the switch
and how it is reached (local, imported, scanned, auto-configured), from the component scan, the `@Import`s, the nested
configuration classes and the auto-configuration imports on the class path, with Boot's class-path conditions
evaluated. A family nothing enables is a `!` line naming the nearest miss: the switch on a class that is not a
component, outside the scanned packages, or on an auto-configuration whose condition fails. The code compiles, the
context starts and the tests pass without the switch; in the contract it is a changed line.

After the beans, the configuration keys, cross-checked three ways: what the classes read (`${...}` placeholders in
any annotation, `@ConfigurationProperties` fields under their prefix, `@ConditionalOnProperty`,
`environment.getProperty` with a constant), what the application files set (`application.yaml`, profile files and
`---` documents), and what the configuration metadata on the class path declares, which every Spring Boot starter
carries with types and deprecations. Names are compared in Boot's relaxed form. Each key is a line with its type,
the value per profile, and who reads it; a key set in a file that nothing binds (the typo, with the nearest known
key named), a key Boot has deprecated, a value not of the key's type (`int`, `Duration`, an enum's constants) and a
placeholder default that is not are `!` lines. Tests do not run with the production profile, and a missing key
quietly takes its default, so none of these fails a build; in the contract each is a changed line.

Then come the wire types: the JSON shape of every request body, response body and message type
reachable from the module's handlers, listeners and Jackson-annotated classes, as Jackson will encode it (record
components, public getters and fields, `@JsonProperty` names, a naming strategy, `@JsonInclude`, enum constants,
`@JsonTypeInfo` placement and each subtype's id). The bytes are what the other side depends on, and a renamed
component, a dropped `@JsonSubTypes` entry or a new enum constant changes no signature and passes every test that
encodes and decodes with the same classes: in the contract it is a changed line, and the Jackson pitfalls that no
test with the same classes can see (a permitted subtype that `@JsonSubTypes` does not list, a type id that is a
class name, a polymorphic type without `@JsonTypeInfo`, a bean with no visible properties, a persistence type on
the wire) are `!` lines, established against Jackson 3 as Spring Boot configures it. The constraints on each
property, inside the type too (`List<@NotBlank String>`), are checked as Hibernate Validator runs them: a nested
type's constraints with no `@Valid` leading into them, a constraint on a type it has no validator for (`@Size` on an
`int`, which fails at the first request, not at compile time) and a null check on a primitive are `!` lines under
the property.

The contract ends with the stored types: the shape of every Spring Data MongoDB document the module keeps, as the
mapping layer writes it (the `@Id` as `_id`, a `@Field` rename, a `@Transient` left out, the embedded types), with a
`!` line under the document for every string in the module's code that names a field it does not have: a
`Criteria.where`, an `Update.set` or `unset`, an `Index().on`, a `Sort.by`, a projection, a repository `@Query` or a
`@CompoundIndex`. Nothing checks these strings otherwise: the driver sends them to the database, which matches,
writes, indexes or sorts by whatever field that is, so a renamed record component leaves every query of it matching
nothing and every test that goes through the same strings passing. Under each entry point go the reach lines:
what it reads and writes (documents, entities, tables), sends (topics), calls (HTTP requests) and publishes
(application events), found by following the calls in the bytecode through the application's own classes to the
framework APIs that do the work, so a handler that starts touching a new collection, topic or service changes the
contract under its route; a GET that writes or sends, and a read-only transaction that writes, are `!` lines. So are a
send or an HTTP call inside a transaction (the dual write an outbox exists to avoid: a rollback leaves the message
sent, a crash before the send leaves the commit unannounced), an event published with no transaction while a
`@TransactionalEventListener` waits for it, and a write in an after-commit listener, which nothing commits. Under each
route, `throws` lists the exceptions it can throw and what each becomes (`NotFoundException (404 by ApiErrors.notFound)`,
`StaleException (409 by its @ResponseStatus)`, or `(500)`), so a handler that starts throwing something new, or an
exception whose handler no longer matches it, changes the contract too. The three Box Office modules
with Spring annotations and the `contracts` module, whose wire types are the messages between the services, carry
their contracts in `src/contract/boundaries.contract`, checked by `./gradlew check` when `jvmcontract` is on the
`PATH`.

What this is not: a static analyser's rule set. The contract is complete over the module's annotations by
construction, the checks are closed-world facts about the bytecode (the receiver is `this`, the method is private,
the exception is checked), and a reviewer reads the diff, not a list of warnings.

### B6. Proof-carrying bytecode (outside the box)

The JVM's own bytecode verifier is already a proof checker: `StackMapTable` frames are type certificates.
This approach extends that idea:

- Attach a proof certificate as a custom class-file attribute.
- A `-javaagent` or a custom `ClassLoader` checks the certificate at load time,
  and refuses classes that have no proof of "no uncaught NPE".
- Necula's PCC, applied at the JVM loading boundary.

### B7. Per-compile translation validation

Do not verify `javac`. Instead, for each build, prove that each method's bytecode refines its source-level contract
(JML or Dafny) under B1's semantics. Any compiler that targets the JVM, such as `kotlinc`, `scalac` or obfuscators,
is then checked rather than trusted.

## Level C: native code

### C1. GraalVM native-image to an ISA semantics (the closest to the post)

`native-image` compiles a closed world AOT into a single executable with no JIT,
so the result is a fixed artifact you can prove things about, just like the post's binaries.

- **Targets:** `aarch64`, the host. Arm's spec can be turned into proof-assistant definitions via **Sail** (installed).
  Or `riscv64`, to reuse Theorem's Rocq process model directly.
  Whether native-image can target riscv64 still needs checking.
  `gcc-riscv64-linux-gnu` and `qemu-riscv64-static` are installed for running such binaries.
- **Size:** the SubstrateVM runtime (GC, threads, exceptions) adds many megabytes,
  compared with a median of 18K instructions in the post. The Mathlib argument applies:
  prove the runtime once (Serial GC, single thread), then reuse that proof for every target.

### C2. Prove the interpreter, not the program

Compile a JVM, interpreter only (`-Xint`) or a small embedded VM, as a static riscv64 binary.
The statement is then "this VM, running this class file, halts".
This is presumably close to what OSS Verify does for `jvm`.
The cost is huge up front, but the proof covers every program.

### C3. JIT translation validation (outside the box)

Capture the machine code that HotSpot C2 or Graal emits for a hot method
(`-XX:+PrintAssembly` with `hsdis`, or Graal's IGV graphs).
Then prove that it refines that method's bytecode semantics from B1, using the aarch64 Sail semantics.
Each proof is per method and small, and it ties levels B and C together.
Real JIT miscompilations exist, which makes it a compelling demo.

### C4. Binary symbolic execution as a scout

Run **angr** (`install.sh angr`) over a native-image binary to find crashing inputs cheaply, before attempting C1.

## Level D: distributed systems

The subject system is [Box Office](apps/boxoffice/README.md): concert ticketing as two services over Kafka and MongoDB.
Its README lists the invariants to verify and the known gaps to find.

| # | Approach | Tools |
|---|---|---|
| D1 | **Protocol model checking** (POC in [`apps/boxoffice/spec`](apps/boxoffice/spec/README.md)): a TLA+ model with one action per service transaction, relay and clock tick, whose state machines are generated from the kernels' B8 contracts, derived from the patched classes on every run, so that the proven bytecode behaviour is what the model runs (a kernel whose contract changed though the change was not meant to alter behaviour is a violation of its own); TLC checks the safety invariants over every interleaving within small bounds. The same construction models two-phase commit and Raft's election and log replication ([`apps/quorum/spec`](apps/quorum/spec/README.md)), an idempotent receiver and a circuit breaker ([`apps/crosscut/spec`](apps/crosscut/spec/README.md)), and class initialization ([`apps/mica/spec`](apps/mica/spec/README.md)), and adds liveness under fairness, refinement of a more abstract specification, action properties, inductive invariants, symmetry sets, history variables, coverage of each contract's rows (so that a verdict no run bears on is labelled vacuous, and coverage that was not read stays unknown rather than counting as no row taken), configurations in which the environment crashes, restarts or delays messages, and trace validation of the Java code against the model. Each model's README lists its configurations; the examples are in the router's [D1 list](README.md#approach-d1), by technique under the `tla-` tags. | TLC |
| D2 | **TLA+ trace validation:** instrument the Java service, and check that recorded traces are behaviours of the D1 model | TLC, plus a `kind` cluster with fault injection (Chaos Mesh via Helm) to cover partitions and crashes |
| D3 | **P with PObserve:** runtime monitoring of Java services against P specs | P compiler (.NET) |
| D4 | **Refinement down to bytecode:** prove each message handler's bytecode (B1) refines its TLA+ action, so the TLA+ invariants hold for the shipped code | Lean + TLA+ (ambitious) |

## Cross-cutting: making AI-written proofs trustworthy

The post warns about reward hacking: making a theorem provable by changing the program until it is trivial.
Every demo should guard against this:

- **Freeze statements.** `spec/` and the exporter are hashed. CI fails when an agent's diff touches them.
- **No escape hatches.** Reject `sorry`, `admit`, and new `axiom`s, and audit `#print axioms` for each theorem.
- **Measure patches.** When a fix is needed, prove how few inputs it changes, as the post did.
- **Mine statements** from existing JUnit, jqwik and Jazzer tests, rather than hand-writing them.

## Proposed demo sequence

Done so far, as the numbered [examples](README.md): B8 (001 to 005), B9 (006 to 008), B10 (009 and 010) and D1 (011 and 012) on Box Office.
The four verifiers behind them are also a Rust library and command line, [`lib/`](../lib/README.md) (`jvmcontract`), which derives
behavioural contracts without a JVM by interpreting the bytecode (a first, small step towards the executable semantics of B1 and B2),
proves purity dynamically over the executed domain, generates its JBMC harnesses as bytecode, and adds API contracts, per-dependency
capability contracts, property proofs (B11) and a TLC runner.
Examples 013 to 022 run that tool over [Quorum](apps/quorum/README.md), a library of distributed-systems kernels: Raft's vote rule and
role machine, quorum arithmetic, backoff, a hybrid logical clock, last-writer-wins and a two-phase-commit coordinator with its TLA+ model.
Examples 023 to 033 and 075 to 080 run it over [Crosscut](apps/crosscut/README.md), the kernels inside a Spring Boot service's cross-cutting concerns:
the transaction interceptor's rules, a circuit breaker with its TLA+ model, a retry policy, a token bucket, an idempotent receiver with its TLA+ model, a Kafka
partitioner and batch commit, a JWT validator's clock skew and a cache's expiry.
Examples 034 to 056 run it over [Mica](apps/mica/README.md), the decision kernels of a small JVM written in Java: class initialization
with its TLA+ model, the type checker's assignability relation, access control, `idiv` and `fcmp`, a `lookupswitch` bisection and the
sort of its pairs, the exception table's handler lookup, stack map frame offsets, the length of a `Code` attribute, constant pool numbering, `max_stack`,
javac's switch heuristic, a power-of-two table size and modified UTF-8.
Still to do:

| # | Demo | Level | Tools |
|---|---|---|---|
| 00 | One small function (ring buffer or varint codec) verified at the source level | A | KeY, Dafny |
| 01 | Tiny JVM semantics in Lean, a class-file exporter, and a proof that the function never throws | B1 | Lean, ASM |
| 02 | Differential testing of the Lean JVM against HotSpot and GraalVM | B2 | Lean, Jazzer |
| 03 | The same function under JBMC; a concurrent queue under JPF and Lincheck | B5 | JBMC, JPF |
| 04 | native-image the function, inspect and scout it with angr, and attempt an aarch64 or riscv64 proof | C1/C4 | GraalVM, Sail, angr |
| 05 | Raft or a lease service on `kind`, with TLA+ trace validation under chaos | D | TLC, kind, Helm |
| 06 | JIT translation validation for one C2-compiled method (stretch goal) | C3 | hsdis, Lean, Sail |

## Open questions

- How does OSS Verify build `jvm` targets? An AOT-compiled binary, or a whole VM?
- Can GraalVM native-image target linux-riscv64 today, and can it produce reproducible bytes?
- Lean or Rocq for B1? Lean favours iteration speed and executability. Rocq allows reuse of Theorem's models.
- How much of `java.lang` must be modelled before real Jazzer targets (such as from OSS-Fuzz Java projects) become tractable?
