# Relocation Validator for Two-Version Dependency Closures (`Q204`)

Independent offline bytecode and closure validator for `jvmcontract::relocate::with_closure` ([`lib/src/relocate.rs`](../../../lib/src/relocate.rs), [`lib/src/classpath.rs`](../../../lib/src/classpath.rs), [`lib/src/equivalence.rs`](../../../lib/src/equivalence.rs)), prepared under `java/relocation-check` (Edition 1) on base revision `eb72fc253703d5b186808db1ec855a6724e834a2`.

## Why This Validator Exists

When `jvmcontract` compares two versions of a Java target that each carry their own dependency closure (`--before-classpath`), `relocate::with_closure` copies the old build and the subset of old library classes it names into a prefix namespace (such as `before/...`) so the relocated old program and the unprefixed new deployment can load side by side in one JVM or verification harness. If relocation picks the wrong old provider on a colliding class path, omits a transitive old-only dependency, forgets to isolate a class present only in the new deployment, leaves an internal descriptor or `catch` type unprefixed so it resolves against the new version's library, or corrupts a `String` literal that shared a `CONSTANT_Utf8` entry with a class reference, a two-version comparison can evaluate the wrong program.

Building on Q182's independent JVMS Ch. 4/6 class-file decoding approach ([`verification/experiments/lift-equivalence/validate_lift.py`](../lift-equivalence/validate_lift.py)) without reusing Q182's lift-specific equivalence rule or modifying any Q178–Q182 files, [`validate_relocation.py`](validate_relocation.py) independently derives the expected provider bindings, closure inventory, absent new-only set, and rewritten JVMS descriptors/operands from the caller-owned class paths and checks **100% of emitted classes, fields, methods, exception handlers, string literals, and instructions**.

## Directory Layout

| Path | Role |
| --- | --- |
| [`validate_relocation.py`](validate_relocation.py) | Standalone Python 3 stdlib validator (zero imports from `jvmcontract`, other experiment folders, or [`extract_relocations.py`](extract_relocations.py)). Supports both tracked UTF-8 hex bundles (`artifactBundle`) and raw filesystem directory trees (`oldBuildDir` / `oldLibraryDirs` / `newClasspathDirs` / `relocatedOutputDir`). |
| [`extract_relocations.py`](extract_relocations.py) | Disposable extractor and physical-JVM corroborator. Stages a 0-byte-modified copy of `lib/` in `~/.cache/in-the-loop/` scratch, invokes unmodified `jvmcontract::relocate::with_closure` across both provider search orders and a second independent input tree, binds `java -Xverify:all` outcomes and in-JVM loaded-class SHA-256 digests comparing the old deployment alone with the relocated copy beside the new deployment, and exercises harmless CP-renumbering plus negative controls. Preserves checkout evidence by default (`--no-write`). |
| [`check_relocation.py`](check_relocation.py) | Fast (`< 3 s`) offline `unittest` suite checking validator stdlib independence, both committed provider-order closures, caller-owned provider order and duplicate-key guards, harmless CP renumbering, 8 behavioral mismatches (with fresh candidate digests and live JVM checks), `invalid_classfile` vs `unsupported_scope` vs `unresolved_linkage` separation, and a second independent filesystem directory-tree replay. |
| `requests/*.json` | Caller-owned validation requests pinning `prefix`, explicit ordered provider IDs (`oldBuildProvider`, `oldLibraryOrder`, `newClasspathOrder`), `entryPoints`, and SHA-256 provenance pins. |
| `artifacts/*.artifact.json` | Reproducible UTF-8 JSON bundles holding the exact `.class` bytes and SHA-256 digests of every input provider and genuine `relocate::with_closure` output (`*.class` is ignored by root `.gitignore`). |
| [`results/relocation-summary.json`](results/relocation-summary.json) | Machine-readable verdicts, provider bindings, shared-UTF-8 verifications, in-JVM class-digest bindings, and negative-control outcomes. |

## Pinned Source and Tool Identities

All committed artifacts in [`results/relocation-summary.json`](results/relocation-summary.json) were produced on base `eb72fc253703d5b186808db1ec855a6724e834a2` with:

