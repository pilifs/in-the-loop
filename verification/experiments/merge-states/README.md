# Joint Reachability and Tuple Value Diagnostic at Native Path Merges

Repeatable diagnostic and zero-subprocess offline verifier for native path merges in `Engine::merge` and `Engine::absorb` ([`lib/src/bmc/mod.rs`](../../../lib/src/bmc/mod.rs), [`lib/src/bmc/bits.rs`](../../../lib/src/bmc/bits.rs), [`lib/src/bmc/bits/choices.rs`](../../../lib/src/bmc/bits/choices.rs)), extending the independent Boolean gate-DAG reconstruction from [`verification/experiments/deferred-queries/verify_deferred.py`](../deferred-queries/verify_deferred.py) to program-state joins decided before SAT solving.

## Scope and Non-Claims

This diagnostic proves a **scoped program-state relation** for **same-shape, disjoint predecessor paths** sharing an injective symbolic input map in **ordinary Boolean mode**:

- `transcript == None` and `takes_terms == false`,
- zero cycle positions (`Blaster::has_positions() == false`, `Engine::cycles` empty, `0` cycle range facts added),
- identical frame and heap object shapes (`same_shape(into, other) == true`, with live Rust hook confirmation `sameShapeAbsorbSelectedCount == engineMergesTotal` and `differentObjectShapesAlignedCount == 0`),
- all observed heap and array objects rooted in live frame slots and surviving [`collect`](../../../lib/src/bmc/mod.rs),
- valid predecessor `Model` snapshots satisfying each predecessor's condition at merge entry,
- zero loops and zero unknown arrays.

Excluded and explicitly refused by [`verify_merge.py`](verify_merge.py): multi-shape heap alignment (`align`), loop back-edges or cycle-position word choices, unknown arrays, SMT transcript / term mode, and overlapping predecessor guards with incompatible payloads. No claim is made for arbitrary joins outside this scope.

## Relation Checked and Why Per-Slot Checks Are Insufficient

For two disjoint, satisfiable predecessors $P_A$ and $P_B$ over a shared symbolic input vector $x \in \mathcal{D}$:

1. **Non-Trusting `decided` Fact Verification**: `Engine::absorb` omits literals marked in `Path::decided` when building `rest(path)`. Rather than trusting `Path::decided`, [`verify_merge.py`](verify_merge.py) reconstructs each predecessor's true guard $G_P(x) = \bigwedge_{\ell \in P.\text{cond}} \ell(x)$ from **all** literals in `cond` and proves universal logical implication $\big(\bigwedge_{\ell \in P.\text{cond} \setminus P.\text{decided}} \ell(x)\big) \implies d(x)$ across every $x \in \mathcal{D}$ for every marked/omitted literal $d$.
2. **Exact Guard Union**: $G_{\text{joined}}(x) \iff (G_A(x) \lor G_B(x))$ for every $x \in \mathcal{D}$, with $G_A(x) \land G_B(x) \equiv \text{false}$ and non-empty $G_A$, $G_B$, and $\neg(G_A \lor G_B)$ partitions.
3. **Simultaneous Joint Tuple Equality**: For every $x \in \mathcal{D}$,
   $$G_A(x) \implies T_{\text{joined}}(x) = T_A(x) \qquad \text{and} \qquad G_B(x) \implies T_{\text{joined}}(x) = T_B(x)$$
   across the **entire observed state tuple simultaneously** (signed 32-bit `Val::I`, signed 64-bit `Val::J`, live reference roots, known primitive `int[]` length and cells, same-shape heap object fields, and symbolic reference `Val::C(Choice)` targets and dereferenced field values), evaluated via **both** a Reduced OBDD engine and complete $2^N$ bitset enumeration (`8,192` valuations on 13-bit specs; `65,536` valuations on the 16-bit `(byte a, byte b)` compiled branch fixture).

**Failure explained (`fault-flip-one-payload-selector`)**: On guards $A = h \land g \land u$ and $B = h \land \neg g \land v$ with 32-bit payloads $A = (-17, 91)$ and $B = (43, -101)$, flipping the `ite` selector of only `arr[0]` while keeping the local slot selector intact produces `(43, 91)` at valuation `(h, g, u, v) = (1, 0, 1, 1)` (where only $B$ is reachable). Checking each slot marginally against predecessor value sets passes (`43 in {-17, 43}` and `91 in {91, -101}`), missing a state assembled from incompatible branches; the joint tuple check rejects it with `mixedIncompatibleTuple: true`.

