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

# 20 · Expand strict native PR verification coverage and cold-launch performance

**Commission.** Expand `jvmcontract`'s strict native verifier (`lib/src/`) to clear the concrete PR blockers left open after [Brief 18][b18-res] (`codec-455`, `jackson-1698`, `collections-731`, `json-1078`, `json-1083`, `json-1083-fragment`, `Example 109` / `VF-015`, and `commons-cli#443` / `VF-092`), eliminate the cold-launch regression and assembly-job cache bypass in `--observed-initializer`, and close the four remaining review and soundness follow-ups recorded in Brief 18's [Review & Fixer Notes][b18-notes].

**Placement and scope.** Commissioned as numbered product brief 20 on `develop` (`830eaac683e1`), prepared for the watcher to add to the brief queue on the operator's order. This run uses `single-parent` mode with Codex Astra 6.3 (`gpt-6.3-astra`) at `max` effort on the eligible previous product session, no separate generation or setup agent, and the default `product` pre-landing review.

**Do not duplicate work already landed on `develop` (verified on `830eaac683e1`).** Brief 18 (`3c57169e2e10..fb3c750dd0`) already landed:
- JDK 8 `rt.jar` boot-class loading and binding (`lib/src/classpath.rs`), intrinsic `Arrays.fill`/`copyOf` (`lib/src/bmc/bulk.rs`), guarded/summarized `System.arraycopy` (`lib/src/bmc/arraycopy.rs`), and `Preconditions.outOfBoundsCheckFromIndexSize` (`codec-434` and `jackson-1772` already qualify on both sides).
- In Slice 3 (`944d0774854d`), *after* Slice 1's PR gate jobs (`cf401ff329cd`) had already run: constant-capacity `new HashMap(int)` live `keySet()` view (`lib/src/bmc/map_views.rs:96-100`), JDK 8 `Arrays$ArrayList.iterator()` (`lib/src/bmc/array_list.rs:47-54`), JDK 8 `ArrayList.access$000`/`access$100` (`lib/src/bmc/array_list.rs:145-150`, `lib/src/classpath.rs:2007-2008`), and `AbstractList$Itr` in `state_image_class` (`lib/src/classpath.rs:2280`). None of the six open PR gates were re-run after `944d0774854d`.
- Five of the six `StandardCharsets` constants (`UTF_8`, `US_ASCII`, `ISO_8859_1`, `UTF_16BE`, `UTF_16LE`) in `lib/src/bmc/bytes.rs:97-105` and `Charset.name()` via `lib/src/bmc/runtime.rs:747-756` + `lib/src/classpath.rs:1211-1256` (only `StandardCharsets.UTF_16` is missing).
- Opt-in `--stop-at` (with null-receiver NPE check in `fb3c750dd0`), `--abstract-call`, and `--assume-system-out-sink` (`lib/src/bmc/boundary.rs`).
- Compiled observer helper caching (`lib/src/observed/helper.rs`) and Linux xattr executable-digest caching (`lib/src/file_cache.rs`).

**Out of scope.** General `Pattern.compile`, arbitrary cold `ClassLoader.loadClass` (`VF-118`), general symbolic UTF-16 encoding/decoding, unbounded symbolic control flow, concurrency schedule-explorer / DPOR / `Unsafe` field-offset / JDI choreography, and ThreeTen `310` CaDiCaL 600 s solver redesign. Never relax `--gaps strict`, weaken assertions, or raise symbolic `--unwind` to hide loop exhaustion. At kickoff, record the actual `develop` SHA and run a **baseline re-measurement** of the six open Brief 18 PR gates on current HEAD before editing so the results cleanly separate what `944d0774854d` already cleared from what Brief 20 unlocks.

---

## Evidence from Brief 18 and recent domain runs (13–14 December 2026)

