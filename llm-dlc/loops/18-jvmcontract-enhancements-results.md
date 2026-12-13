# Brief 18 · Native checker and JVM tooling

## Starting point

On 13 December 2026 the clean workspace parent and `develop@origin` both resolved to `4e333a9f69f6b33429c35b7e7f4a3ef8ac96d838` (library tree `cd805408db234130961a2767dd555a3c7a784371`). Both copies of the [brief](18-jvmcontract-enhancements.md) had SHA-256 `4b6594b2691042b1b81002b634c998d24069697505c4848a9ac4671a52a458d4`.

The starting tree already recognizes legacy bootstrap archives for selected constructors. Its general JDK predicate checks only a modular image. Some bounds, character and fill overloads have bytecode routes. Summarized array copies still stop. Both proof drivers eagerly stage JBMC support. The SAT wrapper counts learned clauses, an input to probe and path budgets. Simply discarding that counter would change those limits. The brief's batch and migration commands are absent. The earlier ArrayList, Duration, reference-array VarHandle, canonical-name, bootstrap miss and loop diagnostic changes are in the base.

Before editing the checker, five separate invocations of the existing test-fast binary (`358390ce220be0bf41e5f4a63e64c20019788ee0a9d58d655935f9cbd3387df9`) each asked class-bindings for eight empty application paths with the same ArrayList.add lookup. Median elapsed time was 226.24 ms on Temurin 8u512 and 11.48 ms on Temurin 21.0.13. These are driver timings for eight refused application lookups. They carry no proof credit.

## Jobs

- `20261213-075226-jvmcontract-18-three-pin-d2d271f8` checks the two Example 310 commits missing from the shallow mirror and pins the compiler. [Request](../../verification/setups/jvmcontract-18-threeten/request.json)

[Baseline manifest](../../verification/experiments/jvmcontract-18/before.manifest.json) · [Measured command](../../verification/experiments/jvmcontract-18/measure.py)

- 345 `20261213-075628-jvmcontract-18-basel-345-e024480e`
- 337 `20261213-075628-jvmcontract-18-basel-337-bd359591`
- 346 `20261213-075628-jvmcontract-18-basel-346-05228c21`
- 354 `20261213-075628-jvmcontract-18-basel-354-f559e333`
- 359 `20261213-075628-jvmcontract-18-basel-359-cd999807`
- 355 `20261213-075628-jvmcontract-18-basel-355-80383730`
- 360 `20261213-075628-jvmcontract-18-basel-360-cc48a310`
- guava `20261213-075628-jvmcontract-18-basel-guava-b4f4a3e2`
- 341 `20261213-075628-jvmcontract-18-basel-341-12f8288a`

- Readiness `20261213-080548-resolve-c70c6da8c239-read-the-original-c` supplied the pinned benchmark inputs offline.
- `20261213-075226-jvmcontract-18-three-threeten-310-source-566878ef` checks the source tree. The [input lock](../../verification/setups/jvmcontract-18-threeten/input-lock.json) records both pins and the compiler.
- `20261213-080924-jvmcontract-18-basel-310-b6e73d70` measures ThreeTen on that tree and the common benchmark inputs.

- `20261213-081615-resolve-2bf8e5b101a7-threeten-310-source` completed with a readable source. [Setup record](../../verification/setups/jvmcontract-18-threeten/setup-record.md)

## Timing observations

The baseline used the unchanged library tree in `1586421e619b35b5a4885b386c1d210340e05029` and `7d83acaacfd2b832453856d61273cc73055f0f69`. The runner collected the receipts in the integration workspace. For observed initialization the second invocation shares a helper cache directory with the first. Each has a private checker work directory. Case 341 restricts the original stream claim to the first eight selectors. Case 345 includes the JVM controls and all four fix-fix tasks, with 312 admitted rows including reuse.

Example 346 stopped at the original 120-second checker deadline. This run preserves that outcome and leaves the unmodified checker there. A different circuit implementation on identical inputs justifies a separate after measurement.

