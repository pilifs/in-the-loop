---
queue.kind: product
queue.generate: none
queue.setup: none
queue.client: codex
queue.model: gpt-6.3-astra
queue.effort: max
queue.session: previous
queue.proofMode: single-parent
---

# 18 · Enhance `jvmcontract` performance, native PR coverage, and Rust bytecode tooling

**Commission.** Improve `jvmcontract` (`lib/`) along the three highest-leverage axes identified from the November–December 2026 proof sessions: (1) eliminate measured native-checker and driver performance hotspots and add in-process batch/selector proving; (2) close the recurring native-BMC capability gaps that stopped recent real-world PRs at JVM-only or `unverifiable`; and (3) move duplicated Python classfile, disassembly, deployment-diff, archive-hashing, array-induction, and LRAT-certification machinery into Rust `jvmcontract` behind versioned `--json` wire contracts.

**Placement and scope.** Commissioned as numbered product brief 18, queued after `in-the-loop-lean-live-hardening-5` and before `proof-follow-ups` so downstream proof campaigns (`proof-follow-ups`, `proof-backlog-sweep`, `bau`) benefit from the faster, more capable `jvmcontract`. This run uses `single-parent` mode with Codex Astra 6.3 (`gpt-6.3-astra`) at `max` effort on the eligible previous product session, no separate generation or setup agent, and the default `product` pre-landing review. Concurrency schedule-explorer DPOR/sleep-set reduction, per-field `Unsafe` offset tracking, and JDI breakpoint choreography remain out of scope for this brief and belong to a dedicated concurrency follow-up. Do not duplicate work already landed on `develop` (`a9a3653bb6`: `ArrayList` subclasses, top-level non-array `Class.getCanonicalName()`, `java.time.Duration`; `1fbbdb3d11`: single-thread `VarHandle` reference-array ops; `39e8d18cc7`: loop unwinding diagnostics; `59c1be1f1f`: cold Temurin 17 `Class.forName` bootstrap miss). At kickoff, record the actual `develop` SHA, verify which items are still open on HEAD, and capture baseline timings before editing.

## Evidence from recent proof sessions

Across 2,862 verification jobs from 20 November through 12 December 2026, 1,435 non-build steps invoking `jvmcontract` consumed 49.2 wall hours (plus 12.8 wall hours in `cargo build`). Across 240 project reviews under `verification/projects/` (237 from December), roughly 182 stayed finite original-JVM only and paired strict formal yield remained low: 0/38 eligible merges in Brief 07, 2/6 fix-side proofs (0/6 paired) in Brief 08-2, and 0/16 fix-side proofs in Transfer-20 matched tasks. Meanwhile, proof agents committed **804 code files (93,960 LOC; 74% touched 1–12 December)** under `verification/` (413 `.java`, 344 `.py`, 28 `.lean`, 17 `.sh`, 2 `.tla`), of which only **40** invoke `jvmcontract` directly. Five concrete patterns account for most of the lost time and coverage:

1. **Avoidable native-checker and driver overhead.** `Blaster::operations_under` allocates and walks the full gate DAG on every SAT answer even with zero lazy ops; `Blaster::snapshot` scans all gates linearly on every branch split; CaDiCaL's learner callback marshals every learned clause across FFI solely to increment a counter; `--engine native` unconditionally extracts JBMC JDK/model class files to disk and opens 6–8 `ClassPath`/`JImage`/`ZipArchive` instances per check; `Walk::dispatch_targets` runs uncached subtype checks over every application class per virtual call (`guava#8921`: 2.43 s driver overhead vs 0.006 s solve); and `--observed-initializer` recompiles 65–115 KB of static Java with `javac` and spawns one JVM per class on every run (2.5–5.8 s overhead vs 0.01–0.05 s solve on ThreeTen, Avro, and JavaParser). [Merge-intake results][r08] · [Solver comparison][solvers]
2. **Cold-process and linear-circuit blowups.** Interval-splitting runs on Example 341 spent **65–71% of checker wall time outside CaDiCaL** (313–409 s of ~575 s across 18,635–35,047 solver calls) spawning cold processes and re-encoding prefixes; `examples/345 --native-selectors` ran 312 cold sequential `jvmcontract prove` processes (673.6 s). On 64-element arrays and strings (`examples/337`, `346`, `354`, `359`, `287`, `309`), linear `O(L)` 32-bit array muxes, `O(N²)` string encodings, cubic `arraycopy` splitting, and eager non-COI CNF emission drove 60–317 s runs and timeouts. [Formal-opportunities costs][fvo-costs] · [Native selectors][native-selectors]
3. **JDK 8 `rt.jar` blind spot.** `ClassPath::has_jdk()` checks `self.jdk.is_some()` and ignores `self.legacy_boot` (`rt.jar`), silently disabling all image-backed JDK models on JDK 8 (`note: no JDK found`). Every strict native attempt on `stleary/json-java#1078` and `#1083` in Brief 08-2 (14 of 62 `native-*.json` project runs) stopped at `List.add(Object)` or `HashSet.<init>(Collection)`, even though `ArrayList.add(Object)` already works on JDK 17/21/25. [ClassPath][classpath] · [Merge-intake results][r08]
4. **Small, high-frequency JDK and array-summary gaps.** `Arrays.fill` unwinding at `--unwind 32` produced a spurious counterexample on `commons-codec#434` and cascaded into `arraycopy of summarized array cells` on `jackson-core#1698` and `libjackson2-jr`; `jackson-core#1772` stopped at `Preconditions.outOfBoundsCheckFromIndexSize`; `commons-collections#731` stopped at `Map.keySet()`; `commons-codec#455` hit `Character.toUpperCase(char)` and `<clinit>` unwinding; and 8 separate custom Python bytecode interpreters (median 246 LOC) plus 97 reflection/package-private shims across 27 PRs worked around missing cut-point proving and non-public target access. [Arraycopy][arraycopy] · [Findings][findings]
5. **Duplicated Python JVM/bytecode/proof machinery.** Python tools now maintain **5 independent `0xCAFEBABE` classfile parsers**, **4 JVM descriptor parsers**, a verbatim Python copy of `lib/src/classpath.rs:multi_release`, **5+ `javap` subprocess + regex stacks** (`runtime_jar.py` has 92+ callers), pure-Python whole-JAR fingerprinting and reverse call-graph walkers (`entry_discovery.py`, `change_inventory.py`), a `javap`-text SMT induction engine (`jvm_array_induction.py`), a `bmc.log`-scraping Python SAT/LRAT verifier (`jvmcontract_lrat.py`), and single-threaded Python hashing of 582,962-entry shaded JARs (`jobs/archives.py`, VF-103) while `lib/src/zip.rs` lacks ZIP64 support. [Script inventory][scripts-md] · [Ownership table][ownership]

## Workstream 1 · Native engine and driver performance (`lib/src/`)

### 1A. Immediate hot-loop and driver fixes