1. **Six of eight Brief 18 strict native PR gates remained `unverifiable` ([Brief 18 PR table][b18-pr], [gates][b18-gates]).** Only `codec-434` and `jackson-1772` qualified on both sides (`collections-731` qualified on parent only). The six open gates fell into three narrow, recurring classes:
   - **Concrete static lookup-table `<clinit>` loops exhausting `--unwind 32`:** `codec-455` stopped at `QuotedPrintableCodec.<clinit>` (line 96, pc 38: 65 concrete iterations); `jackson-1698` stopped at `CharTypes.<clinit>` (line 50, pc 128: 128 concrete iterations, and line 82, pc 213: concrete escape table with no inferred bound). In [`lib/src/bmc/mod.rs:3731`][bmc-unwind], loops inside `<clinit>` frames share the caller's symbolic `self.unwind` counter even when every branch condition and trip count is a concrete constant.
   - **JDK collection / live-view dispatch:** `collections-731` (fix) stopped at `Map.keySet()` in `AbstractMultiValuedMap.keySet:747` (`M05.java` → `ArrayListValuedHashMap`); `json-1078` and `json-1083` (on Temurin `8.0.512.0+9-tem`) stopped at `Collection.iterator()` in `AbstractCollection.addAll:343`; `json-1083-fragment` stopped at `ArrayList.access$000` in `ArrayList$Itr.hasNext:856` (addressed in `944d0774854d` without a follow-up gate run).
   - **Missing sixth `StandardCharsets` constant blocking `Example 109` (`VF-015`):** In `proof-backlog-sweep-2` ([outcome][ex109-out], [results][r13b]), strict native checking of `Hex#toDigit` fell back to JBMC solely on `"reads static field java.nio.charset.StandardCharsets.UTF_16, which is not a compile-time constant"`—where JBMC then hit four `throwing-initializer` defects on `CharEncoding.<clinit>` and `Hex.<clinit>`. `lib/src/bmc/bytes.rs:97-105` already models the other five `StandardCharsets` fields.
2. **Cold-launch regression and assembly-job cache bypass in `--observed-initializer` ([Brief 18 timings][b18-timings], [`helper.rs`][obs-helper]).**
   - While warm Guava improved `11.58×` (`2.478 → 0.214 s`), all three **cold** runs slowed `25–36%` (`Guava 2.644 → 4.156 s`, CPU `5.11 → 7.67 s`; `Avro 355 2.455 → 3.256 s`; `JavaParser 360 3.256 → 4.411 s`), and warm Avro (`1.075 s`, `2.18×`) and JavaParser (`2.138 s`, `1.48×`) missed the `5×` driver target.
   - [`lib/src/observed/helper.rs:14-15`][obs-helper] disables disk caching whenever `JAVA_TOOL_OPTIONS` is set—yet [`jobs/pipeline.py:2347`][pipe-jto] sets `JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=..."` on every assembly job, silently forcing a cold `javac` compile on every assembly run.
   - [`lib/src/observed/helper.rs:56`][obs-helper] uses `fs::rename(tmp.path(), folder)`, which fails if a cached directory is corrupted externally, leaving that key permanently uncached (Brief 18 Review Note).
3. **Unsettled Brief 18 soundness and parity follow-ups ([Review & Fixer Notes][b18-notes], [VF-092][vf092]).**
   - `lib/src/bmc/decode.rs` treats 3-byte CESU-8 surrogate sequences (`0xED 0xA0..0xBF 0x80..0xBF`) as one `\uFFFD` (verified on OpenJDK 25), but parity against Temurin `8.0.512.0+9-tem` is unconfirmed.
   - Four array-induction contracts (`336-first-any-length`, `337-fill-any-length`, `337-caller-any-length`, `337-caller-extra-any-length`) have `--emit-only` formula-byte parity rather than fresh Z3 solver-answer receipts after the comparator fix, and `examples/tools/targets/test_array_induction_native.py` relies on external `PYTHONPATH`.
   - `jobs/archives.py:_native()` calls `$JVMCONTRACT archive-id` without `jvm_inspect.py`'s compiled-schema check.
   - `VF-092` (`commons-cli#443` `PublicCaller#aligned(int)`) has not yet been replayed against the real pinned deployment using Brief 18's `--assume-system-out-sink`.

---

## Workstream 1 · Concrete `<clinit>` table initialization & `StandardCharsets.UTF_16` (P0)

Every change below must preserve strict JVMS §5.5 semantics, negative/false-assertion controls, and concrete JVM replay agreement on every violation.

