# Lift Equivalence Translation Validator (`Q182`)

Independent bytecode translation validator for read-only Java helper lifting (`jvmcontract::reuse::footprint::lift`), prepared under `java/lift-equivalence` (Edition 1) on base revision `80ac408df4819dea8a1f0b61a4467a0d070371af`.

## Scope and Relationship to Prior Studies

In `jvmcontract`, summary reuse lifts an eligible read-only instance helper `C.m(P_1, ..., P_k) -> R` into a synthetic `public static` method `C$Footprint$m.m(P_1, ..., P_k, F_1, ..., F_n) -> R` by removing `this` from local slot `0` and replacing every `aload_0; getfield f` read of a receiver field with a direct load of the corresponding field parameter ([`lib/src/reuse/footprint.rs`](../../../lib/src/reuse/footprint.rs), [`lib/src/reuse.rs`](../../../lib/src/reuse.rs), and [`llm-dlc/loops/application-core-reuse.md`](../../../llm-dlc/loops/application-core-reuse.md)).

- **Q142** (`cf40e52d7242`) checked caller call-site rewrite wiring across fresh and cached paths.
- **Q144** (`0c879ba838c2`) exercised summary-adapter branch routing on deliberately distinguishable synthetic targets on a physical JVM ([`lib/tests/summary_adapter_routes.rs`](../../../lib/tests/summary_adapter_routes.rs)).
- **Q182 (this experiment)** fills the remaining local translation gap: given the actual `.class` bytes of an original helper (and any reachable application classes) together with a caller-owned lift request and the emitted lifted `.class` bytes, [`validate_lift.py`](validate_lift.py) independently verifies whether the emitted static method obeys the step-preserving lift transformation over **100% of the instruction inventory on both sides**, without trusting any producer-supplied list of transformed reads or sampling only finite test inputs.

All files live strictly inside `verification/experiments/lift-equivalence/` with zero production changes and zero dependency on provisional campaign code.

## Directory Layout

| Path | Role |
| --- | --- |
| [`validate_lift.py`](validate_lift.py) | Standalone Python 3 stdlib translation validator (independent JVMS Ch. 4 class reader, JVMS Ch. 6 bytecode decoder, read-footprint & static-callee analyzer, 2-slot `long` & tagged-array frame verifier, 100% step-inventory bijection checker, and strict provenance pin verifier). Zero imports from `jvmcontract` or [`extract_lifts.py`](extract_lifts.py). |
| [`extract_lifts.py`](extract_lifts.py) | Disposable extractor and physical-JVM corroborator. Stages a 0-byte-modified copy of `lib/` in `~/.cache/in-the-loop/` scratch, invokes unmodified `jvmcontract::reuse::footprint::{footprint, lift}` on compiled Java helpers, runs [`validate_lift.py`](validate_lift.py) and `java -Xverify:all` differential checks across positive pairs and negative controls, and writes the tracked artifacts, requests, and summary receipt. |
| [`check_lift_equivalence.py`](check_lift_equivalence.py) | Fast (`< 3 s`) offline `unittest` suite checking validator independence, all 6 committed genuine producer pairs, strict provenance pins, independent read-set derivation, harmless encoding shifts, semantic mismatch detection at exact offending instructions, `invalid_classfile` vs `unsupported_fragment` separation, and physical-JVM boundary/mutant corroboration. |
| `requests/*.json` | Caller-owned lift validation requests pinning target/lifted signatures, ordered field parameters, and SHA-256 provenance of original `.class` bytes, lifted `.class` bytes, Java sources, producer Rust files, and JDK/Rust tool identities. |
| `artifacts/*.artifact.json` | Reproducible UTF-8 JSON bundles holding the exact hex-encoded `.class` bytes and SHA-256 digests of compiled original classes and genuine `reuse::footprint::lift` outputs (root `.gitignore` ignores raw `*.class` outside `examples/**/fixtures/` and `lib/models/classes/`). [`validate_lift.py`](validate_lift.py) accepts both `artifactBundle` requests and raw `--original-class` / `--lifted-class` files. |
| [`results/summary.json`](results/summary.json) | Machine-readable verdicts, instruction inventories, slot maps, and physical-JVM differential corroboration counts. |

