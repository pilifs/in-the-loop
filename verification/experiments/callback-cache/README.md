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

## Base, Eligibility, and Reconciliation Since `a023b60355d1`

- **Workspace base:** `eade98198b2824190c5d5251d51e54ccf634721f` (post-Q126 `23f9dfc78842`; prior
  round Q142 landed and closed at `cf40e52d72427203a01540aa07014b90aab49e8b`).
- **Changes since `a023b60355d13a207a03cd0064baa742760873d9`:** zero changes in `lib/src/`
  ([`closure.rs`](../../../lib/src/closure.rs), [`reuse.rs`](../../../lib/src/reuse.rs),
  [`property.rs`](../../../lib/src/property.rs), [`impact.rs`](../../../lib/src/impact.rs),
  [`proof_cache.rs`](../../../lib/src/proof_cache.rs), [`classpath.rs`](../../../lib/src/classpath.rs),
  and [`spec/cache.rs`](../../../lib/src/spec/cache.rs) are identical). Only `lib/tests/` (Q142,
  Q144, `costs.json`), `lib/tools/` quick-draw reporting, and `23f9dfc78842` in
  [`verification/findings.md`](../../findings.md) landed in between; all production files, Q126
  artifacts, and test inventories remain untouched here.

## Five-Axis Findings Summary ([`results.json`](results.json))

| Route | Physical JVM (`A` -> `B`) | Missing Concrete Closure Method(s) | `jvmcontract impact` | Native Eligibility & `ClaimKey` (`A` vs `B`) | Warm vs Cold Verdicts / Diagnostic Category |
|---|---|---|---|---|---|
| `objects_hashcode` (`cb.HashCaller#m`, `result == n`) | `m(5): 5 -> 6` (`0: 0 -> 1`, `-1: -1 -> 0`); `A` holds, `B` **contradicted** | **`cb/K.hashCode()I`** (only `cb/K.class` bytes changed) | **`unchanged`** (*misleading*) | Keyable; `ClaimKey(A) == ClaimKey(B)`; dynamic `--gaps strict` routable (static `gaps` flags `Object.hashCode` for `--gaps advised`) | Solver **`open`** in `bwrap` sandbox -> `missing_code_dependency_and_misleading_impact_solver_open` (`staleProofServed: false`) |
| `method_ref_supplier` (`cb.SupplierCaller#m`, `result == 1`) | `m(5): 1 -> 2` (`0: 1 -> 2`); `A` holds, `B` **contradicted** | **`cb/A.get()I`** (only `cb/A.class` bytes changed) | **`unchanged`** (*misleading*) | Keyable; `ClaimKey(A) == ClaimKey(B)`; dynamic `--gaps strict` routable (static `gaps` flags `IntSupplier.getAsInt` for `--gaps advised`) | Solver **`open`** in `bwrap` sandbox -> `missing_code_dependency_and_misleading_impact_solver_open` (`staleProofServed: false`) |
| `direct_dispatch` (`cb.DirectCaller#m`, `result == 1`) | `m(5): 1 -> 2`; `A` holds, `B` **contradicted** | `[]` (`method cb/DirectImpl.get()I` & `dispatch cb/DirectOp.get()I` present) | **`invalidated`** (`changed method cb/DirectImpl.get()I`) | Keyable; **`ClaimKey(A) != ClaimKey(B)`** (only `closures.after` differs); 0 static/dynamic gaps | Solver **`open`** in `bwrap` sandbox -> `dependency_tracked_key_changed_solver_open` |
| `unrelated_edit` (`cb.DirectCaller#m`, `result == 1`) | `m(5): 1 -> 1` (`Unrelated.unused: 10 -> 20`); both hold | `[]` (`cb/Unrelated` excluded) | **`unchanged`** (*accurate*) | Keyable; `ClaimKey(A) == ClaimKey(B)`; 0 static/dynamic gaps | Solver **`open`** in `bwrap` sandbox -> `unchanged_behavior_and_key_solver_open` |
| `unchanged_repeat` (`cb.DirectCaller#m`, `result == 1`) | `m(5): 1 -> 1`; both hold | `[]` (identical class & closure digests) | **`unchanged`** (*accurate*) | Keyable; `ClaimKey(A) == ClaimKey(B)`; 0 static/dynamic gaps | Solver **`open`** in `bwrap` sandbox -> `unchanged_behavior_and_key_solver_open` |