ThreeTen reached the 600-second native deadline with CaDiCaL. Its historical command used Bitwuzla finite. The new baseline standardizes on CaDiCaL and retains its first timeout. Only a changed implementation on the same pinned domain can support a matched follow-up.

## First implementation

`3c57169e2e10d8a86745d7360e172e81fb1abcac` covers native setup, caching and the first JDK and array changes. [Ownership](../../lib/README.md#who-owns-which-decision) · [Architecture](../../ARCHITECTURE.md#3-run-the-controls-and-the-checker). The affected run `3c733ffb83b042a6ac3ca80197c8a4e8` passed 2,506 checks across 132 targets, with 21 skips. The revised missing-catch test separates an independently reproduced signed overflow from the missing exception handler. Both behaviors require JVM replay.

## Original caller jobs

[Deployment digests](../../verification/experiments/jvmcontract-18/deployments.json) · [Offline commands](../../verification/experiments/jvmcontract-18/gates.manifest.json) · [Checker and JVM adapter](../../verification/experiments/jvmcontract-18/pr_gates.py). JSON-java archives whose containers differ have all entries checked against the original execution's recorded entry digest. A single case runs the original claim on each side with a registered JVM readback, a matching positive assertion on a sampled input and a deliberately false assertion. Identical positive invocations use the same observed execution.

- codec-434 `20261213-082849-jvmcontract-18-pr-ga-codec-434-b7cbc43f`
- codec-455 `20261213-082849-jvmcontract-18-pr-ga-codec-455-99bb428b`
- jackson-1698 `20261213-082849-jvmcontract-18-pr-ga-jackson-1698-ca2fe738`
- jackson-1772 `20261213-082849-jvmcontract-18-pr-ga-jackson-1772-c4153586`
- json-1078 `20261213-082849-jvmcontract-18-pr-ga-json-1078-1cae8732`
- json-1083 `20261213-082849-jvmcontract-18-pr-ga-json-1083-1945d325`
- json-1083-fragment `20261213-082849-jvmcontract-18-pr-ga-json-1083-fragment-8c2f1746`
- collections-731 `20261213-082849-jvmcontract-18-pr-ga-collections-731-f6567e24`

The PR inputs use readiness job `20261213-084347-resolve-947b8166d208-verify-the-original`.

## Matched jobs

The [comparison manifest](../../verification/experiments/jvmcontract-18/after.manifest.json) preserves the original bounds. The 341 slice uses four workers and 345 uses ten. Their elapsed ratios include parallel execution. Other workloads use their original single-process checker. The 345 baseline required 670.58 seconds.

- 345 `20261213-084607-jvmcontract-18-after-345-64e71343`
- 337 `20261213-084607-jvmcontract-18-after-337-d7e3c730`
- 346 `20261213-084607-jvmcontract-18-after-346-e6b09243`
- 354 `20261213-084607-jvmcontract-18-after-354-0a534dd7`
- 359 `20261213-084607-jvmcontract-18-after-359-68394f38`
- 355 `20261213-084607-jvmcontract-18-after-355-cea6da1b`
- 360 `20261213-084607-jvmcontract-18-after-360-10e040a9`
- guava `20261213-084607-jvmcontract-18-after-guava-c283adb3`
- 341 `20261213-084607-jvmcontract-18-after-341-18c8fd0a`
- 310 `20261213-084607-jvmcontract-18-after-310-d41f15b2`

## Strict native PR results

The [job manifest](../../verification/experiments/jvmcontract-18/gates.manifest.json) in `ae44545994aa8eb8ea1040ac2c4834e616a8cab2` binds library tree `cf401ff329cd0857a9ef639f997fc0b03e5bdee5`. All eight original JVM readback sets matched on both sides. The checker certified two pairs and one additional parent. Every reported violation, including each false assertion, reproduced independently in the original caller on its pinned JVM. The rows below distinguish the full claim, the sampled positive control and the false control in that order. V means verified, X means a violation reproduced on the JVM and U means unverifiable. A verified positive alone earns no credit. Each row key links to its collected measurement under the integration checkout.

| PR and exact job argument | Parent | Fix | First remaining stop and evidence needed for a later attempt |
|---|---|---|---|
| Codec [codec-434](../../verification/experiments/jvmcontract-18/gates/codec-434.json) | X V X | V V X | Qualified at unwind 32. The previous fill divergence is gone. |
| Jackson [jackson-1772](../../verification/experiments/jvmcontract-18/gates/jackson-1772.json) | X V X | V V X | Qualified through the bounds check. |
| Collections [collections-731](../../verification/experiments/jvmcontract-18/gates/collections-731.json) | X V X | U U U | Fix stops at Map.keySet in AbstractMultiValuedMap line 747. Establish the actual map constructor, initialized field layout and live-view dispatch. |
| Codec [codec-455](../../verification/experiments/jvmcontract-18/gates/codec-455.json) | U V U | U V U | QuotedPrintableCodec initializer line 96 pc 38 takes 65 iterations. A justified bound of at least 65 or a bound initializer snapshot would permit a later check. |
| Jackson [jackson-1698](../../verification/experiments/jvmcontract-18/gates/jackson-1698.json) | U U U | U U U | CharTypes initializer at pc 128 needs 128 iterations. The loop at pc 213 has no inferred bound. Qualify both tables or bind the original startup state before trying again. |
| JSON-java [json-1078](../../verification/experiments/jvmcontract-18/gates/json-1078.json) | U U U | U U U | Temurin 8u512 now reaches Collection.iterator in AbstractCollection.addAll line 343. Qualify iterator dispatch on the copy constructor's actual receiver. |
| JSON-java [json-1083](../../verification/experiments/jvmcontract-18/gates/json-1083.json) | U U U | U U U | Same JDK 8 iterator dependency on both versions. |
| JSON-java [json-1083-fragment](../../verification/experiments/jvmcontract-18/gates/json-1083-fragment.json) | U U U | U U U | ArrayList$Itr.hasNext line 856 calls the JDK 8 synthetic access$000. Validate that accessor against the initialized list on this exact release. |

The exact offline commands in the job environments use the manifest's pinned checker and inputs. Each command runs both sides, the JVM controls, the strict claim, a point assertion matching its JVM readback and a deliberately false assertion. The [adapter](../../verification/experiments/jvmcontract-18/pr_gates.py) substitutes the generated class directory and the ordered paths from [deployments.json](../../verification/experiments/jvmcontract-18/deployments.json) into the checker command. The commands below identify the original attempts. Leave the unqualified cases for a later assessment.

```sh
python3 verification/experiments/jvmcontract-18/pr_gates.py codec-434
python3 verification/experiments/jvmcontract-18/pr_gates.py codec-455
python3 verification/experiments/jvmcontract-18/pr_gates.py jackson-1698
python3 verification/experiments/jvmcontract-18/pr_gates.py jackson-1772
python3 verification/experiments/jvmcontract-18/pr_gates.py collections-731
python3 verification/experiments/jvmcontract-18/pr_gates.py json-1078
python3 verification/experiments/jvmcontract-18/pr_gates.py json-1083
python3 verification/experiments/jvmcontract-18/pr_gates.py json-1083-fragment
```

## Circuit and batch implementation

`2f0257db8e6b92c15d81fa07447ccb311db2bf47` introduced the [batch interface](../../lib/README.md#independent-native-batches) and changed the encoding. Affected run `10d0dfccf25b43399d3b68bf2832bf5d` passed 166 groups with 3,703 clean checks and 24 skips. The 62 process-management checks in test_fork_record passed on the test runner's verified retry after a client cleanup error. The separate Python validator confirmed 96 generated calls and 24 admissions in a small guard fixture.

## Scoped proving and archive verification

`944d0774854de42fcc2258b34a6b2ac5d295736b` introduced [scoped properties](../../lib/README.md#scoped-native-properties), same-package histories and access checks. Test run `5cc4aee36c954f7c9bfc591c61ca8950` passed 1,314 checks across 77 targets, with 19 skips. The CLI test uses a protected method, cuts, a precondition excluding the call, an abstract return, a PrintWriter and a deliberately false assertion witnessed on the JVM.

Archive job `20261213-090847-jvmcontract-18-archi-xtable-ec54ce82` compares both orders of native and Python processing against the original [XTable fix bundle](../../verification/experiments/jvmcontract-18/xtable.json). [Measurement protocol](../../verification/experiments/jvmcontract-18/archive_bench.py)

Archive implementation `802a9e555557fca614b4aa41f8f3292de850c9fb` passed the 65,536-entry ZIP64 test, corrupt and duplicate member refusals, canonical Unicode parity, ordered manifest and service lookup, JAR relocation and overloaded gap roots. Run `a24822ebb2124253bc2f1987d51c5b7d` passed 3,351 checks across 189 targets, with 19 skips.

[Deployment measurements](../../verification/experiments/jvmcontract-18/deploy.manifest.json) use the same readiness receipt as the PR gates. They compare bytecode inventories only and run no claims.

- Jackson 1698 `20261213-091829-jvmcontract-18-deplo-jackson-1698-cb5ea778`
- Jackson 1772 `20261213-091829-jvmcontract-18-deplo-jackson-1772-ed1cb125`

## Inspection and proof-method jobs

[Structured inspection](../../lib/README.md#structured-bytecode-inspection) and deployment comparison shipped in `908c3c3e8b073ff0c019dfff794014287d3001d1`. The first affected run exposed a compatibility problem with launcher-only stand-ins. The corrected adapter checks for the compiled schema before invoking an optional reader and still checks every answer. All 77 runtime tests passed unchanged. Run `4a4f724061ff44aca0eb05b87aa21668` passed 3,779 checks across 227 targets with 24 skips.

Readiness job `20261213-092121-resolve-9060dc703afa-read-the-original-x` supplied the [XTable archive](../../verification/experiments/jvmcontract-18/archive.json) offline. All four processes agreed on 1,097,358,426 bytes, 582,962 members and both recorded SHA-256 digests. The Python runs took 23.87 and 27.05 seconds. Eight-worker Rust took 6.16 and 6.09 seconds, a 4.16× speedup comparing the two means. Peak process RSS increased from 647 to 1,391 MiB. The compressed archive and index stay in memory while inflated members stream through the hashes.

The [control jobs](../../verification/experiments/jvmcontract-18/controls.manifest.json) bind the two preserved binaries for the fixed-release timing, the original five array contracts, independent LRAT readers and a three-state TLC model. The [selector phase measurements](../../verification/experiments/jvmcontract-18/phases.manifest.json) supply missing phase clocks for 288 distinct invocations. The original jobs alone supply the elapsed comparisons, the 24 reused outcomes and the JVM controls.

- controls before `20261213-093840-jvmcontract-18-contr-before-a188ae49`
- controls after `20261213-093840-jvmcontract-18-contr-after-d777ed1a`
- controls certificate `20261213-093840-jvmcontract-18-contr-certificate-242c5ae2`
- controls 336-first-any-length `20261213-093840-jvmcontract-18-contr-336-first-any-length-a02e8b5a`
- controls 346-first-any-length `20261213-093840-jvmcontract-18-contr-346-first-any-length-48fb9c30`
- controls 337-fill-any-length `20261213-093840-jvmcontract-18-contr-337-fill-any-length-f7e506a3`
- controls 337-caller-any-length `20261213-093840-jvmcontract-18-contr-337-caller-any-lengt-0cb7e794`
- controls 337-caller-extra-any-length `20261213-093840-jvmcontract-18-contr-337-caller-extra-any-fb1318f0`
- phases after `20261213-094030-jvmcontract-18-phase-after-dae41a82`
- phases before `20261213-094030-jvmcontract-18-phase-before-8950ba4c`


## Fourth implementation and follow-up checks

`f0a459968e5046e4cfe18b90c8a7e435fb85aac2` introduced native [array induction](../../lib/README.md#array-induction), [solver evidence](../../lib/README.md#native-sat-evidence), and [TLC state dumps](../../lib/README.md#tlc-state-dumps). Run `e8e915c55f524034be923edf3326f814` passed 3,813 checks in 231 targets with 24 skips. Synthetic int search, long search and range fill produced the same formula bytes as the retained Python method. Cross-reader SAT evidence passed in both directions and the tests refused a changed log or extra bundle member.

The original [1698](../../verification/experiments/jvmcontract-18/diff/jackson-1698.json) and [1772](../../verification/experiments/jvmcontract-18/diff/jackson-1772.json) deployment jobs agreed across all 15,243 selected method records. Full output includes preservation sites and type-reference indexes. It took longer than Python's method inventory. The [follow-up](../../verification/experiments/jvmcontract-18/calls.manifest.json) measures the smaller response used for caller discovery and still checks the same methods, fingerprints, direct calls and counts.

- Jackson 1698 `20261213-095108-jvmcontract-18-calls-jackson-1698-fc4d0d33`
- Jackson 1772 `20261213-095108-jvmcontract-18-calls-jackson-1772-31ce22e8`

In a later library test an isolated gate sample counted 25.04 ms of encoding in a 3.94 ms run. The follow-up keeps each actual sample and limits only the time extrapolated to unmeasured gates. It keeps the original phase tolerance. Published timing measurements below retain the original clocks and binaries. The post-change class-binding diagnostic, with the same five-process procedure as at kickoff, took 225.98 ms on JDK 8 and 10.42 ms on JDK 21 after other tests completed. Medians during the affected run were 340.80 ms and 23.85 ms. These eight lookup refusals are sensitive to machine load and include boot identity work.

Readiness job `20261213-095349-resolve-f3e9ee5f8e7f-check-the-fixed-rel` checked the control inputs and preserved checker binaries in one offline pass. A direct comparison of the four original 345 task receipts matched all 312 tuples of selector, target, status and exit code, including the 24 rows reused from the preceding checks.

Two cache tests rejected an early digest index that appeared as an extra file alongside the proof records. The revised index uses one optional extended attribute on the existing proof-cache directory on Linux. It keeps the same local trust boundary. The claim still uses the full executable SHA-256. A missing or ineligible directory falls back to reading the executable. The regression fixture checks identical timestamp and size after a file replacement, a corrupted index and zero new files.

## Ownership and compatibility

[Library ownership table](../../lib/README.md#who-owns-which-decision) · [Architecture](../../ARCHITECTURE.md) · [Live inspection adapter](../../examples/tools/targets/jvm_inspect.py)

| Command and wire | Live use and scope | Parity and retained readers |
|---|---|---|
| `prove --batch-json`, `--selectors-range`, `--split-range` · `jvmcontract-batch/v1` and `jvmcontract-batch-result/v1` | [batch.rs](../../lib/src/batch.rs) validates the ordered cover and emits constant invocations. Workers share startup data and archive indexes. [native_selectors.py](../../examples/tools/targets/native_selectors.py) and [interval_cover.py](../../examples/tools/targets/interval_cover.py) check each result. | All 312 outcomes and all eight interval claims matched. Admission and call-site readers still check historical receipts. The specialization accepts public static int-to-int calls, a finite int guard and `result == 1`. General per-item claims use the claims format. |
| `prove --stop-at`, `--require-unreached`, `--abstract-call`, `--assume-system-out-sink` · `jvmcontract-scoped-proof/v1` | The [boundary implementation](../../lib/src/bmc/boundary.rs) cuts before the declared invocation or replaces a normal effect-free primitive return under a named premise. A cut alone limits the postcondition to paths that return without that cut. Call exclusion requires the extra flag. | The [CLI test](../../lib/tests/scoped.rs) checks the statement, scope, exclusion, sink and a JVM-refuted false assertion. Whole-method readers and caches cannot promote a scoped proof. Symbolic visits are diagnostic. |
| `inspect --batch --json` · `jvmcontract-class-inspect/v1` and `gaps --all-methods` | Rust reads class bytes, member references, debug tables, descriptors, initializer presence, release-specific selections and syntactic purity profiles. Live callers include [impact_check.py](../../examples/tools/impact_check.py), [accept.py](../../examples/tools/accept.py), [initializer_shapes.py](../../examples/tools/initializer_shapes.py), [bytecode_evidence.py](../../examples/tools/targets/bytecode_evidence.py) and the target runtime. | [Differential fixture](../../lib/tests/inspect_diff.rs) compares the class pool, declarations, references, class hashes, member-at-PC, debug information and method fingerprints. The historical [runtime_jar.py](../../examples/tools/targets/runtime_jar.py) remains at its [pinned digest](../../verification/blind-caller/producer-policy.json), with older readers available during bootstrap. |
| `class-bindings` · extended `jvmcontract-class-bindings/v1` and `archive-id` · `jvmcontract-archive-id/v1` | Ordered resources, unfolded manifest sections, physical member comparison, direct JAR relocation, and streaming member SHA-256 with ZIP64. [archives.py](../../jobs/archives.py) and [project_worker.py](../tools/project_worker.py) share one identity adapter. | [Archive controls](../../lib/tests/archive_tools.rs) and the XTable measurement above. The standard-library fallback covers bootstrap, older binaries, legacy name encodings and unsupported compression. Old extraction is retained for earlier launchers and ambiguous bindings. |
| `deploy-diff --json` · `jvmcontract-deploy-diff/v1` | Effective and physical inventories, body fingerprints, reverse calls, bridge routes, constructors, factories, preservation sites, and symbolic type and boundary references. [entry_discovery.py](../../examples/tools/targets/entry_discovery.py) consumes the checked call index. [change_inventory.py](../../examples/tools/targets/change_inventory.py) and the preservation readers use the shared decoder. | The two real Jackson pairs and the compiled fixture check normalization. Call-site inventory cannot establish dynamic dispatch or absence of runtime effects. Python retains ranking, observer selection and per-class historical fallback. Pinned upgrade_claims.py, upgrade_linkage.py and experiment-specific javap consumers retain their original interpretation. |
| `induce --json` · `jvmcontract-array-induction/v1` | [induction.rs](../../lib/src/induction.rs) qualifies initializer chains, checks first-index and range-fill, and uses Z3 on QF_ABV obligations. New [build.py](../../examples/tools/build.py) requests go through [array_induction_native.py](../../examples/tools/targets/array_induction_native.py). | [SMT parity](../../lib/tests/induction.rs) checks three emitted scripts and rejects an unqualified initializer. The original array_induction.py, jvm_array_induction.py and jvm_disassembly.py are pinned by [historical evidence](../../verification/kernel-recovery/historical.json). The second-opinion path stays independent. |
| `transcript certify` and `transcript verify-lrat` · `jvmcontract-native-pass/v1`, `jvmcontract-lrat/v1` | [lrat.rs](../../lib/src/bmc/lrat.rs) reconstructs each original prefix and assumption set, checks actual SAT assignments and writes or verifies independently anchored `native-sat-evidence/v1` archives. [lrat_verdict.py](../../examples/tools/targets/lrat_verdict.py) binds the ordinary launch and JVM evidence. | [Cross-reader tests](../../lib/tests/lrat_wire.rs) include constant-false calls, Unicode identities and rejection of additional evidence or a changed log. Existing Python certification and log parsing remain available for older executions without structured pass data. |
| `tlc --dump-states` · `jvmcontract-tlc-dump/v1` | [jvm_protocol.py](../../lib/python/jvm_protocol.py) checks the registered vector, raw output and dump digest. The project reader owns state-space and successor qualification. | The old protocol_model.py and project_protocol.py are both [pinned](../../examples/650-reference-array-atomics/protocol/protocol-question.json). Their old runs keep the exact registered command. New users can request the protocol mode on a fresh directory. |

## Boundaries for the next run

- The JDK 8 identity now includes the release and rt.jar. The strict JSON-java failures moved to actual 8u512 dispatch. This is evidence of bootstrap selection, with no paired qualification for those cases. The separate startup observer still needs the modular image facilities it uses.
- Fresh observations compile the helper once per JDK, flags and source key and validate each cached class. Multiple roots may share a JVM only under the explicit joint-startup semantics. Independent processes can see different global class, property and loader state. A future optimization needs a verified reset or isolation argument before combining them.
- The observed costs do not justify changing the entire heap representation in this run. ThreeTen spent 590.53 of 609.70 seconds solving after the change. The matched 64-element runs also spent most time solving. No evidence from this run attributes that cost to cloning branch heaps or inline bit storage. Profile allocation and merge pressure on a separate branch-heavy workload before changing those representations.
- The initial proof controls and measurements name their exact binaries. Later cache indexing, generic reference copy and sampler changes have independent regression tests. They do not retroactively change those original results.
- Scope remains bounded to the stated JDK fragments and admitted rules. General regular-expression compilation, arbitrary cold class loading, reference-valued abstract calls, arbitrary stream behavior, unbounded control flow and arbitrary bytecode-to-SMT export remain outside this evidence. Schedule reduction, per-field Unsafe offsets and JDI choreography belong to the separate concurrency work. No new verdict here relies on a relaxed gap mode, a weakened assertion or an increased proof deadline.


## Final review and comparison records

`586cfb1f85b0dedab22abeb28c60c3d427b5affe` adds the direct caller index, guarded prefix writes for symbolic reference copies and the executable digest hint. The cache correction passed the 347 library tests and all 52 summary and reuse tests. Inventory lint passed. Run `f62c2258b81e45a0829a0a4d272371b0` passed all 168 affected groups with 3,746 clean checks and 24 skips. The 62 checks in test_fork_record passed on the runner’s verified retry after the same process-cleanup issue as before.

Four comparison jobs, 336 and all three 337 contracts, reached the post-solver comparator and then stopped at a missing `indexBits`. Several old v1 records predate the width fields, even on the same source key. No solver result from those four jobs survived the failed comparison. Their first blocker is preserved. A later proof attempt could use the corrected reader that admits only records with explicit cell and index widths, matching source keys, class identities and certificate bytes. The comparison for 346 completed normally.

The [formula jobs](../../verification/experiments/jvmcontract-18/formulas.manifest.json) request emission alone with Z3 disabled. They can validate the translation against the historical solver inputs but cannot recover the lost solver answers or confer a fresh verdict.

- formulas 336-first-any-length `20261213-101514-jvmcontract-18-formu-336-first-any-length-346a9d2e`
- formulas 337-fill-any-length `20261213-101514-jvmcontract-18-formu-337-fill-any-length-f59f6077`
- formulas 337-caller-any-length `20261213-101514-jvmcontract-18-formu-337-caller-any-lengt-9ef3144d`
- formulas 337-caller-extra-any-length `20261213-101514-jvmcontract-18-formu-337-caller-extra-any-b45b04df`


The first attempts to attribute 345 phase clocks used a readiness view that omitted the fixture libraries, so the deployment could not be prepared. The original successful end-to-end runs retain all verdict and wall-time credit. The [standalone timing view](../../verification/experiments/jvmcontract-18/clocks.manifest.json) adds the four pinned imports (IO API, fixed IO, fixed CSV and Codec) and writes its results separately.

- selector-clocks after `20261213-101706-jvmcontract-18-selec-after-0021e746`
- selector-clocks before `20261213-101706-jvmcontract-18-selec-before-98eea0f4`

## Stopping point

Open. Final measurements and the watcher’s landing remain outstanding.