### 1A. Dedicated concrete-only `<clinit>` execution budget (`lib/src/bmc/mod.rs`, `lib/src/bmc/loops.rs`, `lib/src/bmc/gaps.rs`)
- In [`lib/src/bmc/mod.rs`][bmc-unwind], separate **strictly concrete, single-path `<clinit>` loop execution** from the caller's symbolic `--unwind` counter:
  - When executing inside an active `<clinit>` initialization frame (or helper invoked solely from `<clinit>`) on a path where every branch condition and loop-exit test in that loop is a concrete constant (no symbolic values, no path splits), allow the loop to advance under a dedicated concrete-initializer safety cap (e.g. up to 1,024–4,096 iterations per loop, preventing non-terminating initializers) without exhausting the caller's `--unwind`.
  - Keep symbolic `--unwind` completely unchanged for all non-`<clinit>` code and for any `<clinit>` loop that branches on symbolic state or exceeds the concrete cap.
  - Preserve JVMS §5.5 exception behavior (`ExceptionInInitializerError` and `NoClassDefFoundError` on throwing initializers) and loop-exhaustion diagnostics (`loops::Exhausted` / `covering_unwind`) whenever a `<clinit>` loop exceeds the concrete cap or is non-concrete.
- Re-measure `codec-455` (`QuotedPrintableCodec.<clinit>`) and `jackson-1698` (`CharTypes.<clinit>`) at their registered `--unwind 32` bounds in [`deployments.json`][b18-deploy]. If clearing `<clinit>` exposes a further small, bounded, sound JDK/bytecode gap on either PR (e.g., `BitSet` or lookup-array ops), implement it cleanly with unit + JVM-replay controls; otherwise record the exact post-`<clinit>` blocker.