| Area | Current bottleneck | Required change |
|---|---|---|
| **Lazy-op DAG scan** | [`Blaster::operations_under`][bits-ops] allocates `vec![false; defs.len()]` and walks the entire gate DAG on every SAT answer even when `self.lazy.is_empty()`. | Short-circuit immediately when `self.lazy.is_empty()`. |
| **Branch model snapshot** | [`Blaster::snapshot`][bits-snap] linearly scans all `self.defs` on every branch split when `self.deferred.is_none()`. | Maintain an explicit `inputs: Vec<usize>` index in `Blaster` so `snapshot()` visits only input variables. |
| **CaDiCaL FFI callback** | [`Watch::max_length()`][sat-watch] returns `i32::MAX`, marshalling every learned clause across C++/Rust FFI solely to do `self.learned += 1`; `terminate()` checks `Instant::elapsed()` on every poll. | Stop copying learned clause slices across FFI (use `max_length() = 0` or CaDiCaL's conflict/statistics counter for the conflict limit) and throttle `terminate()` clock syscalls. |
| **Redundant JBMC & classpath work** | [`equivalence.rs`][equiv-jbmc] and [`property.rs`][prop-jbmc] unconditionally run `extract_jdk_classes` and `models::write_to` and open 6–8 `ClassPath`/`JImage`/`ZipArchive` instances per check even under `--engine native`, then strip `jdk_dir`/`models_dir` out. | Make JBMC JDK/model extraction, `contract_cp`, and `replay_cp` lazy (only construct if JBMC fallback, `--confirm`, or replay runs). Share process-wide `Arc`-cached `JImage` and `ZipArchive` data keyed by `(path, mtime, size)`, and replace linear `JImage::contains_resource` scanning with hashed lookup. |
| **Uncached hierarchy & call-graph closure** | [`Walk::application_classes`][closure-walk] calls `cp.application_classes()` instead of `application_classes_shared()`, and [`Walk::dispatch_targets`][closure-dispatch] calls uncached `cp.is_subtype()` over every non-abstract class on every virtual call. | Use `application_classes_shared()`, memoize `is_subtype`/`find_method`/`resolve_field` in `ClassPath`, and precompute a subtype index once per `Walk`. |
| **Initializer observation & cache/poll overhead** | [`observed.rs`][observed] compiles 65–115 KB of static `ObservedInitializer.java` with `javac` and spawns one sequential JVM per class on every run, polling `try_wait()` every 20 ms (same poll in `jvm_witness.rs`). `proof_cache::binary()` hashes the full binary every process (~38 ms); `jbmc_gaps::callee()` scans functions linearly. | Cache compiled helper `.class` files keyed by `(JDK version, source SHA-256)` under `~/.cache/in-the-loop/` (or configured cache root), batch independent initializers into one JVM invocation where isolation holds, replace 20 ms polling with blocking wait, cache `binary()` hash by `(exe, mtime, size)`, and index `jbmc_gaps::callee()` with a map. |
| **Bitwuzla incremental regressions** | `bitwuzla-words` defaults to `preprocess=1` (2.8× slower on 1,000-call incremental checks) and `Engine::probe()` falls back to `self.b.solving` as timeout, causing exponential runaway on ThreeTen (600 s timeouts). | Default `preprocess=0` for incremental `bitwuzla-words` and cap probe timeouts to a small fixed bound. Keep CaDiCaL as the default solver per [lib/solvers/README.md][solvers]. |

### 1B. Solver encoding, array/string circuits, and path state

1. **Balanced `O(log L)` MUX trees for primitive arrays and Strings.** In [`lib/src/bmc/mod.rs`][bmc-array] and [`lib/src/bmc/strings.rs`][bmc-strings], replace linear `O(L)` 32-bit index comparisons and `O(L)` ITE chains with balanced binary MUX trees over only the `ceil(log2(L))` low bits guaranteed by the bounds check, and eliminate `O(N²)` `joined` / `sliced_units` string encodings.
2. **Global cone-of-influence (COI) deferred CNF & arithmetic hygiene.** Enable [`Blaster::defer()`][bits-defer] for ordinary proofs (not only summarized loops) so dead paths and overwritten cells are never Tseitin-encoded into CaDiCaL; lift the `self.deferred.is_some()` guard on power-of-2 shift division; combine `ult` and `sub` in `udivrem_built`; use a fast non-cryptographic hash (`FxHashMap`) for `gates`; and evaluate inline `Bits` storage (`SmallVec` / fixed buffer) if profiling shows allocator pressure remains material.
3. **Avoid cubic `arraycopy` path explosion.** In [`lib/src/bmc/arraycopy.rs`][arraycopy-split], replace triple `split_index` (`src_pos` × `dst_pos` × `len`, `O((C+1)³)`) with bounded symbolic guarded-MUX copy (splitting only when narrow or constant).
4. **Copy-on-write `Path` state (if warranted by post-1A/1B profiling).** If symbolic execution still dominates memory or wall time on branchy workloads (`javaparser`, `bcrypt`, `commons-io`), wrap `Obj`/`Array`/`Frame` in `Rc` with `Rc::make_mut` and bucket `merge()` by structural shape key instead of `O(G²)` scans.

### 1C. In-process batch, selector-range, and interval-partition proving

Add an in-process batch/selector execution path to `jvmcontract prove` (`--selectors-range` / `--split-range` / `--batch-json`, sharing one loaded `ClassPath`, `JImage`, and `Observed` snapshot in one process, with optional multi-threaded execution across independent claims/intervals):

- Synthesize selector/interval harnesses directly via `classfile::writer::ClassWriter` instead of emitting Java source and running `javac` per batch.
- Include built-in partition-completeness verification (exact coverage of `[lo, hi]` with no gaps or overlaps) and structured per-item `proof_wire` JSON output.
- Update [`examples/tools/targets/native_selectors.py`][native-selectors] and `interval_cover.py` to call the batch path on new runs while keeping historical receipt readers compatible.

## Workstream 2 · Native checker capability gaps from recent PRs

Every extension below must preserve strict soundness: no silent approximations, explicit negative/false-assertion controls, and concrete JVM replay agreement on every counterexample.

1. **JDK 8 `rt.jar` parity (`lib/src/classpath.rs`).** Unify boot-class loading so `has_jdk()`, `library_image_method`, `checked_image_class`, and `state_image_class` read classes from `self.legacy_boot` (`rt.jar`) on JDK 8 just as they read `lib/modules` on JDK 9+. Record the exact `rt.jar` / JDK 8 release identity in binding and cache keys so JDK 8 and JDK 17/21/25 proofs never collide.
2. **Intrinsic bulk `Arrays.fill` & `Arrays.copyOf` + summarized-array `System.arraycopy`.**
   - Model `java.util.Arrays.fill` (all primitive and reference overloads, full and ranged) and `java.util.Arrays.copyOf` (`int[]`, `long[]`, `short[]`, `char[]`, `boolean[]`, matching existing `byte[]`/`Object[]` support) as direct array operations rather than unwinding bytecode loops.
   - Extend [`lib/src/bmc/arraycopy.rs`][arraycopy] to copy cleanly when source or destination holds summarized cells (or avoid summarizing constant-bound `Arrays.fill` / lookup-table loops in the first place), eliminating the `commons-codec#434` spurious counterexample and the `jackson-core#1698` / `libjackson2-jr` stop.
3. **High-frequency JDK methods stopping December 2026 PRs.** Implement exact native support (or sound JDK-image execution where bytecode suffices) for:
   - `jdk.internal.util.Preconditions.outOfBoundsCheckFromIndexSize` and sibling `Objects.checkIndex` / `checkFromToIndex` / `checkFromIndexSize` / `Preconditions` bounds checks (`jackson-core#1772`);
   - `java.util.HashSet.<init>(Collection)` (`json-java#1078`, `#1083`) and `java.util.Map.keySet()` (`commons-collections#731`);
   - `java.util.ArrayList.equals` / `List.equals` (`libdirgra`, `libopencensus`);
   - `java.lang.Character.toUpperCase(char)` (`commons-codec#455`), `java.lang.Boolean.toString(boolean)` (`libjericho`), and `java.util.Arrays.binarySearch(int[], int)` (`libparboiled`);
   - Symbolic-slice `java.lang.String.<init>(byte[], int, int, Charset)` for modeled charsets (`UTF-8`, `US-ASCII`, `ISO-8859-1`, closing VF-119's byte-slice gap without relaxing invalid-sequence semantics);
   - Explicit handling of `System.out` (`VF-092`, `commons-cli#443`): allow an opt-in captured-stream or explicit non-observable-sink premise recorded visibly in the proof statement so callers that only pass a `PrintWriter` or write to `System.out` are not blocked when the claim explicitly binds the output stream.
4. **Non-public targets and explicit cut-point / abstract-callee proving.**
   - Allow `prove`, `equivalence`, and `construct` to target package-private or `protected` methods (and inspect package-private fields via same-package generated harnesses) under an explicit flag (`--allow-non-public` or same-package harness placement) so proof agents stop dropping hand-written trampoline classes into library packages.
   - Add opt-in boundary-cut / abstract-callee proving (`--stop-at Class#method` and `--abstract-call Class#method`) for proving reachability, guard-before-call, or post-prologue obligations up to an unmodeled boundary (`sun.misc.Unsafe`, `VarHandle`, `String.startsWith`). Every cut or abstracted callee must appear explicitly in the proof statement, `proof_wire` JSON, and human summary (never silently reported as an unconditional whole-method proof).

## Workstream 3 · Move duplicated Python JVM/bytecode/proof code into Rust `jvmcontract`

Follow the ownership rule in [`lib/README.md`][ownership] (one authoritative owner per decision, guarded by parity tests) and respect historical immutability in [`ARCHITECTURE.md`][arch]: **never edit SHA-pinned historical experiment scripts** (`inspect_bytecode.py`, `RULE_FILES`, committed `proofInputs`). Ship new Rust subcommands with versioned JSON schemas, migrate live Python modules to thin wrappers, and retain frozen readback paths where historical receipts require them.

| Proposed Rust module & CLI (`lib/src/`) | Python code replaced / thinned | Key capabilities & wire contract |
|---|---|---|
| **3A-1. `class_inspect.rs` (`jvmcontract inspect --batch --json`)** + `gaps --all-methods` + direct JAR inputs in `equivalence`/`relocate.rs` | `examples/tools/targets/runtime_jar.py` (451 LOC, 92+ callers), `lib/python/jvm_disassembly.py`, `bytecode_evidence.py`, `initializer_shapes.py` `javap` loops, `impact_check.parse_class`, `accept.descriptor_parameters`, `runtime.py:_class_dirs`, and 49 ad-hoc bytecode inspection scripts | Schema `jvmcontract-class-inspect/v1`: batch stdin/JSON queries over classpaths/JARs/dirs/`jimage` for classes, multi-release resolution, duplicates, `featureNeeded`, methods/fields/descriptors, constant pool, `BootstrapMethods`, `LineNumberTable`, `LocalVariableTable`, exception tables, structured `Insn` disassembly (`pc`, `nextPc`, `op`, `args`, `member`, `branchTarget`), `memberAtPc`, references, and purity profiles (`local-integral`, `closed-scalar-string`, `static-integral-closure`). Allow `equivalence`/`relocate` to read JARs directly without temp-dir unpacking. |
| **3A-2. Extended `class-bindings` + ZIP64 `zip.rs` + `archive_id.rs` (`jvmcontract archive-id --json`)** | Hot ZIP-hashing loop in `jobs/archives.py`, inline duplicate `project_worker.py:rebuilt_jar`, and ad-hoc SPI/manifest scripts (`inspect_archive.py`, `check_resource_predictions.py`) | Extend `class-bindings` to resolve ordered non-class resources (`META-INF/services/*`) and `MANIFEST.MF` entries plus JAR member diffs (with `--ignore-manifest`). Add ZIP64 central-directory support to `lib/src/zip.rs` and parallel/streaming `archive-id --json` hashing for 100k–580k-entry shaded JARs (VF-103), keeping a pure-Python fallback in `jobs/archives.py` when `jvmcontract` is not built. |
| **3B. `deploy_diff.rs` (`jvmcontract deploy-diff --json`)** | `entry_discovery.py` (388 LOC), `change_inventory.py` raw opcode decoder & diffing, `preservation_candidates.py`, `preservation_boundaries.py`, `upgrade_claims.py` per-class `javap` loop, `upgrade_linkage.py` scans | Schema `jvmcontract-deploy-diff/v1`: whole-JAR constant-pool-normalized method body fingerprints, physical vs shadowed/multi-release changes, reverse call graphs, interface/bridge routes, constructor/factory discovery, preservation sites (guarded calls, throws, array/field writes, JDBC/Kafka boundaries), and linkage type-reference scans, reusing `classpath.rs`, `discovery.rs`, `impact.rs`, and `reach.rs`. |
| **3C-1. `induction.rs` (`jvmcontract induce --json`)** | `lib/python/jvm_array_induction.py` (530 LOC) + `<clinit>` / `jmods` checks in `examples/tools/targets/array_induction.py` | Schema `jvmcontract-array-induction/v1`: operate directly on `ClassPath` + `ClassFile` + `Insn` + `JImage` (zero `javap` text parsing), reuse `congruence.rs`'s Z3 runner for `first-index` and `range-fill` (`QF_ABV`) obligations and `<clinit>` qualification, and keep `examples/tools/targets/array_induction.py` as a thin target-contract adapter. |
| **3C-2. `bmc/lrat.rs` (`jvmcontract transcript certify` / `verify-lrat`) + `proof_wire.rs` pass metadata** | `lib/python/jvmcontract_lrat.py` (335 LOC) `bmc.log` regex scraper & Python SAT-clause loops | Emit structured pass/transcript metadata in `proof_wire` / `bmc::Stats` so callers never regex-parse `bmc.log`. Move `.icnf` parsing, SAT model checking, DIMACS emission, `cadical --lrat` + `cake_lpr` orchestration, and `evidence.zip` sealing/verification into Rust. |
| **3C-3. `tlc --dump-states` (and optional `export-smt`)** | `protocol_model.py` direct `tlc2.TLC` invocation (and, if time permits, custom bytecode-to-SMT scripts like `codec_transition.py`) | Add `--dump-states` to `jvmcontract tlc` so protocol/refinement consumers stay on `jvmcontract`. Optionally expose symbolic bitvector transition export (`export-smt`) from `lib/src/bmc/` if cleanly bounded within the slice. |

**Explicitly keep in Python.** Keep `lib/python/jvmcontract_io.py` (the Python side of `proof_wire.rs`), `qualification.py`, `workflow*.py`, `change_plan.py` orchestration, `approved_test_trace.py` (live JVMTI runner), `observer_generation.py` (Java source emission), `class_binding.py` (live JVM `LoadedClasses` probe), `jobs/classpath.py` (policy/file staging), and all `llm-dlc/tools/project_*.py` workflow, provenance, and review modules in Python—only swapping their internal bytecode/JAR/disassembly/archive-hashing calls onto the new Rust subcommands.

## Implementation order and verification gates

Deliver in independently tested, committed slices (`cargo test`, `python3 lib/tools/test_costs.py run --changed`, and `python3 lib/tools/test_costs.py lint` clean on each slice; queue any proof-tier or >1 min / >1 GB benchmark as a pipeline job per `CLAUDE.md#verification-jobs`):

1. **Slice 1 — Quick performance wins (1A) + JDK 8 & high-frequency PR gaps (2A, 2B, 2C).** Land the immediate Rust hot-loop/driver fixes, JDK 8 `rt.jar` parity, intrinsic `Arrays.fill`/`copyOf` + summarized `arraycopy`, and December PR JDK gaps.
2. **Slice 2 — BMC circuit & batch speedups (1B, 1C) + non-public/cut-point proving (2D).** Land balanced array/string MUX trees, global COI deferred CNF, non-cubic `arraycopy`, in-process batch/selector proving (`prove --selectors-range` / `--batch-json`), and explicit non-public / `--stop-at` / `--abstract-call` support.
3. **Slice 3 — Rust `inspect`, `class-bindings`, ZIP64 `archive-id`, and `deploy-diff` (3A, 3B).** Land the Rust inspection/diff/archive subcommands, migrate live Python consumers to thin wrappers, and verify parity against existing test suites and historical fixtures.
4. **Slice 4 — Rust `induce`, `transcript certify/verify-lrat`, and `tlc --dump-states` (3C) + docs.** Land the remaining proof-engine migrations, update `lib/README.md` (*Who owns which decision*) and `ARCHITECTURE.md`, and run the final before/after benchmark and PR-gate suite.

### Acceptance on real workloads

| Gate | Concrete workload & expected evidence |
|---|---|
| **Driver & `--observed-initializer` latency** | Measure `guava#8921` (`routing-1`) and cached reruns of `examples/355-avro`, `360-javaparser`, and `310-threeten` before vs after on identical pins. Expect ≥5× reduction in `other`/`jvm` overhead with identical verdicts and cache-key soundness (changing JDK or helper source invalidates the cache). |
| **Native BMC circuit speedup** | Measure `examples/337` (`caller-64-original`), `346` (`frame-64-last`), `354` (`truncate-fix`), `359` (`contents-fix`), and `287` (`fixed-guard`) before vs after via queued jobs, reporting wall, `sym`, `enc`, `solv`, and peak RSS. Expect measurable wall reduction (target ≥2× on array/string workloads, bringing `354`/`359` comfortably under 60 s) with zero verdict regressions and all negative/false-assertion controls still failing as expected. |
| **In-process batch & selector proving** | Run `examples/345 --native-selectors` (312 selectors) and an Example 341 interval-split slice before vs after. Expect elimination of the 65–71% non-solver process/reload overhead, ≥5× wall speedup on `345`, verified partition completeness, and identical per-selector outcomes. |
| **December PR capability gates** | Replay on pinned artifacts (with independent controls and deliberately false negative controls): (1) `stleary/json-java#1078` & `#1083` on JDK 8 (`8.0.512.0+9-tem`) no longer stop with `no JDK found` / `List.add` / `HashSet.<init>`; (2) `fasterxml/jackson-core#1772` clears `Preconditions.outOfBoundsCheckFromIndexSize`; (3) `apache/commons-codec#434` (unwind-32 `Arrays.fill` spurious counterexample resolved), `#455` (`Character.toUpperCase` + `<clinit>`), and `fasterxml/jackson-core#1698` (summarized `arraycopy`) clear their recorded blockers; (4) `apache/commons-collections#731` clears `Map.keySet()`. |
| **Python-to-Rust parity & archive throughput** | Differential parity tests showing exact agreement between new Rust `inspect`, `deploy-diff`, `archive-id`, `induce`, and `transcript certify/verify-lrat` and the previous Python implementations across existing unit/integration suites; ZIP64 test with >65,535 entries plus measured speedup on a real large shaded JAR and a real Jackson/Guava `deploy-diff`; all historical SHA-pinned replay tests continue passing unmodified. |

## Stopping point

Publish `llm-dlc/loops/18-jvmcontract-enhancements-results.md` containing:

- Starting and landed commit SHAs, updated `lib/README.md` ownership table and `ARCHITECTURE.md` references, and all queued job IDs.
- A before/after performance table (wall seconds, `sym`/`enc`/`solv` breakdown, `other`/`jvm` driver overhead, and peak RSS) for every benchmark workload above, including any workload that did not improve as expected.
- A per-PR capability table for the December PR gates showing parent/fix verdicts, positive and deliberately false negative controls, and exact replay commands.
- A Python-to-Rust migration ledger listing each new Rust subcommand and wire schema, which Python modules were thinned or retired, which historical paths stayed frozen, and parity test outcomes.
- Explicit disposition of any remaining open gap (e.g., general `Pattern.compile`, cold `ClassLoader.loadClass`, or concurrency/schedule-explorer work deferred to a dedicated brief) with measured residual data rather than weakened soundness.

Close when all four slices have landed on `develop`, every acceptance gate above has measured before/after evidence (or a precise documented blocker for any individual JDK/solver gap that proved unsound or out of budget), `test_costs.py lint` passes, and all affected Rust and Python test suites pass with zero regressions.

## Changelog

| Date (UTC) | Revision | Change |
|---|---|---|
| 2026-12-13 | 1 | Commissioned brief 18 after reviewing Nov–Dec 2026 proof sessions, 2,862 verification jobs, 804 tracked `verification/` code files, Python JVM tooling, and `lib/src/` hotspots. |
| 2026-12-13 | 2 | Moved brief 18 ahead of `proof-follow-ups` (parked behind `in-the-loop-lean-live-hardening-5`, with `proof-follow-ups` parked behind brief 18). |

[r08]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/llm-dlc/loops/in-the-loop-merge-intake-hardening-brief-results.md
[solvers]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/solvers/README.md
[fvo-costs]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/verification/experiments/formal-verification-opportunities/costs.csv
[native-selectors]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/examples/tools/targets/native_selectors.py#L155-L213
[classpath]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/classpath.rs#L636-L664
[arraycopy]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/bmc/arraycopy.rs#L101-L135
[arraycopy-split]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/bmc/arraycopy.rs#L71-L130
[findings]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/verification/findings.md
[scripts-md]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/verification/scripts.md
[ownership]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/README.md#who-owns-which-decision
[arch]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/ARCHITECTURE.md
[bits-ops]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/bmc/bits.rs#L1171-L1193
[bits-snap]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/bmc/bits.rs#L1450-L1463
[bits-defer]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/bmc/bits.rs#L535-L573
[sat-watch]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/bmc/sat.rs#L225-L248
[equiv-jbmc]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/equivalence.rs#L1974-L2013
[prop-jbmc]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/property.rs#L1038-L1073
[closure-walk]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/closure.rs#L241-L244
[closure-dispatch]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/closure.rs#L401-L417
[observed]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/observed.rs#L418-L558
[bmc-array]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/bmc/mod.rs#L3162-L3226
[bmc-strings]: https://github.com/pilifs/in-the-loop/blob/00ad2e774f0fe5073e1852b32fdd1fc9bc2c82b6/lib/src/bmc/strings.rs#L164-L274