## Distinct Evidence Modes and Artifacts

Direct constructed merges, separately evidenced same-shape heap merges, and compiled bytecode runs with merging enabled vs disabled are kept strictly distinct:

| Case | Spec | Saved Capture | Domain | What It Exercises |
| --- | --- | --- | --- | --- |
| Direct two-stage + 3 harmless variants | [`specs/direct-two-stage.json`](specs/direct-two-stage.json) | [`captures/direct-two-stage.capture.json`](captures/direct-two-stage.capture.json) | `8,192` (`h, g, u, v, w, x:i8`) | Two successive `Engine::merge` joins over signed 32-bit locals, signed 64-bit `long`, rooted known `int[2]`, omitted implied `decided` fact `h ∨ v`, reviewer `lc-r-4`'s `(1, 0, 1, 1)` payloads `(-17, 91)` / `(43, -101)`, plus 3 real-Rust harmless controls (`[B, A]` reordering, `[u, h, g]` vs `[¬g, v, h]`, redundant `h ∨ u`). |
| Same-shape heap + `Choice` ref | [`specs/heap-same-shape.json`](specs/heap-same-shape.json) | [`captures/heap-same-shape.capture.json`](captures/heap-same-shape.capture.json) | `8,192` (`h, g, u, v, w, x:i8`) | Two successive `Engine::merge` joins over 3 live-rooted `Box` heap objects (`made = 10, 11, 12`), merging both a shared `Box.value` field and distinct references `Some(1)` vs `Some(2)` into `Val::C(Choice)` dereferenced to `91` vs `-101`. |
| Compiled bytecode branch fixture (`mergedRun` vs `unmergedRun`) | [`specs/compiled-branch-fixture.json`](specs/compiled-branch-fixture.json) | [`captures/compiled-branch-fixture.capture.json`](captures/compiled-branch-fixture.capture.json) | `65,536` (`byte a, byte b`) | Real `MergeFixture.class` (`check(BB)V` and `violationCheck(BB)V`) run through `bmc::check` with `merge_after = 0` (`6` total same-shape absorbs: `2` primary payload joins at `pc = 109, 146` + `4` auxiliary post-join harness / early-return joins at `pc = 233, 255, 271, 271`) and `merge_after = u64::MAX` (`merges = 0`), verifying `Engine.params` input-bit construction, compressing `2` and `3` unmerged arrivals at `pc = 109` and `pc = 146` into `1` merged path, and cross-checking every slot and guard across all `65,536` `(a, b)` pairs against uninstrumented baseline outcomes (`lib/tests/heap.rs` reference: [`lib/tests/heap.rs`](../../../lib/tests/heap.rs)). |

## Repeatable Commands

Run the **zero-subprocess offline verification and 25-fault control suite** (Python 3 standard library only):

```sh
python3 -B verification/experiments/merge-states/check_merge.py --check
```

 Verify a single spec and capture directly:

```sh
python3 -B verification/experiments/merge-states/verify_merge.py \
  --spec verification/experiments/merge-states/specs/direct-two-stage.json \
  --capture verification/experiments/merge-states/captures/direct-two-stage.capture.json
```

Regenerate all captures from disposable Rust builds staged outside the checkout under `~/.cache/in-the-loop/lc-4-q203/` (within the 5-minute, 4 GB inline probe bound) and rewrite [`results/merge-summary.json`](results/merge-summary.json):

```sh
systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 \
  python3 -B verification/experiments/merge-states/check_merge.py --generate
```

## Inputs That Reopen This Evidence

[`verify_merge.py`](verify_merge.py) binds each capture to the 11 core `bmc` / `classfile` / Cargo files, the full 230-file Rust crate and embedded `.class` model manifest, `Cargo.lock` (`cadical 0.1.16`), `Cargo.toml` (`profile.test-fast`), deterministic disposable patch digests, and [`verification/experiments/deferred-queries/verify_deferred.py`](../deferred-queries/verify_deferred.py) (see [`capture_deferred.py`](../deferred-queries/capture_deferred.py) for the disposable staging precedent). Any edit to `lib/src/bmc/mod.rs`, `lib/src/bmc/bits.rs`, `lib/src/bmc/bits/choices.rs`, `lib/src/classfile/writer.rs`, or any linked crate module / embedded model class causes `verify_merge.py` (without `--skip-workspace-pins`) to refuse the stale capture with `reopened-by-dependency-change` until regenerated with `--generate`.