## Pinned Inputs and Tool Identities

All committed artifacts and results in [`results/summary.json`](results/summary.json) were produced on base `80ac408df4819dea8a1f0b61a4467a0d070371af` with:

- **JDK compiler**: `javac 25.0.5` (`javac -g -parameters -proc:none -nowarn`)
- **JVM runtime**: `OpenJDK Temurin-25.0.5+8` (`java -Xverify:all -XX:-OmitStackTraceInFastThrow`)
- **Rust toolchain**: `rustc 1.99.1 (58cf8f9c3 2026-10-13)`, `cargo 1.99.1 (5f94df478 2026-08-27)`
- **Crate manifest digest** (`libCrateManifestSha256`): `f64b53292ede40ea57e9313c514043fda957c4c02e369659a1153093984a8554`
- **Producer Rust source digests**:
  - [`lib/src/reuse/footprint.rs`](../../../lib/src/reuse/footprint.rs): `ee80d53c79a984451497154490e09b39622c4c9d87bf5f31d2a2dd558e249538`
  - [`lib/src/reuse.rs`](../../../lib/src/reuse.rs): `3091df73367f38152c17ad779c7be5ded967e419107739ea43d118a784f81ea2`
  - [`lib/src/classfile/mod.rs`](../../../lib/src/classfile/mod.rs): `80f87a91c658336470cc6826e6ef3327401f22041b3d270fd188b8e293d7c155`
  - [`lib/src/classfile/bytecode.rs`](../../../lib/src/classfile/bytecode.rs): `4adb7830256075163ba4124ad92a951ea16141c03d3d38fed6d25fa315869092`
  - [`lib/src/classfile/writer.rs`](../../../lib/src/classfile/writer.rs): `eb10007762867f986a2b51dbf0621f48eaaef906b61c8c91afbf5bb5338c1649`
  - [`lib/src/equivalence.rs`](../../../lib/src/equivalence.rs): `c6cb80df12267ee724d19773e46f9c879604832620ba5b100c1942d30a06d841`

Unless `--skip-pins` is explicitly passed, [`validate_lift.py`](validate_lift.py) requires `request.pins` and separates two provenance checks in `artifacts`:

- **Cryptographically verified `.class` byte pins (`classBytePinsVerified`)**: exact class-set equality and SHA-256 comparison of every supplied original `.class` file (`originalClassSha256ByInternalName`) and the lifted `.class` file (`liftedClassSha256`) against the decoded bytes in memory.
- **Recorded provenance metadata (`provenanceMetadataRecorded`)**: `javaSourceSha256`, `producerRustFiles`, and `toolIdentities` are checked to be present and non-empty in `request.pins` as recorded metadata; [`validate_lift.py`](validate_lift.py) never infers missing entries from or hashes a nearby checkout.

Missing, empty, or stale entries fail immediately as `mismatch` (`missing_pin`, `source_pin_mismatch`, or `lifted_pin_mismatch`).

## Supported Bytecode Fragment and Verdict Taxonomy

[`validate_lift.py`](validate_lift.py) emits four distinct machine-readable verdicts and exit codes:

1. `accepted` (exit `0`): decodable class files, original helper within the supported read-only fragment, `.class` byte pins verified and provenance metadata recorded, abstract frames verified on the target helper, reachable static application callees, and lifted method, and 100% of original and lifted instructions reconciled under the checked slot and control-flow bijection.
2. `mismatch` (exit `1`): structurally decodable class files and eligible original helper, but the lifted class/method violates the lift specification, fails lifted frame/slot-bounds checking (`frame_type_or_bounds`, e.g., under-allocated `max_stack`/`max_locals` or slot mapping mismatch), or fails provenance pin checks (reports `category` and `firstOffendingInstruction`).
3. `invalid_classfile` (exit `2`): malformed `.class` binary structure (magic/version/constant pool, truncated or trailing bytes, invalid UTF-8/descriptors) or undecodable JVMS Ch. 6 instruction stream (category-2 `ldc` misuse, unknown opcodes, out-of-bounds or mid-instruction branch/exception targets). Note that `invalid_classfile` is a structural/instruction-decoding check and does not claim full JVMS `4.10` `StackMapTable` verification of arbitrary non-target methods on every supplied class; verifier-invalid local/stack frame or slot-mapping defects on decodable target bytecode report `unsupported_fragment` (on the original) or `mismatch` (on the lift).
4. `unsupported_fragment` (exit `3`): structurally decodable `.class` file, but the original helper (or a reachable static callee) falls outside the supported read-only fragment:
   - Concrete, non-static, non-synchronized, non-native, non-abstract class method with non-float primitive parameters (`Z`, `B`, `C`, `S`, `I`, `J`), non-void non-float primitive return type, and empty `exception_table`.
   - Non-overridable on the supplied application classpath (private, final, final class, or no overriding subclass on the classpath, with all `PermittedSubclasses` present) and no field-name hiding along the superclass chain.
   - Local slot `0` (`this`) is never overwritten or incremented and is loaded **only** in contiguous `aload_0; getfield` pairs whose `getfield` PC is never a branch target and resolves to a **non-static, non-`volatile`** (`ACC_VOLATILE` excluded) receiver field of non-float primitive or 1D non-float primitive array type (`[Z`, `[B`, `[C`, `[S`, `[I`, `[J`).
   - Allowed operations: integer/long constant pushes, typed local loads/stores (`Int`, `Long`, and `Ref` holding a tagged receiver-field 1D primitive array), `iinc`, 32/64-bit two's-complement integer arithmetic and bitwise shifts (`Add`, `Sub`, `Mul`, `Neg`, `Shl`, `Shr`, `Ushr`, `And`, `Or`, `Xor`), `Div`/`Rem` **only** when immediately preceded by an unbranched non-zero literal push of matching kind, integer conversions (`i2l`, `l2i`, `i2b`, `i2c`, `i2s`), `lcmp`, `arraylength` and typed primitive `ArrayLoad` matching the tagged receiver-field array's element descriptor, category-safe stack manipulation (`pop`, `pop2`, `dup*`, `swap`), `IfZero`, `IfICmp`, `Goto`, `ireturn`/`lreturn`, and `invokestatic` either to an explicit symbol allowlist of pure, total, state-free JDK integer/long functions (`APPROVED_JDK_PURE_STATIC_METHODS`, such as `Math.{min,max}(II)I`, `Math.{min,max}(JJ)J`, and total `Integer`/`Long` bit-twiddling/comparison helpers — excluding throwing `*Exact` / `divideUnsigned` methods) or to non-recursive, `<clinit>`-free concrete static application methods verified in the same pure primitive sub-fragment.
   - Explicitly refused: `volatile` receiver fields (whose JMM acquire semantics on repeated reads are not preserved by one-time parameter lifting), `putfield`, `getstatic`, `putstatic`, `aaload`, `ArrayStore`, object/array allocation (`new`, `newarray`, `anewarray`, `multianewarray`), `athrow`, exception handlers, `monitorenter`/`monitorexit`, `invokevirtual`/`invokespecial`/`invokeinterface`/`invokedynamic`, non-allowlisted JDK calls (e.g., `Math.addExact`), floating-point operations, `tableswitch`/`lookupswitch`/`jsr`/`ret`, reference equality/null branches (`if_acmpeq`/`if_acmpne`/`ifnull`/`ifnonnull`), variable divisors (potential `ArithmeticException`), and control-flow joins merging two distinct receiver array fields (`("Array", f_1) != ("Array", f_2)`).

## Step-Preservation Argument, Assumptions, and Trust Boundary

Let the original method have parameter slot width $P = \sum_j \text{slots}(P_j)$ (occupying original slots $1 \dots P$) and let the caller-requested `fieldOrder` $(F_1, \dots, F_m)$ be a verified duplicate-free superset of the independently derived receiver field reads with total field slot width $W = \sum_r \text{slots}(F_r)$. The validator checks the following slot map $\sigma$:

- Original slot $0$ (`this`) is removed. Every fused logical step $k$ of the form `aload_0; getfield F_r` (where `getfield` is unbranched) maps to `Load(kind(F_r), slot(F_r))` at lifted instruction $k$, with $\text{slot}(F_r) = P + \sum_{q < r} \text{slots}(F_q)$.
- Every original parameter slot $s \in [1, P]$ maps to lifted slot $s - 1 \in [0, P - 1]$ (without straddling $P$ for 2-slot `long` loads/stores).
- Every scratch local slot $s > P$ maps bijectively to lifted slot $s - 1 + W \ge P + W$, disjoint from both parameter slots $[0, P - 1]$ and field-parameter slots $[P, P + W - 1]$.
- Every `Store` or `IInc` in the lifted method touching any field-parameter slot in $[P, P + W - 1]$ is rejected (`field_parameter_mutated`).
- Every remaining logical step $k \in [0, N - 1]$ matches 1-to-1 in resolved operation, constant value, callee symbol, stack-tag pre-state (including `LongLo`/`LongHi` pairs and per-field `("Array", F_r)` tags), and target step index (`orig_pc_to_step[dest_orig] == lift_pc_to_step[dest_lift]`), leaving **zero unaccounted instructions** on either side. Harmless bytecode encoding differences (`iload_1` vs `iload 0` vs `wide iload 0`, `iconst_0` vs `bipush`/`sipush`/`ldc`, `goto` vs `goto_w`, and changed constant-pool indexes or PC byte offsets) are accepted and counted once resolved semantics and $\sigma$ match.

### Why Checked Correspondence Preserves Execution Steps

Under the following explicit environment preconditions:

1. **Non-null receiver** $r \ne \text{null}$ at the original instance call site (null-receiver `NullPointerException` is the caller/adapter's responsibility prior to helper entry),
2. **Same initial arguments and live field values** (each lifted field parameter $F_r$ is passed the current value $r.F_r$ at call entry, including the identical heap reference for any 1D primitive array field, even if array elements were mutated between earlier and current calls),
3. **Fixed resolution and verified, already-initialized classes** (no dynamically loaded overriding subclass; reachable application static callees have no `<clinit>`),
4. **Non-`volatile` fields and no concurrent heap interference or side effects** during the call (`ACC_VOLATILE` fields are explicitly refused, and neither the helper nor its verified static callees write fields, arrays, or locks), and
5. **Sufficient JVM stack and heap resources** (modulo asynchronous `VirtualMachineError`),

induction on execution step $t$ relates original JVM frame $(k_t, S_t, L_t)$ and lifted JVM frame $(k_t, S'_t, L'_t)$ at identical logical step index $k_t$:

- **Operand stack equality**: $S_t = S'_t$ word-for-word (every 32-bit `int`, 64-bit two's-complement `long` pair, and heap 1D primitive array reference is identical).
- **Local invariant**: for every initialized slot $s \ge 1$ at $k_t$, $L_t[s] = L'_t[\sigma(s)]$, and for every field $F_r$, $L'_t[\text{slot}(F_r)] = r.F_r$ throughout execution because $r.F_r$ is never mutated on the heap and `[slot(F_r) .. slot(F_r) + slots(F_r))` is never written in $L'$.
- **Java wrap and exact exception class**:
  - `ReadReceiverField(F_r)` (`aload_0; getfield F_r` with $r \ne \text{null}$) cannot throw after resolution and pushes $r.F_r$; lifted `Load(kind(F_r), slot(F_r))` cannot throw and pushes $L'_t[\text{slot}(F_r)] = r.F_r$.
  - 32-bit `int` and 64-bit `long` arithmetic, shifts, and narrowing/widening conversions execute identical JVMS Ch. 6 operations on identical bit-patterns, preserving Java two's-complement signed wrap-around (`Long.MAX_VALUE + 1L == Long.MIN_VALUE`) identically; `Div`/`Rem` have verified non-zero literal divisors so `ArithmeticException` cannot occur.
  - `arraylength` and typed primitive `ArrayLoad` pop identical array reference $a = r.F_r$ and identical index $i$: if $a = \text{null}$, both throw `java.lang.NullPointerException` at step $k_t$; if $a \ne \text{null}$ and $i < 0 \lor i \ge a.\text{length}$, both throw `java.lang.ArrayIndexOutOfBoundsException` at step $k_t$; otherwise both read $a[i]$ from the same current heap array.
  - Conditional/unconditional branches evaluate identical conditions on $S_t = S'_t$ and transition to identical next step index $k_{t+1}$; `ireturn`/`lreturn` return identical values.