### Why Both Callback Edits Escape `closure::Walk` While Remaining Dynamically Routable Under `--engine native --gaps strict`

1. **`objects_hashcode` (`java.util.Objects.hashCode(new K(n))`):**
   - In [`lib/src/closure.rs`](../../../lib/src/closure.rs) (`Walk::run`), `Insn::New` and
     `Insn::InvokeSpecial` add `class cb/K` and `method cb/K.<init>(I)V`, while
     `class_content` digests only `K`'s access flags, supertypes, annotations, and `final int n`
     field—never `K`'s unreached methods. At `invokestatic java/util/Objects.hashCode(Ljava/lang/Object;)I`,
     `cp.is_application("java/util/Objects")` is `false`, so `Walk::run` stops without walking
     `Objects.hashCode`'s internal `invokevirtual java/lang/Object.hashCode()I`. Neither
     `dispatch java/lang/Object.hashCode()I` nor `method cb/K.hashCode()I` enters `Closure.parts`.
   - Meanwhile, `("java/util/Objects", "hashCode", "(Ljava/lang/Object;)I")` is whitelisted in
     `ClassPath::checked_image_method` ([`lib/src/classpath.rs`](../../../lib/src/classpath.rs)), and
     under `--engine native --gaps strict` (the default gap mode), `property::run` skips
     `advice::scan_harness` ([`lib/src/property.rs`](../../../lib/src/property.rs)) and dispatches
     `o.hashCode()` dynamically on `path.objects[o].class == "cb/K"` in `Engine::invoke_instance`
     ([`lib/src/bmc/mod.rs`](../../../lib/src/bmc/mod.rs)) straight into `cb/K.hashCode()I`.
     (By contrast, static `jvmcontract gaps` / `--gaps advised` preflight scans without receiver
     specialization and flags `java.lang.Object.hashCode()I` at `java.util.Objects.hashCode:97`.)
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
   - Under `--engine native --gaps strict`, `Engine::step` models `LambdaMetafactory.metafactory`
     as a `Lambda` object capturing `o = new cb/A()`, and `Engine::invoke_instance` intercepts
     `path.objects[o].lambda` before any gap check, invoking `cb/Op.get()I` on `new cb/A()` and
     entering `cb/A.get()I`.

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

## Reproduction and Authorized Solver Probe Requests

1. **Static closure, impact, bytecode, `ClaimKey`, and fresh-JVM diagnostic (zero solver):**
   ```sh
   cargo build --manifest-path lib/Cargo.toml --profile test-fast --bin jvmcontract
   python3 -B verification/experiments/callback-cache/diagnose.py --static
   python3 -B verification/experiments/callback-cache/check_callback_cache.py
   ```
2. **One-at-a-time scoped 4-stage warm-vs-cold native solver probe (`a_cold`, `a_repeat`, `b_warm`, `b_cold` in fresh processes):**
   [`diagnose.py`](diagnose.py) wraps every `jvmcontract prove` subprocess in
   `systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300`
   and refuses unscoped execution without fallback (in the worker's outer `bwrap` container,
   `systemd-run --user` exits `1` on missing `$DBUS_SESSION_BUS_ADDRESS`, so `warmVsCold` stays
   `open` in [`results.json`](results.json)). On a host session with user systemd D-Bus access, run
   one route at a time:
   ```sh
   python3 -B verification/experiments/callback-cache/diagnose.py --probe objects_hashcode --out ~/.cache/in-the-loop/q180-objects-hashcode.json
   python3 -B verification/experiments/callback-cache/diagnose.py --probe method_ref_supplier --out ~/.cache/in-the-loop/q180-method-ref-supplier.json
   python3 -B verification/experiments/callback-cache/diagnose.py --probe direct_dispatch --out ~/.cache/in-the-loop/q180-direct-dispatch.json
   ```
   Expected outcome: on `objects_hashcode` and `method_ref_supplier`, `a_cold` verifies and caches
   the claim, `a_repeat` hits `Reuse::Exact`, `b_warm` hits Build A's exact `ClaimKey` and serves
   `verified` with `searchRan = false` while `b_cold` runs a fresh search and returns `violation`
   (`classification.category == "stale_proof_served"`), whereas `direct_dispatch` misses Build A's
   cache on `b_warm` (`classification.category == "keyed_miss"`). Stop at the first confirmed
   `stale_proof_served` receipt before any repair.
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
