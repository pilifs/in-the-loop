# 20 · Strict native PR coverage and observer startup

**Seven of eight registered PR pairs qualified under strict native checking.** Brief 18 initially qualified Codec #434 and Jackson #1772. Both passed again. The six kickoff replays credited Collections #731 to later work already in the starting revision. This run added Codec #455 and all three JSON gates. Across the eight final gate measurements, 21 assertions were verified and all 21 violations reproduced on the selected JVM. Jackson #1698 accounted for the six unresolved checks.

[Commission](20-strict-native-pr-verifier-expansion.md) · [Architecture](../../ARCHITECTURE.md) · [Checker](../../lib/README.md) · [Findings](../../verification/findings.md) · [Gate deployments](../../verification/experiments/jvmcontract-18/deployments.json) · [Observer build](../../lib/models/README.md)

## Revisions and verification

On 14 December 2026 the worker started at `1c01a7caa6e279c059ae9a288f8b36b80b2d042e`. The local `develop@origin` bookmark named `0ed8a0aeba4444900d70541ce259fcab01a78c0c`. Both had `lib/src` tree `645eb3e4c96e9e7751cc19529e96ed60a29c6b16`. Only the cost inventory differed under `lib/`. Before changing the checker, the baseline manifests pinned the original worker parent explicitly, with library tree `c73d9354a3deb5c8482df5874dbc4847d96830cd`.

| Prepared revision | Content | Evidence |
|---|---|---|
| `a5b538366680fbffb804c43414780b572c4d9454` | Six original gates and three cold/warm pairs | The two batches validated. Job definitions selected no executable tests. |
| `53ee8d1201a7b1f91fec631df6d5345fc004a6b1` | Concrete initializer budget, charset identity, checked integer diagnostics and Example 109 | 997 checks, 67 targets, 19 skips. Run `a0b8198cafac44708ef617b78db6942d`. |
| `b186233da8e50b9db52572af36e7ada35142f5f8` | JDK 8 text and view dispatch, differential tests and the scoped CLI check | 1,061 checks, 74 targets, 19 skips. Run `fbaf7a9db7774fc7a5c0588f021d82e5`. |
| `8ae43b0946b3e4b50a2e9111b48f515d487883e8` | Isolate the test operator in a temporary review queue | All 18 review tests passed, including the mid-run default change. Production permissions stayed in force. |
| `a691953ad80f5a3b74d83be03c08ae2f92680066` | Execute the bounded atomic reference array operations exposed by Jackson | Native and JVM controls on Temurin 21.0.13, with the differential fixture run separately on all four JDKs. |
| `6fdbea681b628ab1b97f0d09a37aced6ac06637e` | Ship the observer, validate assembly reuse, guard the archive probe, and collect fresh induction results | Run `0d9039fe9c06422b86086ebb4b8d6f32` covered the review fixture and both latest implementation changes with 3,435 checks on 197 targets and 19 skips. |
| `91fae9a8187aa3801e6a04ab6251814c714bb940` | Check for a reaped subprocess in one read in the cleanup test | All 62 tests passed with retries disabled in `86226934db854ada98584e34ab17ff46`. The specific cleanup case passed 25 consecutive repetitions. |

An initial follow-up run exposed stale script inventory rows and the review fixture inheriting the real loop's role. It also spanned an edit and was discarded. Regenerating the inventory and explicitly modeling the operator only inside the temporary test queue resolved both failures. Run `6a695892d9fa44bc8316bfac0105a9e1` covered the complete implementation range and passed after one retry of a child cleanup test. The child had exited between two reads of its process status. The last change removes that race in the test. The final run from the starting revision with retries disabled passed 3,452 checks across 199 targets with 19 skips. Its ID is `32826d45a15642abaab6dad138ec35a9`.

The affected suites overlap. The final run exercised 65 Rust binaries and 134 Python test files. Each implementation slice ran Cargo tests, cost lint, the retirement check and the changed-test selector. The register and this report distinguish a successfully completed measurement job from a qualified property. The collector holds the job outputs. Product review, admission and landing are the watcher's next steps. A landed SHA is unavailable in this worker.

## Original callers