### Trusted Components and Explicit Non-Claims

- **Trusted**: [`validate_lift.py`](validate_lift.py)'s Python 3 stdlib JVMS Ch. 4/6 decoder and frame/step checker (~650 lines of core logic), and the unmechanized bisimulation argument above linking checked step correspondence to JVMS Ch. 6 operational semantics.
- **Not claimed**:
  - **No cross-version equivalence**: `rates-capped` (`i < tiers.length && i < 8`) is accepted against **its own lift**, whereas comparing `rates-indexed` against `rates-capped`'s lift (`M7`) is rejected at step `7`.
  - **No adapter-routing or caller-rewrite claim**: caller `invokestatic` rewriting (Q142) and multi-version summary-adapter branching / null-receiver guards (Q144) live outside this validator.
  - **No general soundness proof of `reuse::footprint::lift`**: this is a per-pair translation validator over actual `.class` bytes, not a mechanized proof that the Rust generator is sound on unseen inputs.
  - **Structural CFG strictness**: semantically equivalent CFG rewrites (such as breaking early from `rates-indexed` when `lines <= i`, which computes the same sum because `tiers.length` was already checked at `i = 0` and `i` only increases) are rejected as `wrong_branch_destination` because the validator checks 1-to-1 structural step bisimulation rather than general loop equivalence.

## Validation Results

### 1. Genuine Producer Outputs (`accepted`, exit `0`, `0` JVM Mismatches)

| Request ID | Original Helper -> Lifted Static Method | Orig Insns | Fused Field Reads | Lifted Steps | Unaccounted (Orig / Lift) | Harmless Encoding Diffs | `java -Xverify:all` Samples (Mismatches) |
| --- | --- | ---: | ---: | ---: | :---: | ---: | ---: |
| [`rates-indexed`](requests/rates-indexed.json) | `a/Rates.fee(I)J` -> `a/Rates$Footprint$fee.fee(IJ[I)J` | 25 | 3 | 22 | `0 / 0` | 16 | `812 (0)` |
| [`rates-foreach`](requests/rates-foreach.json) | `a/Rates.fee(I)J` -> `a/Rates$Footprint$fee.fee(IJ[I)J` | 33 | 2 | 31 | `0 / 0` | 24 | `812 (0)` |
| [`rates-capped`](requests/rates-capped.json) | `a/Rates.fee(I)J` -> `a/Rates$Footprint$fee.fee(IJ[I)J` | 28 | 3 | 25 | `0 / 0` | 18 | `812 (0)` |
| [`rates-indexed-superset-field`](requests/rates-indexed-superset-field.json) | `a/Rates.fee(I)J` -> `a/Rates$Footprint$fee.fee(IJJ[I)J` (`floor:J` unread) | 25 | 3 | 22 | `0 / 0` | 16 | `36 (0)` |
| [`heldback-window-checksum`](requests/heldback-window-checksum.json) | `b/WindowLedger.checksum(IJ)J` -> `...checksum(IJJS[I)J` (`MathUtil.mix`, `Math.max`) | 45 | 5 | 40 | `0 / 0` | 32 | `540 (0)` |
| [`heldback-indexed-element`](requests/heldback-indexed-element.json) | `b/WindowLedger.elementAt(I)J` -> `...elementAt(IJSJ[I)J` (`11` AIOOBE, `7` NPE) | 13 | 3 | 10 | `0 / 0` | 7 | `21 (0)` |
| `H1-harmless-encoding-rates-indexed` | `a/Rates.fee(I)J` -> re-encoded `(IJ[I)J` (`lload_1`, `ldc #3`, `aload_3`, `wide iload 0`, `goto_w`) | 25 | 3 | 22 | `0 / 0` | 16 | `812 (0)` |

Notice that even on the 6 unmodified producer outputs, `CodeBuilder` in [`lib/src/classfile/writer.rs`](../../../lib/src/classfile/writer.rs) emits 2-byte `iload 0` / `lstore 4` where `javac` emitted 1-byte `iload_1` / `lstore_2`, shifting nearly every PC offset and constant-pool index; `H1` additionally exercises `ldc`, `wide iload`, `goto_w`, and padded 2-slot constant-pool permutation.