- **JDK compiler & runtime**: `javac 25.0.5` (`-g -proc:none -nowarn`), `OpenJDK Temurin-25.0.5+8` (`java -Xverify:all -XX:-OmitStackTraceInFastThrow`)
- **Rust toolchain**: `rustc 1.99.1 (58cf8f9c3 2026-10-13)`, `cargo 1.99.1 (5f94df478 2026-08-27)`
- **Crate manifest digest** (`libCrateManifestSha256`): `f64b53292ede40ea57e9313c514043fda957c4c02e369659a1153093984a8554`
- **Producer Rust source digests**:
  - [`lib/src/relocate.rs`](../../../lib/src/relocate.rs): `24f9d8846d6fc2a02565ef65f8e97f6398fcf9ee091f671e898db08e3fd4bcf1`
  - [`lib/src/classpath.rs`](../../../lib/src/classpath.rs): `8c9ade889b0671f82a724d90c58b82fafda0d6feec88384a6feb13a4174df898`
  - [`lib/src/class_bindings.rs`](../../../lib/src/class_bindings.rs): `c040ba0b711fd17b043ee4e097acf70ef5f45f1e39adbe92fc9fa0883869d022`
  - [`lib/src/classfile/mod.rs`](../../../lib/src/classfile/mod.rs): `80f87a91c658336470cc6826e6ef3327401f22041b3d270fd188b8e293d7c155`
  - [`lib/src/classfile/bytecode.rs`](../../../lib/src/classfile/bytecode.rs): `4adb7830256075163ba4124ad92a951ea16141c03d3d38fed6d25fa315869092`
  - [`lib/src/equivalence.rs`](../../../lib/src/equivalence.rs): `c6cb80df12267ee724d19773e46f9c879604832620ba5b100c1942d30a06d841`

## What `validate_relocation.py` Checks and What It Restricts

### Independent Closure, Provider Order, and Intentional Extra Copies

