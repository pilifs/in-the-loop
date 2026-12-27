# Callback-Only Edits and the Native Java Property Cache (`Q180` · `java/callback-cache`)

Isolated, zero-repair diagnostic under `verification/experiments/callback-cache/` asking whether
changing **only** an indirectly invoked callback body in Java can leave a cached scalar property
proof standing:

1. **`objects_hashcode` (Hypothesis 1):** `cb.HashCaller.m(int n)` returns
   `java.util.Objects.hashCode(new K(n))`, where `K` stores `n` in `final int n` and only
   `K.hashCode()` changes from `return n;` (Build A) to `return n + 1;` (Build B), under property
   `result == n`.
2. **`method_ref_supplier` (Hypothesis 2):** `cb.SupplierCaller.m(int n)` obtains `Op o = new A();`,
   binds `IntSupplier s = o::get;`, and returns `s.getAsInt()`, where only `A.get()` changes from
   `return 1;` (Build A) to `return 2;` (Build B), under property `result == 1` (the zero-parameter
   variant `m()` is also checked in [`check_callback_cache.py`](check_callback_cache.py)).
3. **Controls:**
   - **`direct_dispatch`:** `cb.DirectCaller.m(int n)` calls `o.get()` directly via
     `invokeinterface cb/DirectOp.get()I` on `new DirectImpl()`, with `DirectImpl.get()` changing
     `1 -> 2`.
   - **`unrelated_edit`:** sibling unreferenced class `cb.Unrelated.unused()` changes `10 -> 20`
     while `cb.DirectCaller`, `cb.DirectOp`, and `cb.DirectImpl` remain unchanged.
   - **`unchanged_repeat`:** identical sources compiled separately into two distinct directories.

## Base, Checkout-Bound Tool Resolution, and Reconciliation Since `a023b60355d1`

- **Workspace base:** `eade98198b2824190c5d5251d51e54ccf634721f` (post-Q126 `23f9dfc78842`; prior
  round Q142 landed and closed at `cf40e52d72427203a01540aa07014b90aab49e8b`).
- **Checkout-bound tool binding:** [`diagnose.py`](diagnose.py) resolves both the `jvmcontract` CLI
  executable and `libjvmcontract.rlib` / `libserde_json.rlib` exclusively from the active checkout's
  `cargo build --manifest-path lib/Cargo.toml --profile test-fast --bin jvmcontract --lib --offline --locked --message-format=json`
  output, links [`static_inspector.rs`](static_inspector.rs) freshly into the run's disposable
  scratch directory, and records `jvmcontractBinarySha256`, `jvmcontractRlibSha256`, and
  `staticInspectorBinarySha256` without scanning other workspaces or sharing `$HOME/.cache`
  inspector binaries. For review workspaces whose 4 GiB memory cap prevents a cold Cargo compile,
  `--prebuilt-jvmcontract PATH --prebuilt-inspector PATH` accepts explicit prebuilt binaries only
  after verifying **both** binary SHA-256 digests and all pinned Rust/Cargo source digests against
  [`results.json`](results.json).
- **Changes since `a023b60355d13a207a03cd0064baa742760873d9`:** zero changes in `lib/src/`
  ([`closure.rs`](../../../lib/src/closure.rs), [`reuse.rs`](../../../lib/src/reuse.rs),
  [`property.rs`](../../../lib/src/property.rs), [`impact.rs`](../../../lib/src/impact.rs),
  [`proof_cache.rs`](../../../lib/src/proof_cache.rs), [`classpath.rs`](../../../lib/src/classpath.rs),
  and [`spec/cache.rs`](../../../lib/src/spec/cache.rs) are identical). All production files and
  Q126 artifacts remain untouched here.

## Five-Axis Static & Physical-JVM Findings ([`results.json`](results.json))