### 2. Semantic Mismatch Controls (`mismatch`, exit `1`, Refreshed Disposable Metadata + JVM Corroboration)

Before reading any worker output, reviewer `lc-r-5` recorded two independent predictions in `/home/filip/.cache/in-the-loop/lc-r-5-q182.YsqkDsm6/prediction.md` (`SHA-256: 16cbe9f9280b66b745ae356dccb0eb36a0d6b6e64fd355b166daf2f4935bcc19`, log `/home/filip/.cache/in-the-loop/lc-r-5-q182.YsqkDsm6/own.log` `SHA-256: f75b53326ac46c67b3732d97a8550472f50294445bfb43a54fbcf5f52ea1b770`), corroborated verbatim in `M2` and `M3` below:

| Control ID | Mutation (with Refreshed Disposable `liftedClassSha256`) | Validator Verdict & Category | First Offending Step | Physical JVM (`java -Xverify:all`) Outcome |
| --- | --- | --- | --- | --- |
| `M1-wrong-field-slot-base-to-floor` | Read `floor:J` (`lload 3`) instead of `base:J` (`lload 1`) in `rates-indexed-superset-field` | `mismatch` (`wrong_field_slot_mapping`) | Step `0` (`orig pc 0` `aload_0; getfield base` vs `lift pc 0` `lload 3`) | `24 / 36` diverge (`base=0x5_0000_0000L, floor=7 -> 21474836480 vs 7`) |
| `M2-wrong-local-slot-lines-to-i-reviewer-prediction` | Load loop index `i` (`iload 6`) instead of mapped `lines` (`iload 0`) in `rates-indexed` (`lc-r-5` prediction #2) | `mismatch` (`wrong_local_slot_mapping`) | Step `8` (`orig pc 18` `iload_1` vs `lift pc 15` `iload 6`) | `406 / 812` diverge; at `base=4294967301, lines=1, tiers=[41]` gives `4294967342` vs `4294967301` |
| `M3-wrong-loop-bound-capped-8-to-9-reviewer-prediction` | Change lifted loop cap `bipush 8` -> `bipush 9` in `rates-capped` (`lc-r-5` prediction #1) | `mismatch` (`operation_mismatch`) | Step `9` (`orig pc 20` `bipush 8` vs `lift pc 17` `bipush 9`) | `55 / 812` diverge; at `base=4294967301, tiers=[0..0,37]`: `lines=8` agrees (`4294967301`), `lines=9` gives `4294967301` vs `4294967338`, and after live write `tiers[8]=-11` gives `4294967301` vs `4294967290` |
| `M4-wrong-branch-condition-le-to-lt` | Change `if_icmple` -> `if_icmplt` in `rates-indexed` | `mismatch` (`wrong_branch_condition`) | Step `10` (`orig pc 21` `if_icmple` vs `lift pc 19` `if_icmplt`) | `162 / 812` diverge (`base=0, lines=0, tiers=[41] -> 0 vs 41`) |
| `M5-wrong-branch-destination-single-iteration` | Retarget loop back-edge `goto` to `lload 4; lreturn` in `rates-indexed` | `mismatch` (`wrong_branch_destination`) | Step `19` (`orig pc 38` `goto 8` vs `lift pc 36` `goto 39`) | `244 / 812` diverge (`base=0, lines=2, tiers=[100,200] -> 300 vs 100`) |
| `M6-field-parameter-slot-mutated` | Overwrite protected `base:J` slot (`lstore 1` instead of `lstore 4` on `s += tiers[i]`) | `mismatch` (`field_parameter_mutated`) | Step `17` (`orig pc 34` `lstore_2` vs `lift pc 31` `lstore 1`) | `406 / 812` diverge (`base=4294967301, lines=1, tiers=[41] -> 4294967342 vs 4294967301`) |
| `M7-cross-version-indexed-orig-vs-capped-lift` | Compare `rates-indexed` original against `rates-capped` genuine lift | `mismatch` (`wrong_branch_destination`) | Step `7` (`orig pc 15` `if_icmpge` -> step `20` vs `lift pc 12` -> step `23`) | `55 / 812` diverge (`lines >= 9, tiers.length >= 9`) |

### 3. Invalid Class Files (`invalid_classfile`, exit `2`) and Unsupported Fragments (`unsupported_fragment`, exit `3`)

- **Invalid class files (`exit 2`)**: `I1-bad-magic` (`0xCAFEBABF`), `I2-mid-instruction-branch-target` (`goto` landing inside `sipush`), `I3-truncated-classfile`, `I4-trailing-bytes`, and `ldc` referencing a category-2 `CONSTANT_Long`.
- **Unsupported fragments (`exit 3`)**: `U1-exception-handler` (`try`/`catch`), `U2-field-mutation` (`base += n` / `putfield`), `U3-external-or-virtual-call` (`System.nanoTime()`), `U4-variable-division-may-throw` (`base / (long) n` at `pc 6`), `U5-ambiguous-array-reference-join` (`n > 0 ? a : b` at `pc 15`), `U6-overridden-package-visible-helper` (`u.Sub extends u.Bad`), plus receiver escape (`aload_0; pop`).

## Reproduction Commands

1. **Fast offline validation of one caller-owned request (`< 0.1 s`, zero Cargo)**:
   ```sh
   python3 -B verification/experiments/lift-equivalence/validate_lift.py \
     --request verification/experiments/lift-equivalence/requests/rates-indexed.json --json
   ```

2. **Fast offline replay of all 6 saved producer requests & unit + JVM boundary suite (`< 3 s`, zero Cargo)**:
   ```sh
   python3 -B verification/experiments/lift-equivalence/extract_lifts.py --verify-saved
   python3 -B verification/experiments/lift-equivalence/check_lift_equivalence.py -v
   ```

3. **Full scratch regeneration from unmodified `jvmcontract::reuse::footprint::lift` + physical JVM sweep (~83 s, enforcing the required 5-minute / 4 GiB cgroup cap)**:
   - Verify live regeneration without modifying the committed checkout evidence (`--no-write`), or write copies to a scratch directory (`--output-dir` under `~/.cache/in-the-loop/`):
     ```sh
     systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
       choom -n 500 -- timeout 300 \
       python3 -B verification/experiments/lift-equivalence/extract_lifts.py --no-write
     ```
     ```sh
     systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
       choom -n 500 -- timeout 300 \
       python3 -B verification/experiments/lift-equivalence/extract_lifts.py \
       --output-dir ~/.cache/in-the-loop/lift-equivalence-regen
     ```
   - Passing `--write-checkout` overwrites `artifacts/`, `requests/`, and `results/summary.json` in place; omit `--write-checkout` whenever preserving the initial committed evidence.
   - In a container or session without a user D-Bus bus for `systemd-run --user`, do **not** run unscoped Cargo regeneration (which lacks the 4 GiB cgroup cap); leave live regeneration to a host user-`systemd` session and run the offline replay commands (steps 1 and 2) instead.

## What Reopens This Evidence

Re-run [`extract_lifts.py`](extract_lifts.py) (under the `systemd-run --user` 4 GiB scope) and [`check_lift_equivalence.py`](check_lift_equivalence.py) (or extend the fragment explicitly) if any of the following change:

1. Any byte in [`lib/src/reuse/footprint.rs`](../../../lib/src/reuse/footprint.rs), [`lib/src/reuse.rs`](../../../lib/src/reuse.rs), [`lib/src/classfile/mod.rs`](../../../lib/src/classfile/mod.rs), [`lib/src/classfile/bytecode.rs`](../../../lib/src/classfile/bytecode.rs), [`lib/src/classfile/writer.rs`](../../../lib/src/classfile/writer.rs), or [`lib/src/equivalence.rs`](../../../lib/src/equivalence.rs).
2. Any change to the Java source or compiled `.class` bytes of a validated helper or its reachable static callees, or to the caller-requested `fieldOrder`.
3. Any JDK (`javac` / `java`) or Rust (`rustc`) upgrade that alters emitted bytecode shapes or widens `footprint.rs` eligibility beyond the fragment checked here (e.g., floating-point arithmetic, switches, multi-dimensional or reference arrays, or object-taking helpers).
