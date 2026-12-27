# Q206 · Independent Offline Obligation Consumer for First-Index Array Induction

Standalone offline validator (`verification/experiments/array-obligations/`, zero SMT solver calls,
zero imports from `lib/` or [`lib/python/jvm_array_induction.py`](../../../lib/python/jvm_array_induction.py))
checking that the native `jvmcontract induce --emit-only` array-induction generator
([`lib/src/induction.rs`](../../../lib/src/induction.rs)) asked **all necessary induction, bounds,
termination, postcondition, frame-preservation, and domain sanity questions** — with exact bit
widths, bytecode paths, quantification conventions, and polarities — for first-index array searches.

Matching two emitters (`lib/src/induction.rs` vs. `lib/python/jvm_array_induction.py` in
[`lib/tests/induction.rs`](../../../lib/tests/induction.rs)) catches regressions between them, but
leaves open whether both omitted a question or asked a vacuous frame condition (cf.
[VF-057](../../../llm-dlc/loops/trusted-kernel-and-receiver-recovery-results.md#vf-057) and
[`lib/benchmark/trusted-kernel/protocol.md`](../../../lib/benchmark/trusted-kernel/protocol.md)).
This consumer starts from an independently named caller request (`least-index-frame-total-v1` under
`initialized-verified-jvm-v1`) and raw `.class` bytes, decodes the JVM class file and bytecode
independently, derives the expected bytecode-keyed obligation inventory without consulting either
generator, and reuses the **exact same unmodified consumer** across 32-bit `ArrayOps#first([II)I`
(`10` VCs) and 64-bit `ArrayOps#wide([JJ)I` (`11` VCs).

> **Scope note**: A checked obligation inventory verifies that every required question was asked
> with the right meaning and polarity; it **cannot by itself prove the solver answers** without
> discharging the SMT queries. Arbitrary JVM loops and production generator changes are outside
> scope.

> **Reviewer note (unseen formula mutation)**: Copy [`packets/first.packet.json`](packets/first.packet.json) /
> [`packets/first.obligations.smt2`](packets/first.obligations.smt2) (or `wide.*`) into a disposable
> scratch folder outside the checkout, apply an unseen formula mutation (with or without
> recomputing `certificateSha256` in the JSON packet), compile [`fixtures/ArrayOps.java`](fixtures/ArrayOps.java)
> into scratch (`javac -d /path/to/scratch verification/experiments/array-obligations/fixtures/ArrayOps.java`),
> and run:
>
> ```sh
> python3 verification/experiments/array-obligations/array_obligation_consumer.py \
>   --request verification/experiments/array-obligations/fixtures/first.request.txt \
>   --class-file /path/to/scratch/ArrayOps.class \
>   --packet-json /path/to/mutated.packet.json \
>   --smt2 /path/to/mutated.obligations.smt2
> ```
>
> Even if `certificateSha256` is left unrecomputed, `array_obligation_consumer.py` still parses and
> typechecks the entire `QF_ABV` script and reports `firstUnsupportedOrMismatchedObligation` keyed
> to its exact bytecode location and VC index.

## 1. Files in This Package

- [`array_obligation_consumer.py`](array_obligation_consumer.py) — Pure-Python offline consumer:
  JVMS Ch. 4/6 class & bytecode decoder, `<clinit>` initializer qualifier, entry-wrapper and
  forwarding-helper symbolic CFG analyzer, exceptional-edge accountant, strict `QF_ABV` SMT-LIB
  parser/typechecker, polarity & witness-quantification analyzer, and bytecode-keyed semantic
  obligation matcher.
- [`check_array_obligations.py`](check_array_obligations.py) — Repeatable maintainer verification
  suite (source & 275-file `lib/` manifest pins, live `jvmcontract induce --emit-only` parity,
  verbatim `lib/tests/induction.rs` vs. isolated fixture class-identity comparison, 3-run isolated
  consumer measurements per width, 18 disposable mutation controls with recomputed metadata, and
  physical JVM runtime & heap-writing helper checks).
- [`fixtures/`](fixtures/) — Synthetic [`fixtures/ArrayOps.java`](fixtures/ArrayOps.java) and
  6-line caller-owned external requests [`fixtures/first.request.txt`](fixtures/first.request.txt)
  and [`fixtures/wide.request.txt`](fixtures/wide.request.txt).
- [`packets/`](packets/) — Saved real `induce --emit-only` outputs
  ([`packets/first.packet.json`](packets/first.packet.json),
  [`packets/first.obligations.smt2`](packets/first.obligations.smt2),
  [`packets/wide.packet.json`](packets/wide.packet.json),
  [`packets/wide.obligations.smt2`](packets/wide.obligations.smt2)) verified byte-for-byte against
  live `jvmcontract induce --emit-only`.
- [`results.json`](results.json) — Machine-readable record of verified source/tool digests,
  bytecode-keyed inventories, exceptional-edge dispositions, 18 rejected disposable controls,
  physical JVM runtime results, and construction vs. 3-process consumer costs.

## 2. Repeatable Maintainer Check, Reopening Inputs, and Explained Failure Example

```sh
# Full verification (pins, live induce --emit-only parity, 32-bit & 64-bit consumer reuse,
# 18 disposable mutation controls, and physical JVM + heap-writing helper checks; ~4.1 s warm):
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 \
  choom -n 500 -- timeout 300 \
  python3 verification/experiments/array-obligations/check_array_obligations.py --verify
```

### Inputs that reopen this check

`check_array_obligations.py --verify` fails immediately if any of the following changes:

1. [`lib/src/induction.rs`](../../../lib/src/induction.rs) (`11cf4fd6...`),
   [`lib/tests/induction.rs`](../../../lib/tests/induction.rs) (`01c37c42...`),
   [`lib/python/jvm_array_induction.py`](../../../lib/python/jvm_array_induction.py) (`c0f84f22...`),
   [`lib/Cargo.toml`](../../../lib/Cargo.toml), [`lib/Cargo.lock`](../../../lib/Cargo.lock), or any
   of the `275` tracked `lib/` files (`198deaf3...`).
2. [`fixtures/ArrayOps.java`](fixtures/ArrayOps.java) (`28633a4c...`), the external request files,
   or `javac` bytecode output (`ArrayOps.class` SHA-256 `6f1daab0...`).

### Exact class byte identity vs. instruction equivalence (`6f1daab0...` vs. `bbee98e8...`)

In [`lib/tests/induction.rs`](../../../lib/tests/induction.rs), the embedded raw string literal for
`ArrayOps.java` begins with a leading blank line and appends `class Unqualified`. Compiling that
verbatim literal on `javac 25.0.5` produces `ArrayOps.class` SHA-256
`bbee98e8594b99411d4ea4f56f54ac636cd60c56884844e1581f3d745d7d0af2` (shifting `LineNumberTable` by
`+1` line), whereas [`fixtures/ArrayOps.java`](fixtures/ArrayOps.java) compiles to
`6f1daab025b847390c34c57d0466eb62d1dde4ed9b3a3671f1cd6473341d3dc4`. Both have identical decoded
JVM instructions (`javap -p -s -c`) and emit byte-for-byte identical `obligations.smt2`
(`090a95bf...` and `a722d68c...`), **but** `check_array_obligations.py` verifies both separately and
confirms that presenting `bbee98e8...` against [`fixtures/first.request.txt`](fixtures/first.request.txt)
(`6f1daab0...`) is rejected as `request_binding_mismatch` — keeping exact `.class` byte identity
strictly distinct from instruction equivalence.

### Example of a failure it explains

Suppose an emitter edit (or tampered saved packet) replaces the hit-exit frame obligation
`(not (= heap initial))` at `ArrayOps#find([IIII)I` `pc = 19` with `(not (= initial initial))` (or
omits the `(store heap cursor #x00000000)` write effect on a heap-mutating helper) while keeping
all `10` obligation counts, `"preserve the input heap"` labels, and recomputed `certificateSha256`
intact. Count- or label-only checks pass (and an SMT solver answers `unsat` on `(not (= initial initial))`!).
`array_obligation_consumer.py` reconstructs the formula AST and rejects it at
`ArrayOps#find([IIII)I@pc=19(ireturn cursor frame)` (`vcIndex = 9`, `obligationRole = "exit:hit_frame@pc=19"`),
explaining that `(= initial initial)` fails to bind the exit `heap` state to `initial`.

## 3. Recovered Bytecode Inventory, Semantics, and Exceptional-Edge Accounting

| Role | `first([II)I` (`find([IIII)I`) | `wide([JJ)I` (`seek([JJII)I`) | Polarity (`expected`) & Quantification |
| --- | --- | --- | --- |
| `domain:nonempty` | `VC 0` · `first@entry` | `VC 0` · `wide@entry` | Positive `sat`: admitted input set `{length >=s 0}` is non-empty (**includes empty arrays `length = 0`**). |
| `domain:max_signed_length` | `VC 1` · `first@entry` | `VC 1` · `wide@entry` | Positive `sat`: `0 <=s length /\ length = 0x7fffffff` (`2^31 - 1`). |
| `domain:wide_low32_collision` | *(32-bit: absent)* | `VC 2` · `wide@entry` | Positive `sat`: `0 <s length /\ select(initial, 0) !=64 target /\ extract[31:0](select(initial, 0)) = extract[31:0](target)`. |
| `init:entry_to_head` | `VC 2` · `pc=0->pc=3` | `VC 3` · `pc=0->pc=3` | Refutation `unsat`: `0 <=s length /\ not Inv(0, initial)` (`k` Skolemized in negated conclusion). |
| `safety:array_bounds` | `VC 3` · `pc=12(iaload)` | `VC 4` · `pc=13(laload)` | Refutation `unsat`: `path /\ not (0 <=s cursor <s length)` (asks whether an out-of-bounds read is possible; no solver answer certified). |
| `exit:miss_postcondition` | `VC 4` · `pc=27(ireturn -1)` | `VC 5` · `pc=29(ireturn -1)` | Refutation `unsat`: `cursor >=s length` path requires return `-1` and universal absence on `[0, length)` via free witness `k`. |
| `exit:miss_frame` | `VC 5` · `pc=27(frame)` | `VC 6` · `pc=29(frame)` | Refutation `unsat`: `cursor >=s length` path requires `(= heap initial)`. |
| `loop:preserve_invariant` | `VC 6` · `pc=23->3(iinc@20)` | `VC 7` · `pc=25->3(iinc@22)` | Refutation `unsat`: mismatch back-edge preserves `Inv(cursor + 1, heap)` (full 64-bit `lcmp` trichotomy on `wide`). |
| `loop:variant_decrease` | `VC 7` · `pc=23->3(variant)` | `VC 8` · `pc=25->3(variant)` | Refutation `unsat`: `0 <=s length - (cursor + 1) <s length - cursor` and `0 <=s length - cursor`. |
| `exit:hit_least_match` | `VC 8` · `pc=19(ireturn cursor)` | `VC 9` · `pc=21(ireturn cursor)` | Refutation `unsat`: match path requires `0 <=s cursor <s length`, `select(initial, cursor) = target`, and strict prefix absence `[0, cursor)` (least index). |
| `exit:hit_frame` | `VC 9` · `pc=19(frame)` | `VC 10` · `pc=21(frame)` | Refutation `unsat`: match path requires `(= heap initial)`. |

- **Loop-head reachability**: `obligations.smt2` contains no separate `(check-sat)` reachability
  query at `pc = 3`; instead, `array_obligation_consumer.py` establishes loop-head reachability
  from the decoded unconditional branch-free bytecode prefix (`entry` forwards `(@array, target, 0, a.length)`
  into helper `pc = 0..3`: `iload from; istore cursor`), witnessed concretely on the JVM by every
  admissible input (such as `[]` and `[7]`).
- **Exceptional edges**: `NullPointerException` at `arraylength` (`entry@pc=4`) and `iaload`/`laload`
  (`find@pc=12`, `seek@pc=13`) is impossible under the admitted non-null `@array` premise (slot `0`
  is never overwritten); for `ArrayIndexOutOfBoundsException` at `iaload`/`laload`,
  `safety:array_bounds` asks in refutation `unsat` polarity whether an out-of-bounds read is
  possible (no solver answer is certified offline), while the independent reason the read is safe is
  `0 <=s cursor` from the loop invariant together with `cursor <s length` (`not (cursor >=s length)`)
  from the `if_icmpge` loop-continuation branch; `iinc` and `lcmp` never throw `ArithmeticException`;
  linkage and `<clinit>` failures are excluded by `initialized-verified-jvm-v1` + `<clinit>` absence
  check (`Unqualified.class` with `static int initialized = 42` is explicitly rejected).

## 4. Disposable Controls, Physical JVM Observations, and Measured Costs

- **18 rejected disposable controls** (all with recomputed `certificateSha256` except the explicit
  unrecomputed-digest pinpointing test): `drop_miss_exit_{first_32,wide_64}`,
  `replace_{hit,miss}_frame_*_same_counts_labels`, `reverse_{smt_refutation,metadata_expected,domain_sanity}_polarity_*`,
  `narrow_long_{lcmp_to_low32_extract,declarations_to_32bit}_in_wide`,
  `exchange_{class_inputs_distinct_class_bytes,first_packet_for_wide_request}`,
  `unrecognized_{global_assert_injection,unsigned_bvule_operator,forall_quantifier_binder}`,
  `unsupported_bytecode_exception_handler`, `misaligned_label_vs_formula_swap`,
  `unrecomputed_digest_still_pinpoints_formula_mismatch`, and `mismatched_results_identity_rejected`.
- **Physical JVM (`java 25.0.5`) & heap-writing helpers**:
  - Empty miss (`[]`, `7` -> `-1`), duplicate targets (`[7, 7]` -> `0`; `[9, 7, 7, 4]` -> `1`;
    `[5L, 2^32, 2^32]` -> `1`), and 64-bit collision (`[0L, 4294967296L]` searched for `4294967296L`
    -> `1` on `ArrayOps.wide` vs. wrong index `0` on narrowed `(int)` comparison) all verified with
    entry heap preserved.
  - **Changed helpers returning the right index (`0` on `[7]`, `1` on `[9, 7, 7]`, `-1` on `[]`)
    while writing `[7] -> [0]`**:
    1. `ArrayOpsWritePreLoopHit`: **refused directly by production `jvmcontract induce --emit-only`**
       (exit `2`, `jvmcontract: unexpected entry effect or path`) and refused offline by our
       consumer at `iastore` `pc = 15`.
    2. `ArrayOpsWriteLoopHit` (VF-057 loop-hit write): `induce --emit-only` generates the 11-VC
       packet (`certificateSha256 = 6cfbfef4...`, unsolved without Z3), while our offline consumer
       refuses the helper directly at `iastore` `pc = 21` (`heap_mutation_in_helper`), separate
       from detecting missing/replaced frame obligations in saved packets.
- **Measured costs ([`results.json`](results.json))**:
  - `induce --emit-only` construction: `0.029 s` (`first`, `4,094` SMT2 bytes + `3,506` JSON bytes)
    and `0.032 s` (`wide`, `4,705` SMT2 bytes + `3,706` JSON bytes), `~31.1 MiB` peak RSS.
  - Three fresh isolated consumer subprocesses: `0.086–0.095 s` (`first`) and `0.079–0.101 s`
    (`wide`), `~27–31 MiB` peak RSS.
  - Full `check_array_obligations.py --verify` suite: **`4.04–4.09 s`** warm (`2m 02s` one-time
    scratch `cargo build --profile test-fast --bin jvmcontract`).