| Route | Physical JVM (`A` -> `B`) | Missing Concrete Closure Method(s) | `jvmcontract impact` | Static `gaps`, Keyability & `ClaimKey` (`A` vs `B`) | Warm vs Cold Verdicts / Diagnostic Category |
|---|---|---|---|---|---|
| `objects_hashcode` (`cb.HashCaller#m`, `result == n`) | `m(5): 5 -> 6` (`0: 0 -> 1`, `-1: -1 -> 0`); `A` holds, `B` **contradicted** | **`cb/K.hashCode()I`** (only `cb/K.class` bytes changed) | **`unchanged`** (*misleading*) | Keyable; `ClaimKey(A) == ClaimKey(B)`; static `gaps` reports `Object.hashCode` (`staticGapFree: false`); `dynamicNativeRouting: "open"` | Unrun in `--static` -> `missing_code_dependency_and_misleading_impact_solver_open` (`staleProofServed: false`) |
| `method_ref_supplier` (`cb.SupplierCaller#m`, `result == 1`) | `m(5): 1 -> 2` (`0: 1 -> 2`); `A` holds, `B` **contradicted** | **`cb/A.get()I`** (only `cb/A.class` bytes changed) | **`unchanged`** (*misleading*) | Keyable; `ClaimKey(A) == ClaimKey(B)`; static `gaps` reports `IntSupplier.getAsInt` (`staticGapFree: false`); `dynamicNativeRouting: "open"` | Unrun in `--static` -> `missing_code_dependency_and_misleading_impact_solver_open` (`staleProofServed: false`) |
| `direct_dispatch` (`cb.DirectCaller#m`, `result == 1`) | `m(5): 1 -> 2`; `A` holds, `B` **contradicted** | `[]` (`method cb/DirectImpl.get()I` & `dispatch cb/DirectOp.get()I` present) | **`invalidated`** (`changed method cb/DirectImpl.get()I`) | Keyable; **`ClaimKey(A) != ClaimKey(B)`** (only `closures.after` differs); `staticGapFree: true`; `dynamicNativeRouting: "open"` | Unrun in `--static` -> `dependency_tracked_key_changed_solver_open` |
| `unrelated_edit` (`cb.DirectCaller#m`, `result == 1`) | `m(5): 1 -> 1` (`Unrelated.unused: 10 -> 20`); both hold | `[]` (`cb/Unrelated` excluded) | **`unchanged`** (*accurate*) | Keyable; `ClaimKey(A) == ClaimKey(B)`; `staticGapFree: true`; `dynamicNativeRouting: "open"` | Unrun in `--static` -> `unchanged_behavior_and_key_solver_open` |
| `unchanged_repeat` (`cb.DirectCaller#m`, `result == 1`) | `m(5): 1 -> 1`; both hold | `[]` (identical class & closure digests) | **`unchanged`** (*accurate*) | Keyable; `ClaimKey(A) == ClaimKey(B)`; `staticGapFree: true`; `dynamicNativeRouting: "open"` | Unrun in `--static` -> `unchanged_behavior_and_key_solver_open` |

### Static Code-Closure Mechanism and Classifier Evidence Requirements

1. **`objects_hashcode` (`java.util.Objects.hashCode(new K(n))`):**
   - In [`lib/src/closure.rs`](../../../lib/src/closure.rs) (`Walk::run`), `Insn::New` and
     `Insn::InvokeSpecial` add `class cb/K` and `method cb/K.<init>(I)V`, while
     `class_content` digests only `K`'s access flags, supertypes, annotations, and `final int n`
     field—never `K`'s unreached methods. At `invokestatic java/util/Objects.hashCode(Ljava/lang/Object;)I`,
     `cp.is_application("java/util/Objects")` is `false`, so `Walk::run` stops without walking
     `Objects.hashCode`'s internal `invokevirtual java/lang/Object.hashCode()I`. Neither
     `dispatch java/lang/Object.hashCode()I` nor `method cb/K.hashCode()I` enters `Closure.parts`.
2. **`method_ref_supplier` (`Op o = new A(); IntSupplier s = o::get; return s.getAsInt();`):**
   - `javac --release 17 -g -parameters` emits `invokedynamic #0:getAsInt(Lcb/Op;)Ljava/util/function/IntSupplier;`
     at PC `14` referencing `LambdaMetafactory.metafactory` with bootstrap argument
     `MethodHandle REF_invokeInterface (kind 9) cb/Op.get:()I`.
   - In [`lib/src/closure.rs`](../../../lib/src/closure.rs), `Insn::InvokeDynamic` pushes
     `handle.member` (`cb/Op.get()I`) onto `work` **without** calling
     `self.dispatch_targets(&handle.member)` for virtual/interface method handles (`kind` 5 or 9).
     Because `cb/Op.get()I` is `abstract` (`code == None`), `Walk::run` records
     `method cb/Op.get()I` (`abstract`) and stops; `s.getAsInt()` records
     `dispatch java/util/function/IntSupplier.getAsInt()I` (empty, since `cb/A` implements `cb/Op`,
     not `IntSupplier`). `method cb/A.get()I` never enters `Closure.parts`.