Each cell gives **parent / fix**. Within a side the three verdicts cover the full claim, a positive assertion matching an original JVM observation, then a deliberately false assertion. **V** means complete, non-vacuous verification, **X** means a JVM-reproduced violation and **U** means unresolved. The last column gives the integer inputs for the parent claim, parent false assertion and fix false assertion. The [adapter](../../verification/experiments/jvmcontract-18/pr_gates.py) reopens the registered JARs and caller class hashes, checks all original readbacks and replays each exact witness. Counts refer to checks. A repeated positive point can share an identical invocation.

| Gate | [Brief 18, cf401ff329cd](../../verification/experiments/jvmcontract-18/gates/) | [Kickoff](../../verification/experiments/jvmcontract-20/baseline/) | Brief 20 | JVM witness inputs |
|---|---|---|---|---|
| [codec-434](../../verification/experiments/jvmcontract-20/dispatch/codec-434.json) | X V X / V V X | Prior pass¹ | X V X / V V X | 0 / 1 / 1 |
| [codec-455](../../verification/experiments/jvmcontract-20/tables/codec-455.json) | U V U / U V U | U V U / U V U | X V X / V V X | 0 / 0 / 0 |
| [jackson-1698](../../verification/experiments/jvmcontract-20/tables/jackson-1698.json) | U U U / U U U | U U U / U U U | U U U / U U U | Both stop at BufferRecycler line 130 |
| [jackson-1772](../../verification/experiments/jvmcontract-20/dispatch/jackson-1772.json) | X V X / V V X | Prior pass¹ | X V X / V V X | 0 / 0 / 0 |
| [json-1078](../../verification/experiments/jvmcontract-20/dispatch/json-1078.json) | U U U / U U U | U U U / U U U | X V X / V V X | 0 / 0 / 0 |
| [json-1083](../../verification/experiments/jvmcontract-20/dispatch/json-1083.json) | U U U / U U U | U U U / U U U | X V X / V V X | 0 / 0 / 0 |
| [json-1083-fragment](../../verification/experiments/jvmcontract-20/dispatch/json-1083-fragment.json) | U U U / U U U | U U U / U U U | X V X / V V X | 0 / 0 / 0 |
| [collections-731](../../verification/experiments/jvmcontract-20/dispatch/collections-731.json) | X V X / U U U | X V X / V V X | X V X / V V X | 2 / 0 / 0 |
| [Example 109](../../verification/experiments/jvmcontract-20/hex/receipt.json) | Outside the eight gates | Prior sweep U | Native V, auto V, mutation X | char 48, index 0 |
| [Commons CLI #443](../../verification/experiments/jvmcontract-20/commons-cli.json) | Outside the eight gates | Earlier strict U / U | Scoped U U U / U U U | All 6 paddings on each JVM |

¹ The kickoff batch measured the six open gates. The other two retained their earlier results until the final regression batch. The last two rows are separate experiments. Example 109 compares two revisions in one claim and CLI uses an explicit process premise.

### What changed at each stop

- **Collections #731** already ran the entire M05 caller after Brief 18's later changes. The fix passed the live key view, singleton and equality checks. The parent failed at mode 2. Modes 0 through 3 read back `false true false true` on the parent and four true values on the fix. No broader map constructor or opaque receiver permission was needed.
- **Codec #455** exhausted the 65-iteration table at `QuotedPrintableCodec.<clinit>` line 96 pc 38 at kickoff. It now constructs the actual table and checks indices 0–65,792. The parent fails at the empty input. The fix verifies at the original unwind 32.
- **Jackson #1698** reached both original `CharTypes.<clinit>` stops at kickoff, line 50 pc 128 and line 82 pc 213. Both loops completed at unwind 32 on the new checker. The next stop on both sides and both controls was `AtomicReferenceArray(int)` in `BufferRecycler.<init>` line 130. The three registered JVM samples were all false on the parent and all true on the fix. The later [reference-array change](../../lib/src/bmc/reference_handles.rs) binds the exact Temurin 21.0.13 implementation, fresh bounded storage and the single-threaded get, set and exchange paths. The [focused control](../../lib/tests/fixtures/legacy-text/TextProbe.java) exercises a symbolic index, aliases, nulls, failed bounds, a negative length, a refused constructor and a false assertion. This gives a reason for a later run on the same locked classpaths. The original PR proof was left at its first post-initializer stop.
- **JSON #1078** got past `AbstractCollection.addAll` at kickoff and stopped in `JSONPointer.unescape` line 186 on literal replacement. **Both #1083 gates** got past iteration and the synthetic accessor. The parent stopped on `URLEncoder.encode` at line 279 and the fix on `String.replace` at line 266. On the checked Temurin 8u512 classes, [literal text](../../lib/src/legacy_text.rs) preserves unchanged references and exactly handles ASCII replacement and UTF-8 form escaping. The JVM controls cover plus, space, a slash, tilde, non-overlapping matches, identity, malformed escapes and collection exceptions. All three original predicates changed from false to true at input 0.
- **VF-015 closed.** The [registered ASCII check](../../verification/experiments/proof-backlog-sweep/hex/registration.json) covers every ASCII character and every signed int index, comparing the result or exception type. The checked-exception harness, relocated old Hex and both 135-class inventories matched the prior digests. Strict [native](../../verification/experiments/jvmcontract-20/hex/native.json) and [auto](../../verification/experiments/jvmcontract-20/hex/auto.json) used native execution without fallback at unwind 16 and array bound 8. [Changing decimal zero to one](../../verification/experiments/jvmcontract-20/hex/mutation.json) yielded the same exact witness used in three independent JVMs. Parent and fix returned 0. The mutant returned 1. The new diagnostic rule checks a direct superclass constructor and valid integer conversions. Claims reading the locale-dependent text are refused.
- **VF-092 stays open.** At the original `340b50c30ef3` and `b263d66d990f` deployments, padding 3–8 returned `F F T F F F` and `T T T F F F` respectively. The scoped run kept unwind 32 and array bound 96. Its result explicitly excludes a whole-method proof. An independent JVM printed `7`. Strict mode refused that control's stream read without the premise. The scoped plain write verified and the observable `PrintStream.checkError()` still stopped. The six formatter checks advanced to `Appendable.append(CharSequence)` in `HelpFormatter.appendWrappedText` at parent line 515 and fix line 517. Retry only with the actual target dispatch and writer effects qualified. The fix still refutes the registered column formula at 6, 7 and 8.

### Bounds and platform checks

The [loop implementation](../../lib/src/bmc/loops.rs) permits up to 1,024 concrete back edges per loop entry during actual class initialization and calls beneath it. A symbolic operand or guard also disqualifies enclosing loops in callers. A first symbolic step beyond the caller's ordinary budget stops before that step. The [regressions](../../lib/tests/loops.rs) retain ordinary loop exhaustion, trip counts and invariant coverage and test a late symbolic branch, a cap overrun with a 1,025-edge covering bound and the transition from `ExceptionInInitializerError` to `NoClassDefFoundError`.

The JDK 8 charset factory uses `Charset.forName` and a static alias array. Its provider classes are bound by digest. The modular providers directly load the canonical name. [Charset name checks](../../lib/src/classpath.rs) resolved `UTF-16` on Temurin 8u512, 17.0.21, 21.0.13 and 25.0.5. The UTF-16 encoder and decoder both retain explicit refusals. The [differential test](../../lib/tests/legacy_text.rs) checked the slice at offset 1 for all 2,048 three-byte UTF-8 surrogate encodings on each JVM, plus the corresponding symbolic interval. Every one produced a single U+FFFD. The decoder required no release-specific change. The JVM comparison for the atomic-array exception type is specific to 21.0.13. JDK 8 throws the broader IndexOutOfBoundsException from its older offset check.

To run the four independent tool-tier comparisons with the same locally installed JDKs, use the repository root.

```sh
for version in 8.0.512.0+9-tem 17.0.21.0+9-tem 21.0.13.0+9-tem 25.0.5.0+8-tem
do
  home="$HOME/.sdkman/candidates/java/$version"
  JAVA_HOME="$home" PATH="$home/bin:$PATH" cargo test --manifest-path lib/Cargo.toml --test legacy_text
done
```

## Observer startup

The three values in each cell give [pre-Brief-18](../../verification/experiments/jvmcontract-18/before/), [Brief 20 kickoff](../../verification/experiments/jvmcontract-20/before/) and [Brief 20 after](../../verification/experiments/jvmcontract-20/after/). The ratio compares the two Brief 20 elapsed times. Time is in seconds. Peak RSS is the maximum single-process measurement in MiB, including waited-for children. The driver counts initializer launches under other time. The first call used an empty cache. The second kept only the helper cache and inputs across private work directories. Fixture preparation and queue delay are outside these clocks.

| Case | Wall | CPU | Other | Symbolic | Peak RSS | Kickoff / after |
|---|---:|---:|---:|---:|---:|---:|
| [Guava](../../verification/experiments/jvmcontract-20/after/guava.json) cold | 2.644 / 2.475 / 0.291 | 5.110 / 4.875 / 0.303 | 2.627 / 2.455 / 0.262 | 0.006 / 0.005 / 0.013 | 220.8 / 233.2 / 56.3 | 8.51× |
| [Guava](../../verification/experiments/jvmcontract-20/after/guava.json) warm | 2.478 / 0.165 / 0.245 | 4.892 / 0.236 / 0.301 | 2.462 / 0.149 / 0.214 | 0.005 / 0.004 / 0.016 | 220.2 / 56.9 / 56.3 | 0.67× |
| [Avro 355](../../verification/experiments/jvmcontract-20/after/355.json) cold | 2.455 / 1.770 / 0.628 | 4.072 / 3.014 / 0.807 | 2.315 / 1.674 / 0.539 | 0.059 / 0.045 / 0.038 | 209.7 / 140.8 / 133.9 | 2.82× |
| [Avro 355](../../verification/experiments/jvmcontract-20/after/355.json) warm | 2.339 / 0.698 / 0.627 | 3.873 / 0.889 / 0.826 | 2.208 / 0.578 / 0.539 | 0.063 / 0.048 / 0.040 | 209.6 / 133.2 / 134.0 | 1.11× |
| [JavaParser 360](../../verification/experiments/jvmcontract-20/after/360.json) cold | 3.256 / 2.612 / 1.216 | 5.287 / 4.528 / 2.300 | 3.206 / 2.571 / 1.182 | 0.022 / 0.020 / 0.013 | 121.7 / 142.9 / 55.0 | 2.15× |
| [JavaParser 360](../../verification/experiments/jvmcontract-20/after/360.json) warm | 3.168 / 1.448 / 1.018 | 5.327 / 2.264 / 1.954 | 3.137 / 1.416 / 0.989 | 0.018 / 0.018 / 0.013 | 132.4 / 55.5 / 55.0 | 1.42× |

All three cold runs finished faster than both baselines. The measurements use the same ordered classpath, JDK, claim and bounds at kickoff and after. The complete recorded assumptions, including observed state identities, matched on both calls for every workload. The cold call populates the empty cache. It took 1.3–1.9 ms to prepare them.

Warm Avro fell by 71 ms and JavaParser by 430 ms. Guava rose by 80 ms. Its cache hit took 1.1 ms, and the observation including the JVM took 198 ms. Avro's single ordered launch took 473 ms warm. JavaParser still required one root and 14 independent comparisons, taking 979 ms warm. The remaining time is predominantly JVM execution. Against the pre-Brief-18 baseline, the warm driver’s `other` time improved 11.50× for Guava, 4.10× for Avro and 3.17× for JavaParser. Only Guava reached 5×. These are single matched pairs. Repeat on an otherwise quiet runner before assigning a cause to the Guava warm difference.

The original [Brief 18 measurements](18-jvmcontract-enhancements-results.md#before-and-after) showed longer cold launches than before that brief. Repeating the unchanged driver here also showed run-to-run variation. The matched cold-minus-warm interval includes the extra compiler process and cache publication as well as machine noise. The measurements do not isolate compiler time.

The [helper](../../lib/src/observed/helper.rs) ships the 13 recorder and tracer classes at class-file version 61. Rebuilding the bundle twice produced SHA-256 `30600f465fec591468c0e09aba3782123a399c7b6a4a98556bdfcb5cb25650d9`. The recorded compiler reproduced every class byte. Tests with javac 17 and 21 also checked the source hashes, nested class set and nonsynthetic declarations because those compilers lower the same source differently. A changed source still has a private compiler path with all five inherited compiler inputs removed. Cache recovery moves a stale directory aside and verifies restored class bytes against the embedded inventory.

The [observer](../../lib/src/observed.rs) already selected `-XX:TieredStopAtLevel=1`. A separate fixture with a nested initializer and non-ASCII state gave identical decoded observations under default and level-1 compilation with both recorder versions on 17, 21 and 25. JDK 8 lacks the modular observer APIs. Its ordinary JVM controls agreed in both modes. The observer now uses direct hexadecimal formatting and can overlap two independent comparisons on a multi-processor default launch. Each retains its own JVM, and validation follows the original order. Avro's registered joint startup keeps its explicit ordering.

The [benchmark](../../verification/experiments/jvmcontract-20/observer_bench.py) first uses the original driver environment, which filters inherited launcher options. The two additional runs pass `JAVA_TOOL_OPTIONS=-XX:ActiveProcessorCount=2` to the checker explicitly. Every workload followed the same sequence of embedded bytecode, cache hit, recovery from deliberately damaged bytecode, then a second hit. All 12 checks remained verified, complete and non-vacuous. The [cache regression](../../lib/tests/observed_countermodels.rs) also changed a system property across four launches, so stale application state would fail its assertions.

## Solver answers and archive inspection

The [array adapter](../../examples/tools/targets/array_induction_native.py) compared full retained records, including bit widths, class identities, exact SMT bytes and ordered answers. The five jobs obtained 57 fresh answers from Z3 5.3.3 and matched the saved results, including the extra-write control. Its caller-read obligation was satisfiable where a proof would require unsatisfiability. A rerun would need a different caller or a proved frame covering that extra write. The current negative control should keep this result.

| Contract | Obligations | Result | Unmet obligation |
|---|---:|---|---|
| [336-first-any-length](../../verification/experiments/jvmcontract-20/z3/336-first-any-length.json) | 10 | established | None |
| [337-caller-any-length](../../verification/experiments/jvmcontract-20/z3/337-caller-any-length.json) | 12 | established | None |
| [337-caller-extra-any-length](../../verification/experiments/jvmcontract-20/z3/337-caller-extra-any-length.json) | 14 | unresolved | caller read follows from the proved frame |
| [337-fill-any-length](../../verification/experiments/jvmcontract-20/z3/337-fill-any-length.json) | 10 | established | None |
| [346-first-any-length](../../verification/experiments/jvmcontract-20/z3/346-first-any-length.json) | 11 | established | None |

The standalone test ran with `PYTHONPATH` unset. [Archive identity](../../jobs/archives.py) checks the executable's compiled schema marker before launch and validates the actual response. The [regression](../../jobs/test_archives.py) covers a launcher that must never be called, a replacement at the same path returning the wrong schema, and an empty file.

## Offline replay

Use a disposable job checkout at each listed source. The job supplies `JVMCONTRACT`, `JVMCONTRACT_LIB_TREE`, `VERIFY_SOURCE_COMMIT`, `VERIFY_JOB_ID` and the registered offline input view. The original gate adapter writes into its checkout. Run these commands through the queue in that environment. The manifests copy each new measurement to its distinct Brief 20 output. Choose the exact case argument below. The command covers both deployments, the full claim, positive and false controls and JVM reproduction. Keep the original [baseline](../../verification/experiments/jvmcontract-20/baseline.manifest.json), [table](../../verification/experiments/jvmcontract-20/tables.manifest.json) and [dispatch](../../verification/experiments/jvmcontract-20/dispatch.manifest.json) settings.

```sh
python3 verification/experiments/jvmcontract-18/pr_gates.py codec-434
python3 verification/experiments/jvmcontract-18/pr_gates.py codec-455
python3 verification/experiments/jvmcontract-18/pr_gates.py jackson-1698
python3 verification/experiments/jvmcontract-18/pr_gates.py jackson-1772
python3 verification/experiments/jvmcontract-18/pr_gates.py collections-731
python3 verification/experiments/jvmcontract-18/pr_gates.py json-1078
python3 verification/experiments/jvmcontract-18/pr_gates.py json-1083
python3 verification/experiments/jvmcontract-18/pr_gates.py json-1083-fragment
python3 verification/experiments/jvmcontract-20/hex.py
python3 verification/experiments/jvmcontract-20/cli.py
```

The [before](../../verification/experiments/jvmcontract-20/before.manifest.json), [after](../../verification/experiments/jvmcontract-20/after.manifest.json) and [solver](../../verification/experiments/jvmcontract-20/z3.manifest.json) manifests include exact paths, bounds and required outputs. Run a single row using its recorded view.

```sh
python3 verification/experiments/jvmcontract-20/observer_bench.py guava
python3 verification/experiments/jvmcontract-20/observer_bench.py 355
python3 verification/experiments/jvmcontract-20/observer_bench.py 360
python3 verification/experiments/jvmcontract-18/controls.py 336-first-any-length
python3 verification/experiments/jvmcontract-18/controls.py 337-fill-any-length
python3 verification/experiments/jvmcontract-18/controls.py 337-caller-any-length
python3 verification/experiments/jvmcontract-18/controls.py 337-caller-extra-any-length
python3 verification/experiments/jvmcontract-18/controls.py 346-first-any-length
env -u PYTHONPATH python3 -m unittest examples/tools/targets/test_array_induction_native.py
```

## Job receipts

The collector reported 27 passes through `192ca6068c`. The output digests in every receipt matched the corresponding result files. All PR rows used the same deployment manifest, SHA-256 `67816ce5152ffe18963031a2ec9c6f2f7dfad80db5707dbe282f03c9974fb0dc`. The observer and solver jobs used library tree `fabcd699474a1ab4a4f102eaf2c9b278a37ded0c`. Job status denotes completion of the registered experiment. The verdict tables above determine which claims qualify.

| Group | Collected result | Source |
|---|---|---|
| baseline | [`20261214-060325-jvmcontract-20-basel-codec-455-7c9ff3a6`](../../verification/results/2026/12/14/20261214-060325-jvmcontract-20-basel-codec-455-7c9ff3a6/result.json) | `1c01a7caa6e2` |
| baseline | [`20261214-060325-jvmcontract-20-basel-collections-731-ad05478a`](../../verification/results/2026/12/14/20261214-060325-jvmcontract-20-basel-collections-731-ad05478a/result.json) | `1c01a7caa6e2` |
| baseline | [`20261214-060325-jvmcontract-20-basel-jackson-1698-62c97ec7`](../../verification/results/2026/12/14/20261214-060325-jvmcontract-20-basel-jackson-1698-62c97ec7/result.json) | `1c01a7caa6e2` |
| baseline | [`20261214-060325-jvmcontract-20-basel-json-1078-638771e1`](../../verification/results/2026/12/14/20261214-060325-jvmcontract-20-basel-json-1078-638771e1/result.json) | `1c01a7caa6e2` |
| baseline | [`20261214-060325-jvmcontract-20-basel-json-1083-a0b4c005`](../../verification/results/2026/12/14/20261214-060325-jvmcontract-20-basel-json-1083-a0b4c005/result.json) | `1c01a7caa6e2` |
| baseline | [`20261214-060325-jvmcontract-20-basel-json-1083-fragment-0bfaf33b`](../../verification/results/2026/12/14/20261214-060325-jvmcontract-20-basel-json-1083-fragment-0bfaf33b/result.json) | `1c01a7caa6e2` |
| before | [`20261214-060405-jvmcontract-20-befor-355-3f69b2d3`](../../verification/results/2026/12/14/20261214-060405-jvmcontract-20-befor-355-3f69b2d3/result.json) | `1c01a7caa6e2` |
| before | [`20261214-060405-jvmcontract-20-befor-360-4a85e41d`](../../verification/results/2026/12/14/20261214-060405-jvmcontract-20-befor-360-4a85e41d/result.json) | `1c01a7caa6e2` |
| before | [`20261214-060405-jvmcontract-20-befor-guava-c6e47851`](../../verification/results/2026/12/14/20261214-060405-jvmcontract-20-befor-guava-c6e47851/result.json) | `1c01a7caa6e2` |
| tables | [`20261214-061624-jvmcontract-20-table-codec-455-6b4f8630`](../../verification/results/2026/12/14/20261214-061624-jvmcontract-20-table-codec-455-6b4f8630/result.json) | `53ee8d1201a7` |
| tables | [`20261214-061624-jvmcontract-20-table-jackson-1698-241f73e2`](../../verification/results/2026/12/14/20261214-061624-jvmcontract-20-table-jackson-1698-241f73e2/result.json) | `53ee8d1201a7` |
| Example 109 | [`20261214-061626-brief-20-example-109-strict-ascii-equiva-e89a6998405c`](../../verification/results/2026/12/14/20261214-061626-brief-20-example-109-strict-ascii-equiva-e89a6998405c/result.json) | `53ee8d1201a7` |
| CLI 443 | [`20261214-062027-brief-20-cli-443-on-original-jars-and-ob-8b2772f8bc20`](../../verification/results/2026/12/14/20261214-062027-brief-20-cli-443-on-original-jars-and-ob-8b2772f8bc20/result.json) | `b186233da8e5` |
| dispatch | [`20261214-062409-jvmcontract-20-dispa-codec-434-704c1687`](../../verification/results/2026/12/14/20261214-062409-jvmcontract-20-dispa-codec-434-704c1687/result.json) | `b186233da8e5` |
| dispatch | [`20261214-062409-jvmcontract-20-dispa-collections-731-f935676e`](../../verification/results/2026/12/14/20261214-062409-jvmcontract-20-dispa-collections-731-f935676e/result.json) | `b186233da8e5` |
| dispatch | [`20261214-062409-jvmcontract-20-dispa-jackson-1772-7dfd89f2`](../../verification/results/2026/12/14/20261214-062409-jvmcontract-20-dispa-jackson-1772-7dfd89f2/result.json) | `b186233da8e5` |
| dispatch | [`20261214-062409-jvmcontract-20-dispa-json-1078-c7241678`](../../verification/results/2026/12/14/20261214-062409-jvmcontract-20-dispa-json-1078-c7241678/result.json) | `b186233da8e5` |
| dispatch | [`20261214-062409-jvmcontract-20-dispa-json-1083-31ba0de0`](../../verification/results/2026/12/14/20261214-062409-jvmcontract-20-dispa-json-1083-31ba0de0/result.json) | `b186233da8e5` |
| dispatch | [`20261214-062409-jvmcontract-20-dispa-json-1083-fragment-15bb66ad`](../../verification/results/2026/12/14/20261214-062409-jvmcontract-20-dispa-json-1083-fragment-15bb66ad/result.json) | `b186233da8e5` |
| after | [`20261214-064107-jvmcontract-20-after-355-0a0d9acf`](../../verification/results/2026/12/14/20261214-064107-jvmcontract-20-after-355-0a0d9acf/result.json) | `6fdbea681b62` |
| after | [`20261214-064107-jvmcontract-20-after-360-c67b003d`](../../verification/results/2026/12/14/20261214-064107-jvmcontract-20-after-360-c67b003d/result.json) | `6fdbea681b62` |
| after | [`20261214-064107-jvmcontract-20-after-guava-b207813d`](../../verification/results/2026/12/14/20261214-064107-jvmcontract-20-after-guava-b207813d/result.json) | `6fdbea681b62` |
| z3 | [`20261214-064107-jvmcontract-20-z3-336-first-any-length-fd5de532`](../../verification/results/2026/12/14/20261214-064107-jvmcontract-20-z3-336-first-any-length-fd5de532/result.json) | `6fdbea681b62` |
| z3 | [`20261214-064107-jvmcontract-20-z3-337-caller-any-lengt-bba713df`](../../verification/results/2026/12/14/20261214-064107-jvmcontract-20-z3-337-caller-any-lengt-bba713df/result.json) | `6fdbea681b62` |
| z3 | [`20261214-064107-jvmcontract-20-z3-337-caller-extra-any-1e057cb1`](../../verification/results/2026/12/14/20261214-064107-jvmcontract-20-z3-337-caller-extra-any-1e057cb1/result.json) | `6fdbea681b62` |
| z3 | [`20261214-064107-jvmcontract-20-z3-337-fill-any-length-9a2d356a`](../../verification/results/2026/12/14/20261214-064107-jvmcontract-20-z3-337-fill-any-length-9a2d356a/result.json) | `6fdbea681b62` |
| z3 | [`20261214-064107-jvmcontract-20-z3-346-first-any-length-fe8cb798`](../../verification/results/2026/12/14/20261214-064107-jvmcontract-20-z3-346-first-any-length-fe8cb798/result.json) | `6fdbea681b62` |

## Stopping point

The worker reached the stopping point with all three slices prepared, affected tests and lint passing, measurements collected and the two remaining caller boundaries recorded. The Jackson and CLI caller proofs remain open for the reasons above. The observer clears the cold target on all three workloads. The warm driver target remains open on Avro and JavaParser.

No general regex, unbounded control flow, concurrent memory-model rule or UTF-16 codec was added. The worker made no admission, checkpoint, push or promotion. The watcher owns review and landing.