Starting strictly from caller-owned `oldBuildProvider`, ordered `oldLibraryOrder`, ordered `newClasspathOrder`, `prefix`, and `entryPoints` (never trusting `with_closure`'s returned `BTreeSet` or unordered bundle maps):

1. **Ordered provider resolution**: Across `[oldBuild, *oldLibraries]`, the first provider defining internal name $c$ is bound as `selectedProvider` (with exact `selectedOriginalSha256`), and all later providers defining $c$ are recorded in `shadowedOldProviders`. Duplicate `providerId`s or duplicate `internalName` entries inside a bundle fail immediately before dictionary conversion.
2. **Entry-reachable closure ($C_{\text{entry}}$)**: Least fixed point from `entryPoints[*].owner` over JVMS structural references (superclass, interfaces, field/method descriptors, generic `Signature` attributes, `Exceptions` attributes, `Code.exception_table` `catch_type`, `StackMapTable` `ITEM_Object` tags, `InnerClasses`/`Nest*`/`PermittedSubclasses`, and all bytecode class/field/method operands).
3. **Intentionally extra copies ($C_{\text{extra}}$)**: Accounts explicitly for (a) classes in `oldBuild` unreferenced by `entryPoints` (`extra_old_build_root`, e.g., `app/ExtraBuildHelper`, copied because `with_closure` relocates the entire old build unit) and (b) classes in `oldLibraries` pulled conservatively because a copied class's `CONSTANT_Utf8` pool mentions their internal name (`extra_utf8_mention`, e.g., `dep/MentionedOnlyByLiteral`). Every extra copy must still match its winning `oldClasspath` provider 1-to-1, while truly unreferenced old library classes (`dep/UnreferencedLib`) must remain uncopied.
4. **New-only absent isolation ($C_{\text{absent}} = \text{new} \setminus \text{old}$)**: Any reference from a copied class to a class available only in `newClasspath` (such as `newonly/FutureGate`, compiled against a compile-time stub excluded from `oldClasspath` at runtime) **must** be rewritten to `<prefix>/newonly/FutureGate` and **must remain absent** from the emitted relocated files so runtime execution throws `NoClassDefFoundError` just like the old deployment alone, rather than resolving `newonly/FutureGate` from the new deployment.
5. **Shared `CONSTANT_Utf8` verification**: Identifies input `CONSTANT_Utf8` entries genuinely shared by `CONSTANT_String` and a renamed `CONSTANT_Class` or field/method descriptor (in `app/OrderScorer`: `#10 "dep/ProviderCodec"` shared between `CONSTANT_String #9` and `CONSTANT_Class #47`, and `#12 "Ldep/Token;"` shared between `CONSTANT_String #11` and `field:lastToken`), verifying that every class/descriptor/operand rewrites under `before/` while every `Field.ConstantValue` and `ldc` `String` literal stays byte-for-byte unprefixed.

### Five-Way Verdict Taxonomy

- `accepted` (exit `0`): complete closure, provider selection, structural rewriting, literal preservation, and pins verified.
- `mismatch` (exit `1`): wrong provider selected, missing transitive class, extra unexpected or `newonly` class emitted, altered `String` literal, unrewritten cross-version reference or `catch_type`, wrong bytecode operand/branch target, or pin/provider-order mismatch.
- `invalid_classfile` (exit `2`): malformed `.class` magic/version/constant pool, duplicate bundle class keys, truncated/trailing bytes, unknown opcodes, or mid-instruction branch/exception targets.
- `unsupported_scope` (exit `3`): valid `.class` file outside supported static relocation scope:
  - **Packages & Metadata**: unnamed-package classes (whose unqualified names can collide with member or attribute `CONSTANT_Utf8` entries) and runtime/invisible `*Annotations` / `AnnotationDefault` / `Module*` attributes (which index `CONSTANT_Utf8` directly without `CONSTANT_String` protection).
  - **Dynamic linkage**: `invokedynamic` and `CONSTANT_{InvokeDynamic,Dynamic,MethodHandle,MethodType}`.
  - **Reflection & Loaders**: calls inside relocated bytecode to `Class.forName*`, `Class.getName*`/`getSimpleName`/`getCanonicalName`/`getResource*`, `ClassLoader.*`, `MethodHandles*`, or `ServiceLoader`, and classes shadowing reserved JDK packages (`java/`, `javax/`, `jdk/`, `sun/`, `com/sun/`). (On a raw JVM without `jvmcontract`'s `Previous::binary_name` / `named_class_for_loader` model, reflective queries observe `before.` names or the combined loader.)
  - **Initialization**: assumes the fixed ordered built-in classpath loader and `<clinit>` static initializers that do not mutate shared non-relocated JDK global state.
- `unresolved_linkage` (exit `4`): missing `entryPoints` class/method on `oldClasspath`, or a non-JDK class reference absent from **both** `oldClasspath` and `newClasspath`.

### Separation of Structural Claim, JVM Verification, and Provenance Metadata

- [`validate_relocation.py`](validate_relocation.py) establishes **JVMS Ch. 4/6 decoding, closure completeness, ordered provider selection, and 1-to-1 structural constant-pool/descriptor/operand/catch-type/literal rewriting** (including `StackMapTable` `ITEM_Object` class names when present). Full JVMS `4.10` frame type-inference verification and runtime linkage are checked separately by `java -Xverify:all` during physical-JVM corroboration.
- `artifacts.classBytePinsVerified` confirms cryptographic SHA-256 verification of all supplied provider and relocated `.class` bytes; `artifacts.provenanceMetadataRecorded` confirms non-empty recorded tool and producer Rust digests without inferring from or hashing a nearby checkout.

## Summary of Established Results

### 1. Genuine Producer Runs, Harmless Renumbering, and Second Input Tree (`accepted`, exit `0`)

| Case ID | Ordered Old Libraries | Selected `dep/ProviderCodec` Provider | Classes / Methods / Insns | `score(5)` (Old Alone vs Relocated+New) | `score(-3)` (`PolicyAbort` Catch) | `probeNewOnly(5)` (Old Alone vs Relocated+New; New Alone) | In-JVM Loaded Class SHA-256 Match |
| --- | --- | --- | :---: | :---: | :---: | :---: | :---: |
| [`order-alpha-first`](requests/order-alpha-first.json) | `old_lib_core`, `old_lib_alpha`, `old_lib_beta` | `old_lib_alpha` (shadows `old_lib_beta`) | `8 / 22 / 117` | `1239 == 1239` | `-703 == -703` | `NoClassDefFoundError == NoClassDefFoundError` (New: `5560`) | `6 / 6` exact |
| [`order-beta-first`](requests/order-beta-first.json) | `old_lib_core`, `old_lib_beta`, `old_lib_alpha` | `old_lib_beta` (shadows `old_lib_alpha`) | `8 / 22 / 117` | `2350 == 2350` | `-703 == -703` | `NoClassDefFoundError == NoClassDefFoundError` (New: `5560`) | `6 / 6` exact |
| `H1-harmless-cp-renumber-and-debug-strip` | `old_lib_core`, `old_lib_alpha`, `old_lib_beta` | `old_lib_alpha` (`+5`/`+7` CP shift, debug attrs stripped) | `8 / 22 / 117` (`24` harmless diffs) | `1239 == 1239` | `-703 == -703` | `NoClassDefFoundError` | Verified (`-Xverify:all`) |
| `second-tree-billing-ledger` | `s2_old_lib` (`prefix="prev"`) | `billing/InvoiceCalc -> tax/RateLookup -> tax/LegacySchedule` | `3 / 6 / 31` (`1` shared UTF-8) | Replay accepted | — | — | Directory & bundle modes |

### 2. Behavioral Mismatch Controls (`mismatch`, exit `1`, Fresh Candidate Digests + Physical JVM Divergence)

Before inspecting the worker's output, reviewer `lc-r-5` independently selected a transitive edge perturbation in `/home/filip/.cache/in-the-loop/lc-r-5-204.DSbiYDeS/choice.txt` (`SHA-256: 63e5516bbf52b9e3b791f33cf9a08dae7854780ca150b990f44e126072fe216b`, evidence `/home/filip/.cache/in-the-loop/lc-r-5-204.DSbiYDeS/independent.log` `SHA-256: 74d2535f4caa6edbbb3f1a6197363fe5899d10c10612f5042bcad699745227bf`): redirecting only the intermediate class's `invokestatic` method name to a sibling same-descriptor static method on the transitive old-only leaf class. This is corroborated in `M7` below:

| Control ID | Perturbation (with Fresh `relocatedClassSha256` Pins) | Validator Category & Offending Site | Old Alone JVM | Mutated Relocated Beside New JVM |
| --- | --- | --- | --- | --- |
| `M1-wrong-provider-beta-for-alpha` | Substitute `old_lib_beta`'s relocated `ProviderCodec` into `order-alpha-first` | `operation_mismatch` at `dep/ProviderCodec.directTag()I` step `0` (`22 != 11`) | `RET:1239` | `RET:2350` |
| `M2-missing-transitive-old-only-class` | Omit transitive level-2 `before/dep/OldOnlyLeaf` | `missing_relocated_class` (`before/dep/OldOnlyLeaf`) | `RET:1239` | `EXC:java.lang.NoClassDefFoundError` |
| `M3-altered-shared-string-literal` | Point `CONSTANT_String` in `before/app/OrderScorer` to renamed `before/dep/ProviderCodec` UTF-8 | `altered_string_literal` on `OrderScorer.CODEC_INTERNAL_NAME` | `RET:1239` | `RET:-999999` (corrupted literal) |
| `M4-cross-version-redirection-to-new-codec` | Leave `dep/ProviderCodec` unprefixed in `before/dep/Hop1` so it resolves `new_lib`'s `ProviderCodec` (`+9900`) | `wrong_rewritten_reference` at `dep/Hop1.compute(I)I` step `12` (`pc 22`) | `RET:1239` | `RET:10039` (**cross-version leak**) |
| `M5-cross-version-newonly-leak` | Leave `newonly/FutureGate` unprefixed in `before/app/OrderScorer` (omitting `absent`) | `wrong_rewritten_reference` at `app/OrderScorer.probeNewOnly(I)I` step `1` | `EXC:java.lang.NoClassDefFoundError` | `RET:5560` (**new-only class leak**) |
| `M6-unrewritten-catch-type` | Leave `PolicyAbort` unprefixed (`dep/PolicyAbort`) in `before/app/OrderScorer.score` `exception_table` | `wrong_catch_type` on `app/OrderScorer.score(I)I` | `RET:-703` | `EXC:before.dep.PolicyAbort` (uncaught) |
| `M7-transitive-method-edge-redirect-reviewer-selection` | Redirect `before/dep/Hop1` call on `before/dep/OldOnlyLeaf` from `adjust(I)I` to sibling `bonus_(I)I` (`lc-r-5` selection) | `wrong_rewritten_reference` at `dep/Hop1.compute(I)I` (`bonus_ != adjust`) | `RET:1239` | `RET:1253` |

### 3. Non-Behavioral Verdicts Separated (`exit 2`, `exit 3`, `exit 4`)

- `invalid_classfile` (`exit 2`): `I1-bad-magic` (`0xCAFEBABF`), `I2-truncated-relocated-class`, and duplicate bundle class keys.
- `unsupported_scope` (`exit 3`): `U1-unnamed-package-class` (`PlainRoot`), `U2-runtime-annotation-metadata` (`@Deprecated` `RuntimeVisibleAnnotations`), and `U3-reflective-class-forname` (`Class.forName` / `Class.getName`).
- `unresolved_linkage` (`exit 4`): `L1-reference-absent-from-both-old-and-new` (`newonly/FutureGate` when `newClasspath` is empty) and missing entry-point method.

## Reproduction and Second-Tree Replay

1. **Fast offline replay of saved requests + fresh `java -Xverify:all` unit suite (`< 7 s`, zero Cargo)**:
   - `--verify-saved` runs [`validate_relocation.py`](validate_relocation.py) offline and cross-checks saved `jvmOldAlone` and `jvmRelocatedBesideNew` outcomes and class-resource SHA-256 digests (old, relocated, and new deployment classes including `app.OrderScorer`) against the pinned `.class` digests; [`check_relocation.py`](check_relocation.py) executes fresh `java -Xverify:all` runs in `~/.cache/in-the-loop/` scratch to re-observe live class loading directly:
   ```sh
   python3 -B verification/experiments/relocation-check/extract_relocations.py --verify-saved
   python3 -B verification/experiments/relocation-check/check_relocation.py -v
   ```

2. **Replay [`validate_relocation.py`](validate_relocation.py) on any caller-owned bundle or filesystem directory tree (`< 0.1 s`, zero Cargo)**:
   - Bundle mode:
     ```sh
     python3 -B verification/experiments/relocation-check/validate_relocation.py \
       --request verification/experiments/relocation-check/requests/order-alpha-first.json --json
     ```
   - Second directory-tree mode (supplying `oldBuildDir`, `oldLibraryDirs`, `newClasspathDirs`, and `relocatedOutputDir` relative to the request JSON, as exercised end-to-end in `RelocationValidatorTests.test_second_input_tree_filesystem_directory_mode_replay`):
     ```sh
     python3 -B verification/experiments/relocation-check/validate_relocation.py \
       --request /path/to/second-tree-request.json --json
     ```

3. **Full scratch regeneration from unmodified `jvmcontract::relocate::with_closure` under the required 5-minute / 4 GiB cgroup cap (~90 s)**:
   - Run without modifying committed checkout evidence (`--no-write`), or write copies to a scratch directory (`--output-dir` under `~/.cache/in-the-loop/`):
     ```sh
     systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
       choom -n 500 -- timeout 300 \
       python3 -B verification/experiments/relocation-check/extract_relocations.py --no-write
     ```
     ```sh
     systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
       choom -n 500 -- timeout 300 \
       python3 -B verification/experiments/relocation-check/extract_relocations.py \
       --output-dir ~/.cache/in-the-loop/relocation-check-regen
     ```
   - Passing `--write-checkout` overwrites `artifacts/`, `requests/`, and `results/relocation-summary.json`; omit `--write-checkout` whenever preserving the initial committed evidence. In sessions without a user D-Bus bus for `systemd-run --user`, leave live Cargo regeneration to a host user-`systemd` session and run the offline replay commands above.

## What Reopens This Evidence

The reviewed repository revision is the exact provenance pin for both [`validate_relocation.py`](validate_relocation.py) (whose digest is also recorded as `validatorScriptSha256` in [`results/relocation-summary.json`](results/relocation-summary.json)) and [`extract_relocations.py`](extract_relocations.py). Re-run [`extract_relocations.py`](extract_relocations.py) (under the 4 GiB `systemd-run --user` scope) and [`check_relocation.py`](check_relocation.py) if any byte changes in [`validate_relocation.py`](validate_relocation.py), [`extract_relocations.py`](extract_relocations.py), [`lib/src/relocate.rs`](../../../lib/src/relocate.rs), [`lib/src/classpath.rs`](../../../lib/src/classpath.rs), [`lib/src/class_bindings.rs`](../../../lib/src/class_bindings.rs), [`lib/src/classfile/mod.rs`](../../../lib/src/classfile/mod.rs), [`lib/src/classfile/bytecode.rs`](../../../lib/src/classfile/bytecode.rs), or [`lib/src/equivalence.rs`](../../../lib/src/equivalence.rs), if the ordered classpath providers, prefix, or entry points change, or if a JDK / Rust toolchain upgrade alters constant-pool sharing, `StackMapTable` emission, or class-loader resolution.