3. **Strict 4-stage warm-vs-cold classification ([`test_classify.py`](test_classify.py)):**
   - Static mode never asserts dynamic `--engine native --gaps strict` routability or warm verdicts.
   - When `--probe ROUTE` executes, `classify_route` requires:
     - identical `binarySha256` (matching `canonicalClaimA.tools.binary`), identical normalized
       `prove` command across all four stages (`a_cold`, `a_repeat`, `b_warm`, `b_cold`), four
       distinct fresh `--work` directories, separate Build A and Build B `--classes` directories,
       and isolated `cache_a`, `cache_b_warm`, and empty `cache_b_cold` directories;
     - matching `target`, `assert`, `assume`, `throws`, `domain`, and `stated` bounds/gap-mode/models/checker
       across decided wire outcomes;
     - separation of external/internal timeouts (`timeout_or_resource_limit`) and non-JSON crashes or
       malformed wire exits (`tool_or_environment_failure`) from genuine `unverifiable` or `--cache`
       refusals (`safe_refusal`);
     - a stored verified cache entry for `claimKeyA` with non-empty `provenance` after `a_cold`'s
       fresh search, an exact non-search `a_repeat` cache hit matching that `(claimKeyA, provenance)`,
       an exact non-search `b_warm` cache hit matching that `(claimKeyA, provenance)` and stored
       cache entry, and a fresh-search `b_cold` `violation` before reporting `stale_proof_served`.

### Non-Code `ClaimKey` Dependencies

Outside `closures.after`, [`diagnose.py`](diagnose.py) and
[`check_callback_cache.py`](check_callback_cache.py) verify that `spec::cache::key`
(`sha256("jvmcontract canonical claim, projection 1\n" + canonical_json)`) changes on any edit to:
`tools.binary` (`std::env::current_exe()` bytes—demonstrated directly by
`inspectorBinaryKeyA != claimKeyA`), `tools.jdk` (`$JAVA_HOME/release` SHA-256), `tools.models`
(embedded JDK model classes digest or `--no-models`), `tools.checker` (gap mode, solver, shrink,
confirm, `--java-home`, or `JVMCONTRACT_JAR_RELEASE`), `bounds.unwind`, `bounds.max_array_length`,
`assumptions` (`--assert`, `--assume`, `--throws`, `--nullable`, `--may-alias`, `--plan`), and
`contract.inputs[].name` (compiling without `javac -parameters` renames `n` to `arg0`). It is
invariant to `--work`, `--cache`, `--timeout`, `--classes` directory paths, and wall-clock time
(stored only in `ResultRecord.provenance`).

## Reproduction and Authorized Scoped Solver Probes

1. **Static closure, impact, bytecode, `ClaimKey`, unit guards, and fresh-JVM diagnostic (zero solver):**
   ```sh
   python3 -B verification/experiments/callback-cache/diagnose.py --static
   python3 factory test run verification/experiments/callback-cache/test_classify.py
   python3 -B verification/experiments/callback-cache/check_callback_cache.py
   ```
2. **One-at-a-time scoped 4-stage warm-vs-cold native solver probes (`a_cold`, `a_repeat`, `b_warm`, `b_cold` in fresh processes, controls first):**
   [`diagnose.py`](diagnose.py) wraps every `jvmcontract prove` subprocess in
   `systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300`
   and refuses unscoped execution without fallback. On a host session with user systemd D-Bus
   access, run controls first and stop at the first confirmed `stale_proof_served` or
   `fresh_checker_mistake` receipt before any repair:
   ```sh
   python3 -B verification/experiments/callback-cache/diagnose.py --probe direct_dispatch --out ~/.cache/in-the-loop/q180-direct-dispatch.json
   python3 -B verification/experiments/callback-cache/diagnose.py --probe unrelated_edit --out ~/.cache/in-the-loop/q180-unrelated-edit.json
   python3 -B verification/experiments/callback-cache/diagnose.py --probe unchanged_repeat --out ~/.cache/in-the-loop/q180-unchanged-repeat.json
   python3 -B verification/experiments/callback-cache/diagnose.py --probe objects_hashcode --out ~/.cache/in-the-loop/q180-objects-hashcode.json
   python3 -B verification/experiments/callback-cache/diagnose.py --probe method_ref_supplier --out ~/.cache/in-the-loop/q180-method-ref-supplier.json
   ```
3. **Bounded verification job request (validated with `--dry-run`, unsubmitted per Q180 rules):**
   ```sh
   python3 jobs/pipeline.py submit --dry-run --purpose verify --workload verification \
     --title "Q180 warm vs cold native property cache comparison on callback edits" \
     --description "Run the isolated Q180 callback-cache 4-stage fresh-process native property checks (a_cold, a_repeat, b_warm, b_cold) on objects_hashcode." \
     --capability jvmcontract:native --requires cargo --requires javac --requires java \
     --phase proof \
     --step "callback-cache" "python3 -B verification/experiments/callback-cache/diagnose.py --probe objects_hashcode --out q180-objects-hashcode.json" \
     --output q180-objects-hashcode.json \
     --expected "exits 0 with complete 4-stage JSON evidence distinguishing warm cache reuse from cold refutation" \
     --cpus 2 --memory 4G --duration 2m --timeout 5m
   ```
