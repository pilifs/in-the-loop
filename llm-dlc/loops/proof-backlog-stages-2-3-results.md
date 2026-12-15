# Proof backlog · Stages 2 and 3

[Commission](../../briefs/accepted/proof-backlog-stages-2-3.md) · [Roster](proof-backlog-stages-2-3-roster.json) · [Setup handoff](proof-backlog-stages-2-3-setup.md) · [Campaign files](../../verification/experiments/proof-backlog-stages-2-3/)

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

The [remaining jobs](../../verification/experiments/proof-backlog-stages-2-3/mirrors.manifest.json)
run on prepared `46be4ee88251bed6e0c23ff549f67240e569cf7e`. They use the repository's ordinary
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
