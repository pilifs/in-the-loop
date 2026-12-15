# Proof backlog · Stages 2 and 3

[Commission](../../briefs/accepted/proof-backlog-stages-2-3.md) · [Roster](proof-backlog-stages-2-3-roster.json) · [Setup handoff](proof-backlog-stages-2-3-setup.md) · [Campaign files](../../verification/experiments/proof-backlog-stages-2-3/)

**Stage 2 established six previously open priority claims. Stage 3 proved seven
of twelve landed primary properties, six with meaningful symbolic coverage.** The
endpoint check found a JVM-confirmed violation on the fix. G01 lost its earlier
equivalence verdict. All jobs have receipts. Eight private review stages remain pending.

[Stage 2](#stage-2-checkpoint) · [Wave A](#wave-a-checkpoint) · [Wave B](#wave-b-checkpoint) · [Final scorecard](#final-scorecard) · [Retry criteria](#reopen-and-retry-criteria) · [Sources](#evidence-reused)

## Intake

The [selection](../../verification/experiments/proof-backlog-stages-2-3/intake.py) found all 21 positions and 97 earlier questions or task bindings. A position can depend on several questions. The eight bounded tasks on 337 supply the historical bindings for the three induction contracts. R05 selects just the separate decoder's EOF task. Historical records and independent controls keep their own grades.

Stage 1 landed at `fc9826af6940186e6569e3241498938c276f5463`. The saved Stage 1 export at
`~/.cache/in-the-loop/review-tmp/proof-backlog-baseline.json` has SHA-256
`1fab262dfac540fbb52ff94e524382cc9390e82e9a7902408f440ea962872ce5`.
Its regeneration command is `python3 llm-dlc/tools/proof_backlog.py --json` at `2e151096ba73`.
The optimization at `e2939e233f5b` recorded identical output. The final hold reader at
`6421971b7258` supersedes the export for live protection. I read the saved export, rechecked
the relevant bindings and consulted that reader without repeating the census. The cited source
paths and their hashes in the roster refer to intake at `96e431841095`. No selected historical
folder changed between the export and intake. The grade remains the one earned by the original producer.

The [hold](dead-letter-holds.json) on Jackson Core #1698 belongs to its original batch assessment.
That reservation stays untouched. R01 uses the commission's separate, locked experiment on the
same caller. R02 follows `empty-builder-registered` revision 1. Its parent already has a qualified
refutation, so only JVM replay is due there. S11 follows `backlog-13-v1`.
Keep R01 q6 and q7, S07 #860.3 and S10 q5 (RC-2d1cca9756) separate from the primary claims.

The [setup](../../verification/setups/proof-backlog-stages-2-3/setup-record.md) used one pin job,
zero new preparation jobs and zero proof starts. Each project row links the actual collector
receipts and both ordered deployments. Test counts cover the pair. They cannot be split by side.
The Jackson BOM reconstructions are distinct. S04–S07 use the 15 digest-checked archives from
the earlier shell builds on Temurin 17, including both Guava deployments. They lack offline build
receipts. For S11 the later builds differ in UnsafeApi.class and only the resolution archives qualify.
The remaining seven numbered cases use their task-specific preparation and control recipes.

The first post-landing revision is `6efd28ed9cf3c2652f00f0de0dd421d4197ba21d`.
Its `lib/src` tree is `6747ff5bfd541ce1abebf9775e43b12f83cf6905` and its target reader tree is
`67e92aae9554bb659fc120be94b3274224b7e567`. Through intake only `lib/tests/costs.json` changed
under `lib`. Build job `20261215-092500-backlog-23-product-release-8d4f112d` on prepared
`f4e1a8e005ac8e49a1faf6e03b85444c31caa955` binds the runner executable before measurements.

## Reopening the campaign

Run `python3 verification/experiments/proof-backlog-stages-2-3/backlog23_reopen.py` from the repository root with the writer's history available. It opens each indicated collector commit and checks the receipt digest, extracts the recorded outputs into separate scratch and recomputes the ledger grades. It never starts a job. For a pending ID, use `python3 jobs/pipeline.py view ID` first. Each job in the roster names its source commit and immutable specification. The paths under `outputs` are relative to that job's verified export. The job may have been collected on a different head.

The compiler completed in the [first build](../../verification/experiments/proof-backlog-stages-2-3/baseline.manifest.json), but its fingerprint step failed because the isolated home lacked Z3. A [linked job](../../verification/experiments/proof-backlog-stages-2-3/solver.manifest.json) declared the existing Z3 receipt and verified the same executable. The [frozen hashes](../../verification/experiments/proof-backlog-stages-2-3/product.json) bind jvmcontract 0.1.0, native strict checking, the target and project readers and Z3 5.3.3 for the induction contracts. The native SAT backend is CaDiCaL. The initial compiler ran under runner revision `78c09662c45e`. The first measurements used `5ddd1601dd06`, which had setup changes. Job records retain the runner identities separately. No differing checker binary earns credit.

The first isolated build also exposed the need to declare the numbered examples' tool and file reads.
The [single supplemental request](../../verification/setups/backlog-23-numbered/request.json)
binds these through readable tasks. The initial pin completed four shallow mirrors, but the input lock
schema rejected its `unshallowed` label. The replacement added the Spring Core 5.3.6 release commit,
checked the completed mirrors and produced a [28-entry lock](../../verification/setups/backlog-23-numbered/input-lock.json).
The recorded pin snapshot and collector digest disambiguate the first pin's output at the same path.
These are setup attempts. Neither ran a proof or measured a new caller.

## Collected Stage 2 evidence

The [first manifest](../../verification/experiments/proof-backlog-stages-2-3/stage2.manifest.json)
ran on `81e63b1395d6c1641a6ba41904b640da04853398`. Collector `729dc7779b27`
holds R01, R02 and G02–G04. Collector `bee5915a17` holds R05. The two independent
Jackson project reviews staged successfully from `2507c3abad`. They matched all 18 registered
side-by-history predictions. The strict experiments below stay separate from the finite project grades.

| Card | Last evidence | Current result and boundary |
| --- | --- | --- |
| R01 | [Brief 20](../../verification/experiments/jvmcontract-20/tables/jackson-1698.json) stopped at AtomicReferenceArray. | Both pins moved to SoftReference construction in BufferRecyclers.getBufferRecycler at line 82 and Object.hashCode in ConcurrentHashMap.putVal at 1012. Both positive and negative controls were blocked. Retry only after those operations have independent support. The public predicate was false for oak, kao and xyz on the parent, true on the fix. No strict credit. |
| R02 | [Revision 1](../../verification/projects/fasterxml/jackson-core/1772/8059e7453b3bb578ac48d3ea7e20d786fce2294e-7dafcba852a8d331cb9dc51dd644a05189fb06da/assessments/empty-builder-registered/plan-revisions/1.plan.json) had the parent refutation and a JDK range-check refusal on the fix. | **New strict fix proof** at unwind 32 and array 96. Both offsets rejected, with zero size and zero materialized bytes. Positive point proved. The false assertion failed at offset 0 and reproduced on the JVM. Parent JVM returned false at both offsets, with no second parent proof. |
| R05 | [Prior cover](../../verification/experiments/concurrency-proof-library/utf8-cover.json) had 3,530 of 5,578 selectors. | **New strict full proof** in 34.609 checker seconds at unwind 160 and array 48. The same driver and implementation digests cover 5,578 fresh and 3,530 inherited, union 5,578. This adds 2,048 selectors. The [leaf reader](../../verification/experiments/proof-backlog-stages-2-3/decoder/reopen_eof.py) checks the historical map and binding. A separate JVM control checked all 78 slices, all 2,048 masks, all 5,578 EOF outcomes, 5,448 wrong texts and rejection of a reader returning another character after EOF. These concrete checks add no proof credit. |
| G02 | [375](../../examples/375-commons-lang-decimal-precision/README.md) had three established predicates and a parent refutation. | All four repeated at 120 seconds, unwind 256 and array 16,384. Selector 0 on the parent returned a Float with raw bits 1036831949 for `0.100000001490116121`. The JVM replay refuted the exact-decimal predicate. Scale 18 and both preservation checks passed on their registered sides. |
| G03 | [650](../../examples/650-reference-array-atomics/README.md) had a 14-selector proof, a wrong-array witness and a refusal. | All repeated. Selector 4 gave 12 on the mutant against 201. Weak compare-and-set still stops at bytecode 18. Leave that control open until spurious failure is modeled. |
| G04 | [337](../../examples/337-jdk-range-fill-alias/README.md) had two all-length proofs and an unresolved extra write. | All 10 fill, 12 caller and 14 extra-write solver answers matched. The extra caller read still yielded SAT where the proof required UNSAT. This leaves induction open. The bounded mutation witnesses stand at their own bounds. A stronger justified frame would warrant reconsideration. |

The [numbered jobs](../../verification/experiments/proof-backlog-stages-2-3/mirrors.manifest.json)
ran on prepared `46be4ee88251bed6e0c23ff549f67240e569cf7e`. They use the repository's ordinary
task route with Git transport directed to the setup mirrors. The decoder control was collected in
`80633d5141`. The seven input checks passed at the readable level. The Spring results below are from collector
`efd72be46f`. The [supplement](../../verification/experiments/proof-backlog-stages-2-3/supplement.manifest.json)
at `84a91ed8bfb3` keeps the original receipts intact. Its two tasks supply missing evidence.

### Spring outcomes and mutation controls

| Obligation | Previous blocker | Frozen result | Checker seconds |
| --- | --- | --- | ---: |
| [R03 preservation](../../examples/305-spring-boot-e8de5a6d-outcome-enum-keeps-mvc-outcome-tags/claims/outcome-preservation.json) | Interface input | Established for null or a fixed status over all Java ints | 0.053 |
| R03 finite labels, before | Interface input | Established, returns a non-null tag with key `outcome` and one of six values | 0.031 |
| R03 finite labels, after | Interface input | Established at the same scope | 0.032 |
| R03 mutant | Interface input | Open after the interpreter rejected the status 200 witness | 0.062 |
| [R04 preservation](../../examples/306-spring-framework-db9a10bf-pattern-match-prefix-startswith/claims/simple-match-preservation.json) | Separate dependency closures | Established on 5.3.6 and 5.3.7 with independently nullable strings of 0–6 UTF-16 units | 12.276 |
| R04 mutant | Nullable string inputs | No graded verdict. The runner rejected a typed string before JVM replay | 1.142 |

**R03** used the original JDK 8 source slices with real initialization, unwind 16 and separate
classpath bindings. The historical M6 correspondence has its original scope. Both JDK 21 and 25
gave all 27 expected results on each original, including null and both int extrema. Status 199
gave INFORMATIONAL, 200 gave SUCCESS, and the mutant changed only 200 to INFORMATIONAL.
That still belongs to the six allowed labels. Membership cannot establish preservation.

The checker found 200. The [interpreter comparison](../../lib/src/equivalence.rs#L2199)
read both outcomes as `<io.micrometer.core.instrument.ImmutableTag>`. Comparing those two
strings loses the tag values. The [proof harness](../../lib/src/harness/mod.rs#L3614) compares
objects by equality here. Both closures load the same micrometer-core JAR
`9aacd657e0904f0b9c2f5bccbc92456b73debd2106cf0232b33f86dea57ab1c7`.
The bound ImmutableTag class (`cd786dc8728e69a3136bfb9004b6f5503c9e683b60e29bba012f966d5fa78eb8`)
compares key and value through getKey, getValue and Objects.equals. The two independent
[driver](../../examples/305-spring-boot-e8de5a6d-outcome-enum-keeps-mvc-outcome-tags/replay/driver/)
readbacks expose exactly the disagreement that the interpreter missed. Retain the three positive
proofs and the Java control at their own grades. Revisit the strict mutation only when replay
distinguishes the returned tag fields. Its execution is `20261215T102318Z-8003335a`.

**R04** used unwind 16 and array bound 6. The two releases agreed with the independent
[glob oracle](../../examples/306-spring-framework-db9a10bf-pattern-match-prefix-startswith/controls/oracle.py)
on all 40 probes on both JDKs. Both `abc*` probes reach the prefix check. Changing `abcdef` to
`xbcdef` turns true into false. Dropping the prefix test changed six answers on each JDK, including
that false case. The mutation's execution `20261215T102321Z-b6edf62c` has a null receipt status.
Its raw pair result has a violation. [Qualification](../../examples/tools/targets/qualification.py#L36)
interprets a structured string as an array alias. It refused `[97,42]` against `[20]` before
running Java. The [preserved models](../../verification/experiments/proof-backlog-stages-2-3/wildcard-models.json)
also contain the full unshrunk input. Reopen formal mutation qualification only once typed
UTF-16 values reach the normal replay route losslessly.

The [independent readback](../../verification/experiments/proof-backlog-stages-2-3/wildcard_readback.py)
in collector `4426704d4d0e` checked both exact models against the original classpath digests.
All eight fresh JVM calls confirmed the predicted split. The independent oracle and 5.3.7
returned false, the mutant true, on both JDKs for both models. This isolates the replay
reader failure. Credit preservation and the concrete negative check. The numbered mutant
receipt still has no formal verdict.

### Commons Numbers preparation

All four [G01 tasks](../../examples/105-commons-numbers-223-pow-of-minus-two-to-the-31/target.json)
stopped before the checker. The Git mirror and JDK 11 were readable, but the isolated Maven
repository lacked `org.apache.commons:commons-parent:pom:105`. The first stopped execution was
`20261215T102310Z-5d0debdb`. The supplemental operation `42ac06bf21b4` requests both pinned
builds and the runtime dependency plugin behind a Maven Central mirror. The linked job requires a
closed mirror and retains strict checksums, fresh per-side repositories and the unchanged guard,
including negative exponents. Only a prepared build justifies this start. Keep the historical
standalone JBMC proof and prior native results separate.

## Frozen pilot

Prepared revision `3527a6733445e4f6c62f1bf5de8f728e0b881b6b` registers all twelve
[children](../../verification/experiments/proof-backlog-stages-2-3/quantified/).
There are 25 primary method and deployment combinations per side, including both Guava builds.
The secondary claims cover the marked window, retained endpoints and duration parsing.
The four legal Agrona copies are preservation checks. Every original comparison remains in place.
An ordinary public review covers its point histories. The strict results require the separate
registered predicates, independent controls and model replay. At the Stage 2 checkpoint no pilot measurement had run.

The [collator](../../verification/experiments/proof-backlog-stages-2-3/collate_backlog23.py)
prints a refreshed roster using the committed batch maps and authoritative collector receipts.
It preserves pending positions and rejects a changed receipt or two competing measurements of one card.
The [wave A](../../verification/experiments/proof-backlog-stages-2-3/wave-a.manifest.json)
and [wave B](../../verification/experiments/proof-backlog-stages-2-3/wave-b.manifest.json)
manifests describe the six strict jobs per wave. Each project has its own generated public job.
S11 uses the predecessor's [resolution adapter](../../verification/experiments/proof-backlog-stages-2-3/retained-public.manifest.json)
with its current project work key and retained archive inventory. Running the standard rebuild on
this position would lose the required UnsafeApi identity. Point and strict evidence are graded separately.
A manifest can be written before the job is submitted. Use the source commit in the roster to order starts.

## Stage 2 checkpoint

**Regression coverage loss in G01.** The original native regression had a refutation.
The current direct-JAR route did not produce any equivalence verdict. It also stopped before
the previous strict StringBuilder refusal on `confined-change`. All other positive regression
claims repeated. Use the [supplemental setup record](../../verification/setups/backlog-23-numbered/setup-record.md)
for the actual input jobs. All seven readable tasks and the one JDK 11 Maven task passed.
Resolution `20261215-135502-resolve-42ac06bf21b4-g01-core-build-buil` ran the two offline
builds in 46.3 and 46.9 seconds. No unlisted source was used.

Collector `cb1592ea7e` holds the linked measurement's own summary. Its working-copy output
path already referred to the first attempt. The two immutable receipts disambiguate those
files. Both jobs and all eight per-task executions remain in the roster. No identical retry ran.

| G01 task | Execution | Current evidence |
| --- | --- | --- |
| `fix-property-before` | `20261215T140631Z-97fad5aa` | Refuted at (−2, 31) in 3.757 s. The earlier route result lacked a qualifying replay in Stage 1. The new model has an independent JVM replay. This strengthens a known witness. |
| `fix-property` | `20261215T140636Z-29b7de98` | Re-established all 32 exponents in 4.193 s. |
| `confined-change` | `20261215T140453Z-823449f5` | Exit 2 in 0.022 s with no outcome. The original 2⁶⁴−1 pairs including negative exponents remain open on native. |
| `regression` | `20261215T140631Z-0313ff51` | Same stop after 0.021 s. Concrete difference confirmed at (−2, 31) only among the 75 probes. |

The first observable equivalence error was `jvmcontract: Not a directory (os error 20)`.
Both [launch records](../../examples/tools/targets/runtime.py#L2144) give the original Maven
JARs directly to `--before` and `--after`, 25 entries each. The process did not report the
offending path. Keep this as an execution problem. Retry those two tasks only once the
numbered route demonstrably handles these exact two archive deployments. No change to dispatch
or substitution of a standalone compilation was made. The original
[oracle](../../examples/105-commons-numbers-223-pow-of-minus-two-to-the-31/controls/oracle.py)
agreed on all 75 probes for both versions on JDKs 21 and 25, including `ArithmeticException`
on the parent and −2147483648 on the fix at the registered exception to equivalence.

### Decisions and costs

Four of five priorities received decisions on every non-mutation claim. Six strict
establishments are new at this scope, across R02, R03, R04 and R05. R01 remains open on both
sides. No new priority refutation was established. The existing R02 parent refutation was reused.
The two Spring controls retain unqualified formal outcomes even though the JVM reproduced both
mutations. No claim earned credit from a JVM contradiction, an assumed gap or a narrowed input.
The G01 regression reached the verifier command but produced no checker outcome. We count the
two failed equivalence launches separately from checker starts.

| Group | Original cases | Eligible cases | Registered | Reached checker | Completed cases | New proof starts on claims | Established | Refuted | Open after start |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| R | 5 | 5 | 5 | 5 | 5 | 8 of 9 | 6 | 0 | 2 |
| G | 4 | 4 | 4 | 4 | 3 | 9 of 11 | 7 | 2 | 0 |
| S | 12 | 12 | 12 | 0 | 0 | 0 of 50 primary | 0 | 0 | 0 |

R02 parent is the ninth priority claim. Its earlier refutation needed only fresh JVM replay.
R03 finite membership on each side counts as a separate original claim. The two R mutations
and G03 wrong-array, weak and G04 extra-write controls are separate from these denominators.
A completed case has all its non-mutation claims attempted or already answered.
All 9 priority claims and 11 regression claims were registered. Eight and eleven respectively
were eligible for a new proof. Every checker start has a terminal result. The five separate
controls reached the checker, with one refutation and four open results. The Jackson gate also
ran three pairs of point checks. R01 hit the same blockers on all four, and R02 passed both.
The original #1698 hold still applies to the original assessment only.

| Jobs through this checkpoint | Starts | Elapsed s | Preparation s | Steps s | Step CPU s | Largest step memory, bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Product, including the failed fingerprint | 2 | 327 | 324.4 | 0.6 | 0.1 | 23,838,720 |
| Supplemental setup, including resolutions and both pins | 18 | 1,796 | 1,398.3 | 387.9 | 310.8 | 2,372,444,160 |
| Stage 2, including project reviews and controls | 14 | 1,246 | 860.6 | 359.6 | 386.1 | 996,167,680 |

This excludes the earlier setup handoff and its one pin. Three linked recoveries addressed the
solver mount, pin metadata and Maven preparation. The two model readbacks for R04 repeated no
proof. Recorded checker time was 48.404 s for the priority tasks and 8.291 s for the regressions,
including the numbered mutation controls. Jackson point checks added 0.392 s. Z3 time is included
in the job totals and unknown separately. Numbered JVM controls took 2.096 and 1.567 s respectively.
A separate duration for every individual model replay is unavailable. In R05 the optional
`records/controls.json` preview ends at 524,288 bytes. The complete `records/execution.json`
and the driver's stdout agree for all 5,578 selectors. The audit uses the complete pair.

Durations in the roster are seconds.
Job costs sum elapsed times across parallel workers, including preparation. Step CPU and
peak memory are runner measurements. Solver time is available separately for the native
numbered attempts. No per-agent spend metric was available. The `unresolved` list provides
the first blocker, job and execution to reopen with the command above. The `publisher`
entries record staged output digests. Publication and landing belong to the watcher.

### Pilot guard checks

Before measuring either wave, [the independent guard reader](../../verification/experiments/proof-backlog-stages-2-3/backlog23_guards.py)
records 158 additional concrete calls on the actual predicates, alongside the original
histories and 52 control points. Inputs include both signed minima, legal zero lengths,
end cursors, both Guava variants, signed zeros, quiet NaN payloads of both signs, the two
remaining defects and rejected heap copies with and without growth. Each witness must be
in the registered domain with the declared signed width. A positive checker answer that a
reachable Java input contradicts is quarantined. A throw can support the list-copy challenge
only at the registered oversized copy, with the same exception in the exact model, the
predicate replay and the independent public readback. Each original registration is unchanged.
These extra calls carry no symbolic credit.

## Wave A checkpoint

**Four of six landed primary properties were proved.** All four cover symbolic inputs.
The [Stage 2 scorecard](proof-backlog-stages-2-3-roster.json) at `69c32d7b39370cf757ae77475c26fd459e3ac0a4`
precedes the nine jobs at `f3555b3d28cfe062cc71ec7c0fd7b54cdde789dd`. Collector
`f3bf34bcb7` holds all nine. The audit checks ancestry against each job's actual source
and opens the previous roster. Job IDs use manifest creation times, which predate submission.

| Case and predicates | Parent | Fix | Primary seconds, parent / fix | Decisive observation or first blocker |
| --- | --- | --- | ---: | --- |
| [S01](../../verification/experiments/proof-backlog-stages-2-3/quantified/S01/registration.json) highByte, highNibble | Both open | Both open | 0.044 / 0.052 | Constructing BitField at line 86 needs `Long.numberOfTrailingZeros(long)`. The 127 point fails to reach either control in the checker. Both widths need this operation. |
| [S02](../../verification/experiments/proof-backlog-stages-2-3/quantified/S02/registration.json) lookup | Open | Open | 0.022 / 0.031 | MapUtils initialization at line 87 needs `TreeMap()` before the call. Retry when supported with initialization intact, using the equal-value callback control first. |
| [S03](../../verification/experiments/proof-backlog-stages-2-3/quantified/S03/registration.json) skip | Refuted | Established | 1.551 / 1.156 | Two zero units, cursor 1 and MAX_LONG give −1 on the parent and 1 on the fix. Fix suffix is EOF, reset suffix is zero then EOF. |
| [S04](../../verification/experiments/proof-backlog-stages-2-3/quantified/S04/registration.json) copy | Refuted | Established | 0.053 / 0.142 | An empty list with destination [0] throws ArrayIndexOutOfBoundsException during the parent copy. The fix returns that destination and the list stays empty after mutation. |
| [S05](../../verification/experiments/proof-backlog-stages-2-3/quantified/S05/registration.json) whole and range on JRE and Android | Four refuted | Four established | 154.572 / 77.257 | [0,0,−1] at MIN_INT rotates to [0,−1,0] on both parents and [−1,0,0] on both fixes. Both overloads reproduce it with the full three-cell range. |
| [S06](../../verification/experiments/proof-backlog-stages-2-3/quantified/S06/registration.json) overlay | Refuted | Established | 1.337 / 1.678 | One zero byte overwritten by zero at 0 leaves position 0 on the parent. A further zero yields length 1 against 2 on the single-write path. Both fix paths reach length 2. |

All six were eligible, registered, attempted and completed. On each side ten primary
method and deployment combinations reached the checker. The parents have seven refutations
and three opens. The fixes have seven proofs and three opens. Both sides decided the same
four cases. Five of seven positive controls proved on each side and five of seven false
controls failed as intended on each. S01 and S02 blocked the others. S04's parent rejects
the copy before the tail is readable, as registered. The fix preserved 77 in the tail.
No false control passed. Every accepted model was read back on both JVM deployments.
The independent project workers agreed on all 26 side histories for S01–S03. The strict
workers matched all 60 public histories across the seven deployment pairs, all 28 control
points and 52 additional predicate calls. Existing observation-only records keep their grade.

The proofs use the same strict native engine, unwind 32, maximum array length 96, 60 s
per call, and no assumed gaps. S03 ranges over all nonnegative longs, lengths through 7,
every cursor and arbitrary UTF-16 code units. The new property excludes mutable input.
S04 ranges over independent int arrays through 5 and 7 cells, the empty case, every legal
result index and every changed value. S05 ranges over seven lengths, 84 nonempty subranges,
arbitrary int elements and all signed int distances on both deployments. S06 covers all byte
contents, lengths through 5 and 4 respectively, positions, legal slices including zero and
one further byte. Low bits of independent signed slots cover every char or byte. The new
domains leave all broader historical questions open.

The nine jobs used 1,027 summed elapsed seconds, 351.0 preparation seconds, 650.9 step
seconds and 809.9 step CPU seconds. Largest step memory was 1,454,206,976 bytes. The 48
checker calls used 238.874 s, of which 232.108 s were for Guava. The proof workers' JVM
points took 7.386 s and their model replays 3.383 s. No repeat jobs. Public comparison
and formal proof grades remain separate. The project review receipts still await staging.

## Wave B checkpoint

Wave A was sealed at `24169bca0cd88311f4fa6f41d7c27ca4ecb16b4d` before the measurements
at `d36cf16be374f5de81337b27ba3deacb65f8a45b`. The initial jobs were collected in
`0fc5f08b1f`, `e5e6d1c3d8`, `c139eeef10`, `9c9d4c6cc8` and `416e46909a`.
All six cases were eligible, registered, attempted and completed. **Three landed cases
were proved.** The strict jobs used the same executable, options and guard checks as wave A.

| Case and predicates | Parent | Fix | Primary seconds, parent / fix | Decisive observation or first blocker |
| --- | --- | --- | ---: | --- |
| [S07](../../verification/experiments/proof-backlog-stages-2-3/quantified/S07/registration.json) full, capped | Both open | Both open | 0.043 / 0.052 | `FilterReader(Reader)` in ProxyReader at 45 or the capped delegate at 9. The marked variant also stopped there. |
| [S08](../../verification/experiments/proof-backlog-stages-2-3/quantified/S08/registration.json) double and float, max and min | Four refuted | Four established | 0.216 / 0.265 | Selector 13 gives [−0,+0] for both maxima and 10 gives [+0,−0] for both minima. Parents retain the first zero. The fixes return +0 for max and −0 for min. |
| [S09](../../verification/experiments/proof-backlog-stages-2-3/quantified/S09/registration.json) exact double, float, zero tolerance | First two refuted, tolerance open | Three established | 0.246 / 19.664 | Five zeroes followed by an all-ones quiet NaN, start 5. Both parent exact searches give −1 instead of 5. The parent tolerance route stops at double subtraction with unspecified NaN result encoding. |
| [S10](../../verification/experiments/proof-backlog-stages-2-3/quantified/S10/registration.json) cuts | Refuted | Established | 7.597 / 7.746 | Five NULs then DBFF DFFF, marker dot, budget 3. Parent keeps an isolated DFFF after the dot. The fix returns NUL and dot. |
| [S11](../../verification/experiments/proof-backlog-stages-2-3/quantified/S11/registration.json) four rejected heap copies | Four open | Four open | 0.106 / 0.104 | `System.getProperty` at SystemUtil initialization line 67 blocks every overload and all four legal overlays. The wrong prediction separately stops at BufferUtil initialization in ExpandableArrayBuffer at 62. |
| [S12](../../verification/experiments/proof-backlog-stages-2-3/quantified/S12/registration.json) print | Open | Open | 0.074 / 0.041 | The static field `ChronoUnit.MICROS` blocks print and parse. The floor-rounding control hits `Pattern.compile` in DurationStyle at 78. |

**Marked window.** On both pins the JVM still gives `0/1/-1;4/4` for mark(2) with global
limit 5. The fix prediction `0/1/-1;2/2` in [#860.3](../../examples/549-commons-bounded-reader-skip/comparison.json)
remains contradicted. The global control with limit 3 and request 5 changed from `5/-1/5`
to `3/-1/3`. With a capped delegate, request 3 still advances just one character but the
fix leaves 1 and 2 readable. These are original JVM observations.

**Endpoint loss.** The separate S10 endpoint requirement was formally **refuted on both
pins**. On the fix, five NULs followed by the final pair DBFF DFFF, marker two dots and
budget 5 give two NULs and two dots. One NUL, two dots and the complete pair fit. On the
parent, three NULs then that pair, one dot and budget 4 give two NULs, dot and an isolated
DFFF. Both models were replayed on both revisions, preserving code units and code-point
readback. The [existing candidate RC-2d1cca9756](../../verification/review-candidates.md#rc-2d1cca9756)
retains the simpler `abc😀` observation. The fix gives `ab.` although `a.😀` fits. This
refutes a specific stronger requirement and leaves maintainer intent open.

**Raw bits and signed limits.** The S08 JVM grid independently compared 84 sequences
per method and side. Each parent method missed 7 and each fix missed 0. S09's free
inputs are length 0–6, every signed int start and six independent raw words at each
precision. The encoding quiets signaling NaNs before the call and is the identity on
all allowed words. The snapshots preserved both payloads at MAX_INT. S10 maps isolated
surrogates out of the input, leaves every legal string unchanged and checks every ordered
split including an empty retained side. Length and budget range from 0 to 7 with either
marker. The broader project questions stay open outside these exact predicates.

The S12 JVM table tested 49 pairs per side. The independent integer oracle took the
quotient toward zero before checking the signed range. Parent printing overflowed 28
times, including 26 times when a representable string was required. All 21 successful
prints parsed correctly. The fix matched all 49 expectations. Its 47 successful prints
parsed to the truncated duration and the two overflows were at the endpoints plus
1,000 ns outward. At −999 ns outward the minimum printed `-9223372036854775808us`
and parsed back. At −1,000 ns the exception was during printing and its cause was null.
No arithmetic-only or finite table result closes either quantified property.

**Agrona caller correction.** The [first comparison](../../verification/experiments/proof-backlog-stages-2-3/quantified/S11/points-at-registration.json)
inherited the old caller's compiled digest `b8d928c65290`. Its 32 observations were
unassessed. [Revision 1](../../verification/experiments/proof-backlog-stages-2-3/retained-public-v2.manifest.json)
at `d8efda6e0de24d4462cb4a03b6667a4502ba3f8b` binds the extended caller `09ee72427576`
after seeing those results. It changes no prediction, provider pin, guard, or study code.
The linked finite job matched all 32 observations, each with four class bindings. Both
runs used the same original resolution archives. With bounds checks enabled and growth
required, each overload rejected the bad slice. The parent capacity grew from 4 to 6
and appended two zeros. The fix preserved all four bytes and capacity. Relative NIO
position remained 1 with limit 3 on rejection and advanced to 3 on the legal copy.
No formal check was repeated.

Wave B completed 15 primary checks per side. Seven parent counterexamples reproduced
and eight parent claims remained open. Eight fix proofs qualified and seven fix claims
remained open. Both sides passed three of six positive controls and refuted three of
six false controls. The rest were blocked. All 80 registered public histories, 24
control points and 106 additional calls from these strict workers matched. The five
project comparisons independently matched 70 side histories on their current attempts.

The 12 jobs include one corrected comparison. They used 1,601 summed elapsed seconds,
532.7 preparation seconds, 1,034.5 step seconds and 1,885.7 step CPU seconds. Peak step
memory was 6,087,868,416 bytes. The 68 checker calls used 50.669 s, concrete point
checks 13.647 s and model replays 3.470 s. The Spring public review reported CPU
throttling under its three-CPU quota. Its comparisons still completed.

## Final scorecard

| Pilot gate | Result |
| --- | --- |
| Eligible, registered, attempted, completed | 12 of 12 at each step. All 50 primary side and deployment obligations reached terminal outcomes. |
| Qualified landed primary decisions | **7 of 12**, above the goal of 6. S03, S04, S05, S06, S08, S09 and S10. All seven establish every required variant. |
| Meaningful symbolic coverage | **6 of those 7**, above the goal of 3. S08 indexes a small finite table and earns no depth credit. |
| Decisions on either side | The same seven cases. Parent failures, mutants and secondary violations add no cases. |
| Integrity | Zero accepted JVM contradictions. All 32 pilot counterexamples replayed on both original deployments, including 16 false controls. Ten other false controls were blocked before a decision. |
| Delivery | All 55 job receipts checked. The two Jackson project reviews were staged. The eight pilot project reviews still need private staging. |

| Pilot obligation class | Registered and completed | Established | Independently refuted | Open |
| --- | ---: | ---: | ---: | ---: |
| Parent primary | 25 | 0 | 14 | 11 |
| Fix primary | 25 | 15 | 0 | 10 |
| Marked window, endpoints and parsing, both sides | 6 | 0 | 2 | 4 |
| Legal Agrona preservation, both sides | 8 | 0 | 0 | 8 |
| Positive controls | 26 | 16 | 0 | 10 |
| False controls | 26 | 0 | 16 | 10 |

The parent of S09 has two independently refuted variants, sufficient to refute the
whole conjunction. Its tolerance variant remains open. Each job checked its registered deployment and method on the frozen verifier. The pilot reused
the twelve sets of point histories, all four numbered fixtures, the signed-zero and
NaN bit representations and the twin-cursor pattern across the IO cases. The guards
use bounded lengths and arbitrary primitive slots, preserving the requested value
ranges. No result demonstrates transfer to a new project.

Across the campaign, 54 jobs passed and the original fingerprint attempt failed.
All are accounted for, including four linked corrections. The 55 starts used 5,997
summed elapsed seconds, including 3,467 s of preparation. Recorded steps used
2,433.5 s wall and 3,392.6 CPU seconds. The two pilot waves together used 289.543 s
of checker calls, 21.033 s on points and 6.853 s on model readbacks. Runner revisions
are kept per receipt. The A and B runner commits were `70d6e48af863` and `f3bf34bcb732`.
Both workers verified the original binary and reader digests. No version drift was pooled.
Queue times in the receipts include intervals before submission for prewritten manifests.
Agent spend and total simultaneous memory are unknown.

## Reopen and retry criteria

The roster's `unresolved` array gives the exact task, side, deployment, receipt job,
execution when available and first stop. Run the [audit](../../verification/experiments/proof-backlog-stages-2-3/backlog23_reopen.py)
with the command above, then use the position's `inspect` command for the existing job.
The `jobs` entry provides the immutable collector revision, specification, receipt digest,
runner, resources and paths. `priorMeasurements` retains the pre-build G01 attempt and
`priorPublicJobs` retains the unassessed S11 attempt. Reopen these before considering
another job. The same source, guard and bound without a new fact would repeat the stop.

| First stop and smallest control | Affected pilot primary obligations, counted by side and deployment | Distinct projects | What would justify another attempt |
| --- | ---: | ---: | --- |
| Trailing-zero count at BitField construction, high-byte point 127 | 4, S01 | 1 | Support the long operation over its full width. |
| TreeMap initialization, present key with value and fallback 127 | 2, S02 | 1 | Construct the empty map under real class initialization. |
| FilterReader construction, limit 3 with request 1 | 4, S07 | 1 | Support the delegate constructor on both readers, then revisit the marked twin separately. |
| Double subtraction with NaN, zero tolerance | 1, S09 parent | 1 | Establish a justified NaN result rule for the tolerance path without assuming a payload. |
| System property lookup at bounds initialization, heap capacity 4 | 8, S11 | 1 | Qualify actual property values and BufferUtil startup on the exact checked JDK. Keep bounds checks enabled. |
| ChronoUnit.MICROS read, −1,999 ns | 2, S12 | 1 | Support the constant and Pattern compilation on the full print and parse paths. |

Each exact unsupported operation above recurs within one project. Initialization or
construction prevents progress across Commons Lang, Commons Collections, Commons IO
and Agrona. The stage 2 stops and their witnesses are documented in the individual R
and G rows. The next decisions concern reference and constructor semantics, strict
replay of structured values, the numbered archive launch and the induction frame.
Those belong to the corresponding verifier, replay, numbered-target and induction
owners. No shared fixes, assumption removal, or Stage 4 experiments were undertaken.

The campaign grades come from the independent collector audit. The eight project
assessments still await private review staging. Use the URL, fix revision and assessment
key in each project row when staging is authorized. Preserve the original observation
labels and candidate. Admission and landing remain with the watcher.

## Evidence reused

All historical paths below are relative to intake `96e43184109553ea094091d70faa9b8376dfa4d1`.
The roster retains full pins, setup job IDs, input and receipt digests, classpaths and the
parent questions. The comparison is between landed pins unless a release or an in-repository
fixture is named. Test counts come from the original setup for both sides together. A dash
means no count is claimed here. The original projects retain their build and signature limits.

| Card | History | Pins or fixture | Deployment and evidence | Prior tests |
| --- | --- | --- | --- | ---: |
| R01 | [Jackson #1698](../../verification/projects/fasterxml/jackson-core/1698/e7acd64cc99bd346704423dc2bfea1ab0a08ddff-211cf2c5d91abbec38067f37efc1363cd4e88ee3/review.md) | `e7acd64cc99b` → `211cf2c5d91a` | [JDK 21, spelling gate, reconstructed BOM 2.18](../../verification/projects/fasterxml/jackson-core/1698/e7acd64cc99bd346704423dc2bfea1ab0a08ddff-211cf2c5d91abbec38067f37efc1363cd4e88ee3/original-deployment.json) | 36 |
| R02 | [Jackson #1772, empty builder](../../verification/projects/fasterxml/jackson-core/1772/8059e7453b3bb578ac48d3ea7e20d786fce2294e-7dafcba852a8d331cb9dc51dd644a05189fb06da/assessments/empty-builder-registered/review.md) | `8059e7453b3b` → `7dafcba852a8` | [JDK 21, plan revision 1, reconstructed BOM 3.3](../../verification/projects/fasterxml/jackson-core/1772/8059e7453b3bb578ac48d3ea7e20d786fce2294e-7dafcba852a8d331cb9dc51dd644a05189fb06da/assessments/empty-builder-registered/original-deployment.json) | 13 |
| R03 | [305, Spring Boot MVC](../../examples/305-spring-boot-e8de5a6d-outcome-enum-keeps-mvc-outcome-tags/README.md) | `9b8decf99c96` → `e8de5a6d95ff` | [JDK 8 source slices and original probes](../../examples/305-spring-boot-e8de5a6d-outcome-enum-keeps-mvc-outcome-tags/target.json) | — |
| R04 | [306, Spring Core glob](../../examples/306-spring-framework-db9a10bf-pattern-match-prefix-startswith/README.md) | `83c6d1009502` → `b1280ffeaaa3` | [5.3.6 and 5.3.7 release closures](../../examples/306-spring-framework-db9a10bf-pattern-match-prefix-startswith/target.json) | — |
| R05 | [341, separate decoder](../../examples/341-utf8-chunk-boundaries/README.md) | separate | [separate EOF task and historical partitions](../../examples/341-utf8-chunk-boundaries/target.json) | — |
| G01 | [105, Commons Numbers](../../examples/105-commons-numbers-223-pow-of-minus-two-to-the-31/README.md) | `e7c172d2f4c7` → `8cfc04e8719d` | [Maven pair rebuilt with JDK 11](../../examples/105-commons-numbers-223-pow-of-minus-two-to-the-31/target.json) | — |
| G02 | [375, Commons Lang decimal](../../examples/375-commons-lang-decimal-precision/README.md) | `1dd7cb14c233` → `5904c573ffac` | [captured Maven builds and original tests](../../examples/375-commons-lang-decimal-precision/target.json) | — |
| G03 | [650, atomics](../../examples/650-reference-array-atomics/README.md) | original / redirected | [original and wrong-array mutation](../../examples/650-reference-array-atomics/target.json) | — |
| G04 | [337, range fill](../../examples/337-jdk-range-fill-alias/README.md) | original / extra | [induction contracts and bounded controls](../../examples/337-jdk-range-fill-alias/target.json) | — |
| S01 | [Commons Lang #1749](../../verification/projects/apache/commons-lang/1749/1a7ffb62400e6d7a666943de7f0c81d218ea7d0c-98dc24990bf93234cf63ed5c5dd43a4f07847baa/review.md) | `1a7ffb62400e` → `98dc24990bf9` | [JDK 21, original JAR pair](../../verification/projects/apache/commons-lang/1749/1a7ffb62400e6d7a666943de7f0c81d218ea7d0c-98dc24990bf93234cf63ed5c5dd43a4f07847baa/original-deployment.json) | 35 |
| S02 | [Commons Collections #704](../../verification/projects/apache/commons-collections/704/b219ccbe7b95250abd3ba3143edf340b7fad1943-6171ecbb1dc89f3e2d3bae659b6364995fbc6027/review.md) | `b219ccbe7b95` → `6171ecbb1dc8` | [JDK 21, original JAR pair](../../verification/projects/apache/commons-collections/704/b219ccbe7b95250abd3ba3143edf340b7fad1943-6171ecbb1dc89f3e2d3bae659b6364995fbc6027/original-deployment.json) | 132 |
| S03 | [Commons IO #932](../../verification/projects/apache/commons-io/932/841736875c179084964a688753c3857003e709a1-8b35938f980905e35a0f5274d0afaf5f2d5e2bd9/review.md) | `841736875c17` → `8b35938f9809` | [JDK 21, original JAR pair](../../verification/projects/apache/commons-io/932/841736875c179084964a688753c3857003e709a1-8b35938f980905e35a0f5274d0afaf5f2d5e2bd9/original-deployment.json) | 34 |
| S04 | [541, fastutil #325](../../examples/541-fastutil-list-copy/observations.json) | `faa22ac0b26e` → `a1840bcc81f0` | [JDK 17, archive digests](../../examples/541-fastutil-list-copy/runtime.json) | — |
| S05 | [542, Guava #8811](../../examples/542-guava-minimum-rotation/observations.json) | `efae76a11d06` → `c0a8a1edc693` | [JDK 17, JRE and Android archive digests](../../examples/542-guava-minimum-rotation/runtime.json) | — |
| S06 | [551, fastutil #384](../../examples/551-fastutil-overwrite-cursor/observations.json) | `a3d44187dca3` → `cbf3c2ec706d` | [JDK 17, archive digests](../../examples/551-fastutil-overwrite-cursor/runtime.json) | — |
| S07 | [549, Commons IO #860](../../examples/549-commons-bounded-reader-skip/observations.json) | `cfe19ad9dcc9` → `e806e6b59269` | [JDK 17, archive digests](../../examples/549-commons-bounded-reader-skip/runtime.json) | — |
| S08 | [Commons Lang #1733](../../verification/projects/apache/commons-lang/1733/c3e09d34864d434ad671944d693d67ee07206cfc-aafee70bfdfc7617ed509b54e3971441a3a5f57d/review.md) | `c3e09d34864d` → `aafee70bfdfc` | [JDK 21, original JAR pair](../../verification/projects/apache/commons-lang/1733/c3e09d34864d434ad671944d693d67ee07206cfc-aafee70bfdfc7617ed509b54e3971441a3a5f57d/original-deployment.json) | 539 |
| S09 | [Commons Lang #1718](../../verification/projects/apache/commons-lang/1718/034fea0a8d8b87cd3bacdf52334186d3ec74aa97-3e50a7f9cf103357d781483d41ec9c9386e69e9d/review.md) | `034fea0a8d8b` → `3e50a7f9cf10` | [JDK 21, original JAR pair](../../verification/projects/apache/commons-lang/1718/034fea0a8d8b87cd3bacdf52334186d3ec74aa97-3e50a7f9cf103357d781483d41ec9c9386e69e9d/original-deployment.json) | 716 |
| S10 | [Commons Lang #1758](../../verification/projects/apache/commons-lang/1758/e0394dccff43d878051c7cbcbf3255b47858a439-4c83821cf01bfd13314ffb6a026b9c2e96fd2b63/review.md) | `e0394dccff43` → `4c83821cf01b` | [JDK 21, original JAR pair](../../verification/projects/apache/commons-lang/1758/e0394dccff43d878051c7cbcbf3255b47858a439-4c83821cf01bfd13314ffb6a026b9c2e96fd2b63/original-deployment.json) | 17 |
| S11 | [Agrona #385, backlog-13-v1](../../verification/projects/aeron-io/agrona/385/d001aad20e49bc5d21b0dc0e37a20a2aaa7468b0-35faefdf13054e7bf284d6f9982bde51d040c682/assessments/backlog-13-v1/review.md) | `d001aad20e49` → `35faefdf1305` | [JDK 25, resolution JARs only](../../verification/projects/aeron-io/agrona/385/d001aad20e49bc5d21b0dc0e37a20a2aaa7468b0-35faefdf13054e7bf284d6f9982bde51d040c682/assessments/backlog-13-v1/original-deployment.json) | 14 |
| S12 | [Spring Boot #52557](../../verification/projects/spring-projects/spring-boot/52557/7c1bef5e4d7d74642eca5defe24beec37f57810f-9ef5b48b9a077778763fc95224136c3aec843144/review.md) | `7c1bef5e4d7d` → `9ef5b48b9a07` | [JDK 25, module with 33 dependencies per side](../../verification/projects/spring-projects/spring-boot/52557/7c1bef5e4d7d74642eca5defe24beec37f57810f-9ef5b48b9a077778763fc95224136c3aec843144/original-deployment.json) | 79 |

The three Commons Lang comparisons in wave B use six distinct JAR digests despite their
common snapshot name. The four numbered pilot comparisons reuse 15 checked archives.
Their JDK and artifact checks cannot recover build provenance. The three archive-bound
project controls in A and the five in B use the historical routing and roles. S11's
[retained selection](../../verification/projects/aeron-io/agrona/385/d001aad20e49bc5d21b0dc0e37a20a2aaa7468b0-35faefdf13054e7bf284d6f9982bde51d040c682/assessments/backlog-s11-v1/retained.json)
binds the two resolution outputs. Both later builds changed UnsafeApi.