### 1B. `StandardCharsets.UTF_16` identity and `Example 109` (`VF-015`) closure (`lib/src/bmc/bytes.rs`, `lib/src/classpath.rs`, `lib/src/bmc/runtime.rs`)
- Add `(STANDARD_CHARSETS, "UTF_16") => Some("UTF_16")` to `charset_constant()` in [`lib/src/bmc/bytes.rs:97-105`][bmc-bytes].
- Verify `ClassPath::charset_name_literal("UTF_16")` in [`lib/src/classpath.rs:1211-1256`][cp-charset] reads the exact `sun/nio/cs/UTF_16` constructor shape on Temurin 8, 17, 21, and 25 (extending only if JDK 8/21/25's `UTF_16` constructor differs structurally from `UTF_16BE`/`UTF_16LE`), and ensure `StandardCharsets.UTF_16.name()` resolves to `"UTF-16"` while `String.getBytes(StandardCharsets.UTF_16)` and `new String(..., StandardCharsets.UTF_16)` remain explicitly refused/unsupported.
- Queue and verify `Example 109` (`Hex#toDigit` strict check on its original compiled inputs from `proof-backlog-sweep-2` and `examples/109`) under `--engine native` and `--engine auto --gaps strict`, including a deliberately mutated `toDigit` violation replayed on the JVM. Update `VF-015` in [`verification/findings.md`][findings] if the closing check passes.

---

## Workstream 2 · Complete JDK collection & live-view dispatch on open strict PR gates (P0)

### 2A. Kickoff baseline re-run of the six open PR gates on HEAD
- Queue `pr_gates.py` on current HEAD (`develop`) for `collections-731`, `codec-455`, `jackson-1698`, `json-1078`, `json-1083`, and `json-1083-fragment` before modifying `lib/src/`. Record the exact HEAD verdicts and first blockers so progress from Brief 18 Slice 3 (`944d0774854d`) is credited separately from Brief 20.

### 2B. `Commons Collections #731` live-view & map-constructor coverage (`lib/src/bmc/map_views.rs`, `lib/src/classpath.rs`, `lib/src/bmc/mod.rs`)
- Trace the exact post-`944d0774854d` execution of `M05#property(int)` (`ArrayListValuedHashMap` → `AbstractMultiValuedMap.keySet:747` → `Collections.singleton` → `TransformedMultiValuedMap`) on `collections-731`'s pinned parent and fix JARs.
- Soundly support the required exact-receiver JDK map/collection constructors and live views (such as `HashMap(int, float)` with concrete capacity/load-factor, `Map.keySet()` interface dispatch on verified `IMAGE`-marked map fields owned by application wrappers, `Collections.singleton` / `Set.equals` / `Arrays.asList` as reached) while keeping opaque, assumed, or externally-given maps strictly refused.
- Verify `collections-731` qualifies on **both** parent (`X V X`) and fix (`V V X`) with JVM-confirmed controls.

### 2C. JDK 8 (`8.0.512.0+9-tem`) collection & iterator dispatch (`lib/src/bmc/array_list.rs`, `lib/src/bmc/map_views.rs`, `lib/src/classpath.rs`)
- Trace the exact post-`944d0774854d` execution of `json-1078`, `json-1083`, and `json-1083-fragment` on Temurin `8.0.512.0+9-tem`.
- Soundly close the remaining JDK 8 `rt.jar` collection gaps on exact initialized receivers—specifically `AbstractCollection.addAll` → `Collection.iterator()` dispatch (`AbstractList$Itr`, `Arrays$ArrayList`, `ArrayList$Itr`, `HashSet(Collection)`, and any reached `Collections` immutable/wrapper views) while checking the exact JDK 8 bytecode/fields and preserving `ConcurrentModificationException` and index/null throws.
- Verify `json-1078`, `json-1083`, and `json-1083-fragment` on both parent and fix with positive and deliberately false negative controls replayed on Temurin 8u512.

### 2D. Real-deployment validation of `VF-092` (`commons-cli#443`)
- Replay `commons-cli#443` `PublicCaller#aligned(int)` on its pinned parent (`340b50c30ef3`) and fix (`b263d66d990f`) deployments using `--assume-system-out-sink`, together with a negative control where `System.out` output *is* observable (confirming the premise is explicitly stated and never silently weakens an observable-stream check). Close `VF-092` in [`verification/findings.md`][findings] if both sides and controls pass cleanly, or record the exact residual blocker.

---

## Workstream 3 · Eliminate cold-launch regressions & harden `--observed-initializer` caching (P1)

1. **Fix `helper.rs` assembly-job cache bypass and corrupted-cache recovery ([`lib/src/observed/helper.rs`][obs-helper]).**
   - In `helper::prepare`, invoke `javac` with a sanitized compiler environment (`env_remove` on `JDK_JAVAC_OPTIONS`, `JAVA_TOOL_OPTIONS`, `_JAVA_OPTIONS`, `JDK_JAVA_OPTIONS`, `CLASSPATH`) so assembly jobs setting `JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=..."` ([`jobs/pipeline.py:2347`][pipe-jto]) get full cache hits without leaking external flags into helper compilation. (Keep the observer's `java` child behavior intact and well-keyed.)
   - Fix `helper::publish` (`helper.rs:56`) to recover when `folder` already exists in a corrupted/unreadable state (remove or atomically move the stale directory aside before renaming `tmp` into `folder`), with a unit test covering a pre-existing corrupted directory.
2. **Eliminate cold-launch overhead and reduce warm observer driver latency (`lib/src/observed/`, `lib/src/observed.rs`).**
   - Measure and attribute the `0.80–1.51 s` cold regression observed in Brief 18 (`Guava`, `Avro 355`, `JavaParser 360`) and the remaining warm driver time on `Avro 355` (`0.91 s`) and `JavaParser 360` (`2.10 s`).
   - Eliminate runtime `javac` on cold runs where sound (e.g., ship checked precompiled helper `.class` files built via `lib/models/build.sh` targeting the minimal compatible bytecode level and verified against sources by test, or eliminate redundant compilation/IO) and evaluate low-latency JVM startup options (such as `-XX:TieredStopAtLevel=1` on short-lived observer JVMs, verified across JDK 8/17/21/25 to preserve identical observations).
   - Keep strict process isolation for `--observed-initializer`: do **not** combine multiple independent roots into one JVM without an explicit, tested reset/isolation guarantee (matching Brief 18's boundary rule).
   - Measure matched before/after cold and warm timings on `guava`, `355` (Avro), and `360` (JavaParser) via queued jobs.

---

## Workstream 4 · Brief 18 review & soundness follow-ups (P1)

1. **JDK 8 UTF-8 surrogate replacement parity ([`lib/src/bmc/decode.rs`][bmc-decode]).**
   - Test malformed 3-byte CESU-8 surrogate sequences (`0xED 0xA0..0xBF 0x80..0xBF`) live against Temurin `8.0.512.0+9-tem` and OpenJDK 21/25.
   - If Temurin 8's `new String(byte[], int, int, StandardCharsets.UTF_8)` differs from OpenJDK 21/25 on surrogate replacement length/characters, bind the exact JDK-release behavior in `decode.rs` (or refuse that sub-case on JDK 8) and add a differential regression test so strict native proofs never disagree with the pinned JVM.
2. **Fresh Z3 solver-answer parity for native array induction (`examples/tools/targets/array_induction_native.py`, `test_array_induction_native.py`).**
   - Add `examples/tools` to `sys.path` cleanly inside `test_array_induction_native.py` so direct `unittest` runs pass without external `PYTHONPATH`.
   - Queue the four array-induction contracts (`336-first-any-length`, `337-fill-any-length`, `337-caller-any-length`, `337-caller-extra-any-length`) **without `--emit-only`** to record fresh Z3 solver-answer parity alongside `346-first-any-length`.
3. **Align `jobs/archives.py:_native()` schema probe.**
   - Apply the same compiled-schema pre-check used in `examples/tools/targets/jvm_inspect.py` inside `jobs/archives.py:_native()` so launcher-only `$JVMCONTRACT` test stand-ins fall back cleanly to Python, with a unit regression test.

---

## Implementation order and verification gates

Deliver in independently tested, committed slices (`cargo test --manifest-path lib/Cargo.toml`, `python3 lib/tools/test_costs.py run --changed`, `python3 lib/tools/test_costs.py lint`, and `python3 llm-dlc/tools/retired.py check` clean on each slice; queue all PR-gate, benchmark, and Z3 jobs through `jobs/pipeline.py submit`):

1. **Slice 1 — Kickoff baseline + concrete `<clinit>` budget + `StandardCharsets.UTF_16` (1A, 1B, 2A).** Queue the HEAD baseline of the 6 open PR gates; implement the concrete-only `<clinit>` execution budget and `StandardCharsets.UTF_16`; queue `Example 109` (`VF-015`), `codec-455`, and `jackson-1698`.
2. **Slice 2 — Open PR collection/live-view dispatch + `VF-092` validation (2B, 2C, 2D).** Close the verified post-baseline blockers on `collections-731`, `json-1078`, `json-1083`, `json-1083-fragment`, and replay `commons-cli#443` (`VF-092`) with `--assume-system-out-sink` and its observable-stream control.
3. **Slice 3 — Cold-launch / observer caching + Brief 18 soundness follow-ups (3, 4) + docs.** Fix `helper.rs` assembly cache bypass & corrupted-dir recovery, eliminate cold-launch regression, confirm JDK 8 `decode.rs` surrogate parity, collect fresh Z3 induction receipts, align `jobs/archives.py:_native()`, and update `lib/README.md`, `ARCHITECTURE.md` (if needed), and `verification/findings.md`.

### Acceptance on real workloads

| Gate | Concrete workload & expected evidence |
|---|---|
| **Concrete `<clinit>` & `VF-015`** | `Example 109` (`Hex#toDigit`) verifies cleanly under strict native/auto mode (mutated `toDigit` refuted and JVM-replayed, closing `VF-015`). `codec-455` clears `QuotedPrintableCodec.<clinit>` pc 38 and `jackson-1698` clears `CharTypes.<clinit>` pcs 128 & 213 at `--unwind 32` without raising symbolic `--unwind`; both reach qualification or a precise, justified post-`<clinit>` boundary. |
| **Strict native PR yield** | Re-run all 6 open Brief 18 PR gates (`collections-731`, `codec-455`, `jackson-1698`, `json-1078`, `json-1083`, `json-1083-fragment`) on pinned `deployments.json` artifacts with positive and deliberately false negative controls + JVM replay. Target clearing `collections-731` (fix) and JDK 8 `json-1078` / `json-1083` / `json-1083-fragment` (raising paired qualification well past Brief 18's 2/8) with zero soundness regressions on `codec-434` and `jackson-1772`. |
| **`VF-092` live validation** | Pinned `commons-cli#443` `PublicCaller#aligned(int)` verified with `--assume-system-out-sink`, plus an observable-`System.out` negative control confirming no silent unsoundness. |
| **Cold & warm observer latency** | Matched before/after queued benchmarks on `guava`, `355` (Avro), and `360` (JavaParser) showing cold runs strictly faster than pre-Brief-18 baseline (eliminating the `0.64×–0.75×` regression), assembly-job cache hits working with `JAVA_TOOL_OPTIONS` set, and corrupted-dir recovery tested. |
| **Brief 18 follow-ups** | Temurin 8u512 vs JDK 21/25 differential test on `decode.rs` CESU-8 surrogates; fresh Z3 solver receipts on `336` and all three `337` array-induction contracts; `test_array_induction_native.py` standalone pass; `jobs/archives.py:_native()` stand-in regression test. |

---

## Stopping point

Publish `llm-dlc/loops/20-strict-native-pr-verifier-expansion-results.md` containing:

- Starting and landed commit SHAs, all queued job IDs, and any updates to `lib/README.md`, `ARCHITECTURE.md`, and `verification/findings.md` (`VF-015`, `VF-092`).
- A per-PR gate table comparing Brief 18 Slice 1 (`cf401ff329cd`), Brief 20 kickoff HEAD baseline, and Brief 20 final results across all 8 PR gates (`codec-434`, `jackson-1772`, `collections-731`, `codec-455`, `jackson-1698`, `json-1078`, `json-1083`, `json-1083-fragment`), `Example 109`, and `commons-cli#443`, with parent/fix verdicts, positive and negative controls, JVM replays, and exact offline replay commands.
- A before/after cold-and-warm latency table (`wall`, `cpuSeconds`, `other`, `sym`, `peakRss`) for `guava`, `355`, and `360`, plus assembly-job cache-hit evidence.
- Explicit disposition of the JDK 8 surrogate check, fresh Z3 array-induction receipts, `jobs/archives.py` probe check, and any residual PR blocker that proved unsound or out of scope.

Close when all three slices are committed with clean tests and lint, every acceptance gate has collected evidence (or a documented sound blocker), and the results page is published. Land nothing yourself: commit with `sync.py commit` and leave admission and landing to the watcher.

## Changelog

| Date (UTC) | Revision | Change |
|---|---|---|
| 2026-12-14 | 1 | Commissioned brief 20 after auditing HEAD (`830eaac683e1`), Brief 18 PR gates and review notes, `Example 109` (`VF-015`), `VF-092`, and `lib/src/{bmc,observed,classpath}.rs`. |

[b18-res]: 18-jvmcontract-enhancements-results.md
[b18-notes]: 18-jvmcontract-enhancements.md#review--fixer-notes
[b18-pr]: 18-jvmcontract-enhancements-results.md#strict-native-pr-results
[b18-timings]: 18-jvmcontract-enhancements-results.md#before-and-after
[b18-gates]: ../../verification/experiments/jvmcontract-18/gates/
[b18-deploy]: ../../verification/experiments/jvmcontract-18/deployments.json
[r13b]: proof-backlog-sweep-2-results.md
[ex109-out]: ../../verification/experiments/proof-backlog-sweep/hex/runs/20261213-192542-example-109-strict-ascii-check-from-comp-5df886e28cb4/outcome.json
[findings]: ../../verification/findings.md
[vf092]: ../../verification/findings.md#vf-092-the-strict-native-checker-stops-on-the-formatters-default-output-stream
[bmc-unwind]: ../../lib/src/bmc/mod.rs#L3715-L3740
[bmc-bytes]: ../../lib/src/bmc/bytes.rs#L96-L106
[bmc-decode]: ../../lib/src/bmc/decode.rs
[cp-charset]: ../../lib/src/classpath.rs#L1211-L1256
[obs-helper]: ../../lib/src/observed/helper.rs
[pipe-jto]: ../../jobs/pipeline.py#L2343-L2348

## Review & Fixer Notes

Pre-landing review of `1c01a7caa6e2..9bd2f3f8f4b6` (`uolsunmv`..`ovryktns`).

- **Fixes applied:**
  - `mqlyxksx` (`49129aaf7cda`) — *Track extended concrete initializer loops separately from summarized ones* (`lib/src/bmc/mod.rs`, `lib/src/bmc/loops.rs`, `lib/tests/loops.rs`, `lib/tests/fixtures/loops/loops/Table.java`):
    - **Regression fix in concrete `<clinit>` loop tracking:** `Engine::symbolic_initializer_step()` previously triggered `Stop::Budget("... initializer became symbolic")` whenever an enclosing loop had `frame.back_edges[&head] > self.unwind`. When a concrete `<clinit>` loop was entered on an already-loose path (for example, after an earlier summarized loop in the caller), `jump()` rightly declined the concrete initializer allowance (`!path.loose`) and delegated to ordinary `summarize()` / `covered()`, leaving `back_edges[&head] == self.unwind + 1`. During `covered()`'s invariant probe, havoc'd symbolic locals then triggered a spurious `Stop::Budget` abort instead of synthesizing a loop invariant. Added `Frame::extended_heads` (recorded only when `jump()` actually takes a back edge under the concrete initializer allowance, pruned alongside `back_edges`/`symbolic_heads`/`summarized` on outer back edges, and unioned in `absorb()`), checked `frame.extended_heads.contains(&head)` in `symbolic_initializer_step()`, and added the `afterLoose` regression in `lib/tests/fixtures/loops/loops/Table.java` and `lib/tests/loops.rs`.
    - **Verification:** `cargo test --manifest-path lib/Cargo.toml --lib --test loops --test loop_countermodels --test legacy_text --test observed_countermodels` (377/377 passed), `python3 lib/tools/test_costs.py lint`, and `python3 llm-dlc/tools/retired.py check` (0 problems). Also cross-checked the full Brief 20 range with `legacy_text` across Temurin `8.0.512.0+9-tem`, `17.0.21.0+9-tem`, `21.0.13.0+9-tem`, and `25.0.5.0+8-tem`; `shipped_recorder_and_tracers_match_the_sources` across Temurin 17/21/25; `env -u PYTHONPATH python3 -m unittest examples/tools/targets/test_array_induction_native.py`; `jobs/test_archives.py` (6/6); `jobs/test_script_inventory.py` (8/8); `llm-dlc/tools/test_{architecture,fork_record,review_phase}.py` (86/86); `llm-dlc/tools/finding_numbers.py check`; and receipt/link verification of all 85 links and reported metrics in `llm-dlc/loops/20-strict-native-pr-verifier-expansion-results.md` and `verification/findings.md` (`VF-015`, `VF-092`) against collector commit `192ca6068c` and `lib/models/observer.zip` (`30600f465fec591468c0e09aba3782123a399c7b6a4a98556bdfcb5cb25650d9`).
- **Notes / follow-ups:**
  - **Jackson #1698 post-`owmktymv` gate re-run (`lib/src/bmc/reference_handles.rs`, `verification/experiments/jvmcontract-20/tables/jackson-1698.json`):** `owmktymv` (`a691953ad80f`) added Temurin 21.0.13 `AtomicReferenceArray(int)` constructor and `length`/`get`/`set`/`getAndSet` support (verified via `TextProbe#exchange` and `TextProbe#copied` in `lib/tests/legacy_text.rs`), targeting the `BufferRecycler.<init>:130` blocker from `tables/jackson-1698.json`, but `jackson-1698` was not re-queued after `owmktymv` (documented transparently in `20-strict-native-pr-verifier-expansion-results.md`). Re-running `pr_gates.py jackson-1698` on the post-Brief-20 revision is a low-cost follow-up to see whether it now qualifies or hits a next boundary.
  - **Uncached `ClassPath::atomic_array_image()` check (`lib/src/classpath.rs`):** Unlike `reference_array_handle_image()`, `atomic_array_image()` calls `matches_jdk_classes` on `AtomicReferenceArray` on each check rather than caching in a `OnceCell`. Sound and cheap for one class, but worth caching in a `OnceCell` (cleared in `with_models`/`reset_runtime_caches`) if atomic-array workloads grow.
  - **Remaining warm observer latency & open CLI boundary (`verification/experiments/jvmcontract-20/after/{guava,355,360}.json`, `verification/experiments/jvmcontract-20/commons-cli.json`, `verification/findings.md`):** Cold launches cleared the pre-Brief-18 baseline on all three workloads (`8.51×` Guava, `2.82×` Avro 355, `2.15×` JavaParser 360 vs kickoff) with verified `JAVA_TOOL_OPTIONS` cache hits and damaged-cache repair; warm Avro (`4.10×` vs pre-Brief-18) and JavaParser (`3.17×` vs pre-Brief-18) remain JVM-execution-bound below `5×`, and the single Guava warm sample (`0.245 s` vs `0.165 s` kickoff) warrants multi-sample confirmation on a quiet runner. `VF-092` (`commons-cli#443`) appropriately remains open at `Appendable.append(CharSequence)` in `HelpFormatter.appendWrappedText` (parent line 515, fix line 517) after validating `--assume-system-out-sink` and its observable `PrintStream.checkError()` negative control.
