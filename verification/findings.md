# Verification findings and decisions

What the verification runs turned up that needs a person: verdicts against a change, failures a submitter has to
fix, and decisions the managing agent took that change what the results mean. The agent running
[`/run-verification`](../.claude/skills/run-verification/SKILL.md) adds an entry whenever a run produces one, and
updates or closes entries when a later run settles them. Results themselves stay in [`results/`](results/); this
page is the short list of what is still open, and what was decided, so that nothing is lost between sessions.

Each entry has an id (`VF-NNN`, never reused). Nobody types a new number: an entry is written under a provisional id, `VF-NEW-SLUG` (`python3 llm-dlc/tools/finding_numbers.py new SLUG`), and the line numbers it at the next landing ([operating notes](../llm-dlc/operating-notes.md#a-finding-is-written-under-a-provisional-id-and-the-line-numbers-it)). Its fields:

- **Status**: `open` (needs someone), `decided` (a decision was taken and is recorded here, nothing to do), or
  `closed` (settled: say by what, with the job or commit). Open entries come first, newest first; the rest follow.
- **Importance**, for an open entry: `1` could lose data, publish something private or accept a wrong verdict, `2` blocks or
  breaks runs, landings or a release, `3` costs time or confuses, `4` is housekeeping. `python3 factory finding list`
  prints the open entries in this order.
- **Raised**: the date, the machine (`runner.host`), and the run's job ids and the commit they ran at.
- **Found**: what happened, with the evidence a reader needs without the logs.
- **Needs**: what would settle it, and who should act: the submitter, a brief's loop, or the user.
- **Tracked in**: where the work lives, if anywhere else (a brief's Progress, an example's notes).
- **Closes when**: the check that settles it, usually a job to rerun unchanged.

## Open

### VF-NEW-lost-stop-of-an-offline-worker: an offline OpenCode worker sometimes never notices that it was asked to stop

- **Importance**: 2
- **Status**: open
- **Raised**: 2027-01-01. Seen by the reviewer of `ink-q323` and then repeated with scripted clients on the development machine.
  No job and no real client. The worker's code is the same on the line at `c449252ee69e`.
- **Found**: The launcher stops an offline worker by closing its control pipe. In the sandbox, `stop_on_eof` in
  [`harness_trial.py`](../factory/harness_trial.py) turns that into one `SIGINT`, and the worker relies on the `KeyboardInterrupt` that follows.
  Python drops an exception that is raised while it clears away an object. OpenCode's transport opens and closes a connection for every
  question to its server ([`http`](../factory/clients/trial_transport.py)), so the signal sometimes strikes while a socket is being closed.
  The worker then goes on as if nobody had asked.
  - 8 of 850 late stops went this way with OpenCode, and none of 90 with Pi, which asks over a pipe. 760 of the 850 ran in a copy that only
    logged more. The scripted turn that waits for its stop (`hold`) comes with `ink-q323`.
  - In one of them the worker had seen the closed pipe and the signal arrived in `socket.py`, `_real_close`. Three seconds later it was still
    reading messages. A short script shows the same loss with an exception in `__del__`.
  - The launcher waits 10 seconds (`GRACE` in [`managed_worker.py`](../factory/clients/managed_worker.py)) and then kills the sandbox. The
    turn stays uncertain, `reconcile` refuses with "unconfirmed offline completion", and the session is held.
  - So nothing is started twice, but the conversation can't go on.
- **Needs**: a stop that is repeated until the worker has noticed it, without interrupting the clean-up that follows. This changes the worker
  of live offline turns, so the repair starts only when the user says so.
- **Tracked in**: nowhere else yet.
- **Closes when**: a test in which the first signal is dropped on purpose still ends with a cancelled turn and its receipt, for OpenCode and Pi, and
  500 late stops of OpenCode with the scripted client leave none uncertain.

### VF-218: the Java proof cache reuses stored proofs after callback-only edits

- **Importance**: 1
- **Status**: open
- **Raised**: 2026-12-27. Isolated diagnostic and independent scoped native-checker probes on [`callback-cache`](experiments/callback-cache/README.md) (`eade98198b28`, integrated at `b76e34806429`).
- **Found**: Changing only an application method reached indirectly through a non-inert library call or a virtual/interface method handle left `closure::Walk` (`lib/src/closure.rs`), `ClaimKey` (`lib/src/spec/cache.rs`), and `jvmcontract impact` (`lib/src/impact.rs`) unchanged:
  - In `objects_hashcode` (`cb.HashCaller#m(int n)` returning `java.util.Objects.hashCode(new K(n))` under `result == n`), changing `K.hashCode()` from `return n;` to `return n + 1;` changed the JVM result at `5` from `5` to `6`, yet `K.hashCode()I` was absent from the closure, `impact` reported `unchanged`, and a warm `--engine native --cache` run served Build A's stored `verified` result while a cold run on Build B refuted the claim.
  - In `method_ref_supplier` (`Op o = new A(); IntSupplier s = o::get; return s.getAsInt();` under `result == 1`), `Insn::InvokeDynamic` pushed the `REF_invokeInterface` handle `cb/Op.get()I` onto `work` without resolving concrete dispatch targets; changing `A.get()` from `return 1;` to `return 2;` left `A.get()I` out of the closure and `impact` reported `unchanged`.
- **Needs**: Follow virtual and interface `MethodHandle`s (in `invokedynamic` and loadable constants) through concrete dispatch just like `invokevirtual`/`invokeinterface`, include application callback implementations reachable through non-inert library calls, inherited library methods, string concatenation, record `ObjectMethods`, and reflective invocations (treating unresolved cases conservatively so the cache misses and `impact` never reports `unchanged`), and bump `spec::cache::PROJECTION` so pre-repair stored entries are never served.
- **Tracked in**: [`llm-dlc/regressions/esc-5d59f6d6b096472383245be44a8b3b6d.json`](../llm-dlc/regressions/esc-5d59f6d6b096472383245be44a8b3b6d.json) and `lib/tests/reuse.rs`.
- **Closes when**: Pre-repair cache records are rejected, callback and handle changes across library calls and method references miss the cache and report `invalidated` in `impact` while refuting falsified claims, and unchanged repeats and unrelated edits continue to hit.

### VF-217: the Java checker reports differences in unchanged methods

- **Importance**: 1
- **Status**: open
- **Raised**: 2026-12-27. Review of the [objects job](results/2026/12/27/20261227-134400-q126-repair-objects-15b269bf/result.json)
  on `9f8efd7c8378` found two misleading refutations. The receipt identifies the runner.
  The reviewer also tried three unchanged synthetic pairs with JBMC and the enum pair
  with the native engine. Those four checks are outside the repository.
- An [abstract return type](results/2026/12/27/20261227-134400-q126-repair-objects-15b269bf/outputs/verification/java-shortcuts/records/objects/ret-equals/index.json)
  and an enum can each have a separate class in the previous build. The generated
  call asks the previous method to return `q.Shape` when it returns `before.q.Shape`.
  A JVM reproduces the harness's `NoSuchMethodError` even if both builds are identical.
- A method declared to return [Object](results/2026/12/27/20261227-134400-q126-repair-objects-15b269bf/outputs/verification/java-shortcuts/records/objects/ret-object/index.json)
  can return an application object. The check compares `before.q.Net` and `q.Net`
  as different classes. This alone can make an unchanged method look different.
- The reviewer's stand-in tests on `29a581df1acb` also exposed the copies
  inside `List.of(new Net(x))`. When only the JVM could compute an application
  result, the report claimed a difference with `<an object>` on both sides.
  Neither the container nor the JVM run removes the extra class copy.
- These paths predate the [shortcut repair](#vf-216-the-java-checker-verified-five-claims-that-a-jvm-contradicts).
  Removing the identical exit for dynamic observations exposed them on unchanged
  methods too. Neither symptom establishes a change in the program or a false verification.
  Treat a reported difference on these paths as inconclusive until its cause is checked.
- The search of public results is incomplete. A text search of loose and packed
  files identified about 416 records with readable counterexamples. Only the two
  synthetic cases above showed this fault. Of about 265 other possible comparisons
  with only a verdict, the assertion or return type ruled out these failure modes
  in about 175. About 90 lacked enough information. About 14,500 further records
  named no comparison. Of 100 sampled at random, the reviewer set one aside and
  found no confirmed two-version comparison among the other 99.
- Two independent counts of the [earlier recheck](../llm-dlc/loops/recheck-portions-results.md),
  including the [repeat](../llm-dlc/loops/recheck-portions-results.md#the-repeat-of-seven-rows),
  agreed on the 236 refutations named in its reports (115 stored and 121 new).
  After comparing those counts, the reviewers examined the case packs shared
  by selector tasks. Counting each member once added 6,345 new refutations.
  All 6,581 were readable and none showed any of the four symptoms above.
  This count excludes the separate trial and unrun rows. It overlaps the public
  search and the totals cannot be added.
- Most refutations checked one version. All 40 comparisons with two outcomes
  (20 stored and 20 new) showed a concrete difference. For
  [312](../examples/312-invoice-ordered-rate-jars/receipts/invoice-values/20261120T030129Z-04200fd6/result.json)
  and [314](../examples/314-arraycopy-exceptional-prefix/receipts/exceptional-poststate/20261120T034909Z-1c1bc422/result.json),
  the stored receipt preserved both JVM outcomes even though the verifier record
  kept only the witness. Both searches excluded private archives and held results.
- The [quick regression](java-shortcuts/README.md#differences-caused-by-class-copies)
  reproduced the problem on all six unchanged and changed comparisons using a
  stand-in solver. The correction in `c4c3b7e75e73` refuses those comparisons, checks
  the generated member descriptors and preserves differences caused by the program
  itself. This tests how the checker judges a supplied counterexample. The finding
  stays open because no solver has run on the correction.
- **Closes when**: The three unchanged pairs give no false difference. Their changed
  controls give no false verification or harness error presented as a witness.
  A linkage error thrown by the program itself remains observable.

### VF-216: the Java checker verified five claims that a JVM contradicts

- **Importance**: 1
- **Status**: open
- **Raised**: 2026-12-27. The [12 jobs](batches/q126-java-shortcuts.json) used
  [made-up programs](java-shortcuts/README.md) at `9c6760cae194`. Their receipts identify the runner.
  Each comparison ran twice in fresh processes. The two JVM builds used the same binary names,
  OpenJDK 25.0.5 and javac 25.0.5 with parameter names and Java 17 class files.
- **Found**: All five ordinary checks reported verification for every Java `int` input.
  The JVM contradicted each claim within its stated domain. In the four equivalence checks
  the comparison run changed only `--no-shared-callees` and the work directory.
  The property check used the native engine with and without the setter lemma.

| Case and first receipt | JVM observation and ordinary proof | Comparison without the shortcut |
|---|---|---|
| [1. Returned object](results/2026/12/27/20261227-113435-q126-java-shortcuts-price-a-e69262af/result.json) | The statement compares the returned `Price` through `cents()`. At 5 it gave 5 and 6. Only `Net.cents()` changed. The checker declared the reachable methods identical and ran no solver. | Unverifiable. See the replay issue below. |
| [2. Setter contract](results/2026/12/27/20261227-113435-q126-java-shortcuts-setter-a-f52af52b/result.json) | The checker proved that `setLevel(v)` changes only `level` on a fresh account, whose `locked` flag starts false. It applied that guarantee after the caller set the flag true and verified that the caller returns true. The setter cleared the flag. The JVM returned false at 5 and 0. | Refuted at 0. Declaring both writes also refuted the claim. The fresh account alone satisfies the lemma. |
| [3. Application exception](results/2026/12/27/20261227-113435-q126-java-shortcuts-bad-a-1069de42/result.json) | The checker shared `H.square` across the two builds. At −1 the old caller caught its own `Bad` and returned 0. The new one threw `Bad`. The shared helper failed to preserve the old exception's class identity. | Refuted at −1. The [JDK exception control](results/2026/12/27/20261227-113435-q126-java-shortcuts-jdk-a-bc736e3a/result.json) was refuted in both modes. |
| [4. Signed zero](results/2026/12/27/20261227-113435-q126-java-shortcuts-inverse-a-ab66a212/result.json) | At 0, `H.inverse` received −0.0 and +0.0. The comparison with zero returned false and true. The shared helper treated the arguments as equal. The observed result is boolean. | Refuted at 0. |
| [5. Class initialization](results/2026/12/27/20261227-113435-q126-java-shortcuts-init-a-2021e050/result.json) | Each JVM first initialized `H` at the call to `H.square`. Its initializer stored 1 or 2 in `M.k`. At 0 the results were 1 and 2. Sharing the helper bypassed initialization. | Refuted at 0. |

- **Case 1 replay**: JBMC found a real difference at 0. The JVM gave 0 and 1 through
  `cents()`. Replay compared the stored field `Net{c=0}` on both sides and discarded that
  difference. Disabling the early exit removed the incorrect verification but left this second fault.
- **Controls**: All unchanged pairs verified. The separate changed controls for cases 3–5
  were refuted with sharing enabled. The recorded ordinary proofs used JBMC 6.11.0 for
  those three cases and named the helpers. Both callers were redirected to the generated class.
- **Scope**: A search of 15,814 loose records and 15,499 packed native records in the
  examples and verification results at `4177dc809f02` found no established impact on an
  accepted application result. Example 120 shares integer helpers with a JDK exception.
  Example 285 uses separate dependency paths. The relevant accepted setters in examples
  286 and 288 assign the named field directly. Four records could not be parsed.
  Records without branch evidence, private archives and held results remain outside this conclusion.
  A follow-up read of the 19 public jobs flagged in a search of 1,829 jobs with original
  outputs found no affected accepted result. Some routes were visible only in the originals.
  Jobs without surviving evidence remain unknown.
- **Evidence**: Collection at `0e98e2281945` applied the first exception trial's
  [index](../q126/index.json) and [bundle](../q126/evidence.tar.gz) at the repository root.
  The other 11 pairs are under `outputs/q126/` beside each receipt. Moving the first pair
  changed the result folder pinned by `jobs/audit.py verify` despite identical file bytes,
  so the original paths remain.
- The [repair batch](batches/q126-repair.json) ran on `9f8efd7c8378`. Its 24 receipts
  at `1374d043dd9c` cover 55 comparisons and 79 requests. **All five false claims
  were refuted in both trials**, also with the shortcuts disabled. At 0 the
  [returned price](java-shortcuts/records/price/price/index.json) replay now gives
  0 and 1 through `cents()`. The [setter](java-shortcuts/records/setter/setter/index.json)
  runs as written in the caller even though its fresh-account lemma still verifies.
  The [exception](java-shortcuts/records/bad/bad/index.json),
  [signed zero](java-shortcuts/records/inverse/inverse/index.json) and
  [initialization](java-shortcuts/records/init/init/index.json) cases share no helper.
- The checker reported 55 violations, verified only 13 controls and left 10 requests
  unverifiable. One request crashed. Of the 55 violations, 53 captured the intended
  difference. Of 33 neighboring programs, 23 had a refutation
  for the intended reason. The two additional reports for `ret-equals` and `ret-object`
  came from [the harness's separate class copies](findings.md#vf-217-the-java-checker-reports-differences-in-unchanged-methods).
  For `ret-equals` the native checker could not resolve the previous
  method on either [cache check](java-shortcuts/records/cache/ret-equals/index.json).
  Other refusals covered three setter contracts, two recursion limits, one unwinding
  limit and a missing JDK model.
- The [failed job](results/2026/12/27/20261227-134400-q126-repair-objects-15b269bf/result.json)
  recorded exit 101 for [an array of objects](results/2026/12/27/20261227-134400-q126-repair-objects-15b269bf/outputs/verification/java-shortcuts/records/objects/ret-array/index.json).
  The [unit test](java-shortcuts/README.md#arrays-of-references) reproduced the panic.
  After `9d02231f5648` it gets an explicit refusal. No job ran that correction.
- Rebuilding the checker changes the cache key. The native [price control](java-shortcuts/records/cache/price/index.json)
  bypassed the cache on both calls, verified the unchanged pair and refuted the change.
  Dynamic observations can cost a full comparison even when an interface field is
  always null. Conditional setters and recursive helpers can require more solver work.
  The [integer division](java-shortcuts/records/integer-helpers/shared-division/index.json)
  and [loop](java-shortcuts/records/integer-helpers/shared-loop/index.json) controls
  still shared their helpers. The division control covers the shape of example 120.
  The example itself was not timed again.
- **Needs**: Replay still discarded the [list counterexample](java-shortcuts/records/values/ret-list/index.json)
  at 0 because both results rendered as `SingletonList`. This left the comparison
  unverifiable. Check the equality the harness actually observes. The two standalone
  JVM observations compare lists within each build and cannot settle cross-version equality.
- **Closes when**: Neither a fresh nor a cached check verifies any of the five false claims,
  replay preserves the observed difference and the controls still hold. Record any refusal and its cost.

### VF-208: L1/66 landing · the proof now reaches the time limit

- **Importance**: 2
- **Status**: open
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-l1-468e2ac3`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-l1-468e2ac3/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: proof → open against [`20261225-023200-proof-03-buffers-law-l1-dc71c623`](../verification/results/2026/12/25/20261225-023200-proof-03-buffers-law-l1-dc71c623/result.json). The earlier proof took 8.30 s. The new run reached 300 s. All 131,248 JVM points passed. The [earlier trial](../llm-dlc/loops/proof-03-stateful-io-results.md#final-pass) reported at most 5 s on `5482ea1a9ffc` for this group, with no job receipt for the individual timing.
- **Needs**: The checker team should compare this side on `5482ea1a9ffc` and the merged source under the same limits. The earlier informal trial cannot isolate the cause.
- **Closes when**: The unchanged side has a measured disposition within the budget, or the remaining cost has a reviewed explanation.

### VF-155: two briefs set aside before the order fix can still come back swapped

- **Importance**: 4
- **Status**: open until the last of these old marks is gone. No brief is affected at the moment.
- **Raised**: 2026-12-24 by in-r in the review of the monitor fixes. INK repeated it with made-up entries.
- **Found**: a brief that is set aside remembers the briefs before and after it. Before the fix (`af107e432c44`) only the briefs still on the queue counted. If B and then C were set aside from A B C D, both remember A. The fix changes how new places are written, not the stored ones. Released in the order B, C, such a pair still ends up as A C B D.
- **Checked on 2026-12-24**: of the 20 briefs that are set aside, 15 are archived. The other five each remember a different brief before them, so they come back in the right order: `boot-u01-u05-archives`, `boot-v01-v10-organic`, `boot-u36-u40-loading-tests-rerun`, `proof-02-collections` and `proof-04-unicode-parsing`. Until the fix lands, the old code can still write such a pair.
- **Needs**: nothing to build. The stored places don't say which of the two stood first, once other briefs have moved. If two briefs remember the same one before them, release the one that stood further back first: C and then B gives A B C D. `brief_queue.py move` corrects a wrong order afterwards.
- **Closes when**: no brief is left that was set aside before the fix landed, apart from archived ones.

### VF-153: OpenAI's filter stopped a reviewer of our own storage code, and nobody noticed for eight hours

- **Importance**: 3
- **Status**: open only for the user: apply for OpenAI's Daybreak access, or decide against it (since 2026-12-24). The watch names such a stop by itself since 2026-12-25. No review is waiting on this.
- **Raised**: 2026-12-24 by the advisor (session `e61d882b…`), at the user's request.
- **Happened**: on 2026-12-23 at about 22:40 UTC the reviewer JET-R was stopped with "This content can't be shown" and a note about cybersecurity requests. It ran interactively on Codex (`gpt-6.3-astra` at `max`, thread `01a2a1e8-47dc-7211-b25b-7d055f08d9e1`), and had been reviewing the first phase of the faster write path for `itl` for about 30 minutes. On 2026-12-24, by about 16:12 UTC, the user asked the same session for a summary of its work, explaining that the library is their own and unpublished. That was refused as well.
- **What it was working on**: robustness of our own Rust journal code: power cuts, damaged files, and an interface that let a caller change a view without a record. No bytecode, Lean or outside project was involved, unlike the stops that [VF-061](#vf-061-openais-filter-stops-clustered-on-raw-bytecode-lean-work-precautions-for-more-lean-work) began with. **Possible cause, not tested**: reproducing one failure after another in a storage format may read like looking for weaknesses to exploit.
- **Effect**: phases 2 to 6 of that work (up to `d8067176704f`) got no review during the night. The notes on phase 1 were already saved in `~/.cache/in-the-loop/reports/jet-storage-review-2026-12-23.md`, so nothing written was lost.
- **Why it went unnoticed**: the advisor's watch only saw an idle window, which looks the same as a finished review. It was found at 06:41 UTC the next morning.
- **Decided by the user (2026-12-24)**: an Antigravity session reviews the remaining phases, and JET-R's window gets a new Codex session on the same model. This is the user's exception for this work. The rule in VF-061 still holds for agents: no retry, and no other model or client, on their own.
- **Needs**:
  - Done on 2026-12-25: the watch shows `FILTER-STOP` in place of idle, in any window of the user's usual tmux session, logs it once and keeps the window. It knows Codex's banner by its place at the left edge with nothing said below it, so a session that only talks about the banner isn't reported. The older search for the same words in the wrapper that calls it, `pairs_watch.sh`, did report one and is gone since the same day. Of the 176 windows kept since 2026-12-23 it picks this stop alone. The script and its test with made-up windows lie outside Git, in the advisor's folder (`agent_pairs.py`).
  - The stopped session is not resumed: its history is refused, as VF-061 saw on 2026-12-10.
  - The user applies for Daybreak access, since reviews like this one will come up again. They will likely do it in the days after 2026-12-24. This is theirs alone: no agent applies, and nothing waits for it.
- **Closes when**: the watch names such a stop by itself, and the user has applied for the access or decided against it.

### VF-152: an agent's own script without a memory limit took down its whole window and other sessions' work

- **Importance**: 2
- **Status**: open. A limit for each Python script that an agent starts itself is built. The user switched it on for one agent, INK, on 2026-12-25, and it works there. For whom else it is on, `python3 factory memory-limit` says.
- **Raised**: 2026-12-24 on `claude-vm` by the queue's watcher (session `6c5c7798…`). The user named the cause.
- **Happened**: at 04:09:32 UTC the kernel killed everything in the tmux window of the session AXE. The window's processes had reached 85 GB together, and the machine had 3 GB left.
- **Cause**: a script of the session's own, `gaps.py`, kept outside the repository. It runs the unit tests of the job rules in one process while it changes those rules, one small change after another, to see which changes no test notices. It set no limit for memory and none for time. It never wrote its result file, so it was stopped before its end. AXE's reviewer found the change that grows without end the same day: with the check for visited jobs removed, two jobs that supersede each other are listed again and again (`test_superseding_in_a_circle_ends` in [`test_scheduling.py`](../jobs/test_scheduling.py)). The rules themselves have that check and are not affected. The test now stops at the second round (`d3a95af1b0c3`, on the line since `0c5e0a1cb4ee`). With it, the reviewer's run of all 772 changes peaked at 51 MiB.
- **Effect**: the session was gone, with its uncommitted changes safe on disk. At the same moment the watcher lost three background watches. The job runner stopped one job of `proof-03-stateful-io` to free memory, and it passed when it ran again.
- **Why nothing stopped it earlier**: jobs, agent runs and the test runner have limits, and [the kill order](../llm-dlc/operating-notes.md#the-kill-order-when-memory-runs-out) decides who goes first between them. A script that an agent starts by hand in its window has none. `CLAUDE.md` asks for one only for a proof probe.
- **Partly fixed by**: `bb5c6392c343` and `3e8af70a69f9`. The repository's own command that changes code on purpose, `lib/tools/replay.py break`, had the same gap. Each of its processes now gets 2 GB at most, and with this very change none went above 600 MB. Scripts that agents write themselves still have no limit unless they set one.
- **Decided by the user**: 16 GiB for each script with all it starts, no swap, no time limit, no common ceiling, no rules about where a script lies. If the limit can't be set, the script runs without it and says so.
- **Built 2026-12-25 in round ink-8** ([switch and report](../factory/services/python_limit.py), [the part in the script's own start](../factory/services/python_limit_start.py)):
  - The agent changes nothing. When a listed agent starts Python, that process moves into a systemd scope of its own before the script begins. The agent, its window, the shared Codex service and jobs are never moved.
  - One switch replaces the two versions made for AXE. `factory pairs` already knows each agent's conversation, so there is no second list of identities. A moved window or a restarted client needs nothing. A new conversation has to be switched on again, and the report says so. The job runner, the commit writer's services and `single_run.py` are left alone.
  - **Which clients**: shown with stand-ins for Claude, Codex on the shared service and on its own, and Antigravity. On a real agent it is proven only for INK, a Claude agent. An Antigravity script in a sandbox can't get the limit. It runs without one, says so and is counted.
  - **Tried** with [stand-ins](../factory/services/rehearse_python_limit.py): 48 MiB under a limit of 32 MiB stopped that script only. The agent, its windows, a second script and the next command went on.
  - **Cost**: in the rehearsal the start of a script that gets the limit took 60 to 100 ms longer (median), and up to 150 ms longer at the 95th percentile on a busy machine. What such a script starts itself took about 1 ms longer.
- **Measured 2026-12-25 in round ink-9** ([script](../factory/services/python_limit_measure.py), [results page](../llm-dlc/loops/ink-9-python-limit-measurement-results.md)): how much memory an agent's scripts use, and how many start without the limit. An agent can only measure itself. Tried on 17 made-up scripts, it counted each in the right place. Then INK measured itself for an hour: 50 Python programs seen to start, all 50 with the limit, none stopped. The largest used 1.3 GiB with the files it read.
- **Repaired 2026-12-26** in [round ink-11](../llm-dlc/loops/ink-11-limit-and-stop-results.md#an-experiment-starts-for-an-agent-with-a-memory-limit): for an agent with the limit, [`experiment.py`](../lib/tools/experiment.py) refused to start, and with it `replay.py break` and `replay.py save` without a case name. It now leaves the limit's scope of 16 GiB, and no other, for its own of 1 GiB.
- **What it doesn't cover**: `python3 -I`, `-s` and `-S`, virtual environments, other Python versions and programs that aren't Python. Several scripts at once can still fill the machine. On the shared Codex service, a script that names another conversation in place of its own shell gets the limit if that other one is on the list.
- **Needs**: the user decides for which agents it is switched on next. No real script has been stopped at its limit yet, only stand-ins.
- **Closes when**: such a script is stopped by its own limit, and the other sessions don't notice.

### VF-151: a setup agent on Codex or Antigravity leaves no mark of the jobs it waits for

- **Importance**: 3
- **Status**: open, fixed on 2026-12-25. It waits for a real setup on Codex or Antigravity to show it.
- **Raised**: 2026-12-24 on `claude-vm` by the queue's watcher (session `6c5c7798…`), from the setups of `proof-01-arithmetic`, `proof-02-collections` and `proof-03-stateful-io`, the first ones on Antigravity.
- **Found**: `setup.py wait` writes down which batch the agent waits for, in `verification/.state/setup-waits/`. It does so only if `FEATURE_LOOP_RECORD_AS` and `FEATURE_LOOP_LEG` are set. The wrapper that starts Codex and Antigravity removes all `FEATURE_LOOP_` variables on purpose (`child_env`), so that a worker doesn't take its own commands for the run's. All three agents ran `setup.py wait`, and none of their workspaces has the file. Every earlier setup ran on Claude Code, which keeps the variables.
- **Effect**, once such a setup has stopped to wait for its jobs:
  - `single_run.py jobs RUN` waits for the whole queue and not for this batch. With jobs on hold, that can take for ever.
  - `single_run.py start RUN` doesn't notice that jobs are still out, and would continue the agent too early.
  - The list of upcoming work doesn't show what the setup waits for.
- **The fix**: while a setup run's loop is at work, [`single_run.py`](../factory/briefs/single_run.py) keeps a file in the agent's workspace that names the run and its leg (`verification/.state/setup-run.json`), and holds it locked. [`setup.py wait`](../jobs/setup.py) reads it there, on Claude Code too. A file whose lock is free is a finished or killed loop's and counts for nothing. The wrapper still removes the variables. A test runs a stand-in setup on each of the three clients. Without the fix it fails on Codex and Antigravity.
- **Needs**: the watcher to look at the next such setup once it has stopped with jobs out. Its workspace should hold `verification/.state/setup-waits/single-RUN.json`, and `single_run.py start RUN` should refuse until that batch has settled.
- **Closes when**: a setup on Antigravity or Codex stops with jobs out, and `single_run.py jobs RUN` returns when its own batch has settled.

### VF-150: a pin job that completes a shallow mirror writes a word the input lock refuses

- **Importance**: 3
- **Status**: open. The setups get past it by pinning again, so nothing is blocked. For whoever next changes [`jobs/setup.py`](../jobs/setup.py). Not while a setup is running.
- **Raised**: 2026-12-23 on `claude-vm` by the queue's watcher (session `6c5c7798…`), from the setups of `proof-02-collections` and `proof-03-stateful-io`.
- **Found**: when a mirror on this machine is shallow, the pin job fetches the rest and records `"how": "unshallowed"` (`jobs/setup.py`, and [`test_setup.py`](../jobs/test_setup.py) expects it). [The lock's schema](../jobs/schema/input-lock.schema.json) allows only `held`, `cloned` and `fetched` for a mirror. So the pin job passes, and then `setup.py lock` refuses its output.
- **Cost**: brief 03 needed two pin jobs and brief 02 three, each with a commit and a wait. The next pin passes, because the mirror is complete by then and counts as `held`. The lock then no longer says that this setup had fetched anything.
- **Needs**: `unshallowed` in the schema's list, with its meaning, and a test that takes such a pin through `setup.py lock`. Check whether the job format needs a new level for the added word.
- **Fixed by**: `da185afa0a32`, on the line since `9f631615978a` (2026-12-24). The setup of `proof-04-unicode-parsing` met it once more before that. No setup has pinned a shallow mirror with the new code yet.
- **Guard**: `python3 factory test escapes VF-150` checks the [first pin and its controls](../replays/setups/made-up-vf-150.json) and names the test with a local shallow mirror.
- **Closes when**: a setup with a shallow mirror gets its lock from its first pin job.

### VF-149: the speed of the shadow recorder has not been measured yet

- **Importance**: 4
- **Status**: open, deferred by the user on 2026-12-23, because the machine won't be quiet for now. For whoever continues the [shadow inbox lab](../engine/tools/inbox_lab/README.md).
- **Raised**: 2026-12-23 on `claude-vm` by the queue's watcher (session `6c5c7798…`), at the user's request.
- **Found**:
  - The lab landed as `f1fca15f3848`, behind the build option `inbox-lab`, which is off by default. Its tests pass, but there are no release timings yet: time per hook, bulk writes, the SQLite view and compression.
  - Its measurement job `20261223-210626-measure-the-opt-in-itl-shadow-writer-and-73ea08ffc781` was queued at `a58be4d57cce`, before the two later fixes. It never ran. Its file is removed from the line, so that the next runner doesn't start it beside other work.
  - A workspace that still stands on an earlier commit keeps the job in the queue until it takes in the line. On 2026-12-23 these were `write-foundation`, `phase-0` and `main2-storage-review`. If `python3 jobs/pipeline.py status` still lists it when a runner has to start, give it priority -1 and start the runner with `--min-priority 0`, which leaves it waiting. `pipeline.py prioritize` refuses a job whose file isn't on the line, so write its entry into `verification/priorities.json` yourself and commit it. Done on 2026-12-23 before the proof briefs started. An earlier runner had begun the job for about a minute and was stopped. It left no result.
- **Needs**: a quiet machine for about 4 minutes, with no brief, job or test run beside it (8 CPUs, 4 GB). Then queue the job again at the revision to measure, commit it and start the runner:

  ```sh
  JOB=20261223-210626-measure-the-opt-in-itl-shadow-writer-and-73ea08ffc781
  git show f1fca15f3848:verification/jobs/2026/12/23/$JOB.json > ~/.cache/in-the-loop/$JOB.json
  python3 jobs/pipeline.py submit --from-file ~/.cache/in-the-loop/$JOB.json --revision REV
  ```

- **Until then**: strict writes keep the lane locked while they sync. The author left it that way until these timings exist.
- **Closes when**: the job has passed on code that includes `f1fca15f3848`, and its timings are written down in the lab's guide.

### VF-147: the logs of Codex helper agents are not published

- **Importance**: 3
- **Status**: open, not urgent. The user decided on 2026-12-23: private for now, to be published later. The private copies are complete up to that day.
- **Raised**: 2026-12-23 on `claude-vm` by the queue advisor (session `e61d882b…`), at the user's request. Found by the session that worked on the slow log save (main:6).
- **Found**:
  - A commit saves the raw log of the session that makes it, and of no other. Until 2026-12-13 a commit saved every session of its checkout, and a Codex helper agent counted as a session. 893 of their logs have a record of their own in `llm-dlc/traces/`, and 621 of those are public. The commit path that went live that day (`6f3ea36adb`) ended this. From 14 December on no helper log was saved or published, 875 in all.
  - Everything else that was missing has the same cause: 14 main sessions that never made a commit, and 71 logs without the last minutes after their last commit. Two more main sessions are older than the archive.
  - On 2026-12-23 main:6's session copied 969 logs and 71 missing ends (1.21 GB) to the private archive and compared each with its local file by digest.
  - The statistics miss these helpers too, because they are computed from the manifests. The 843 helpers used about 2.9 billion tokens, roughly 15% of this project's Codex tokens since 14 December.
- **Where the logs are**: on `claude-vm` in `~/.local/share/in-the-loop/unpublished-codex-helper-logs/`. It has one folder for each main session, one file for each helper, and a README. The files are raw and unredacted. The private archive holds each as `transcripts/codex/FILE`, filed under the main session.
- **The tool outputs beside them**: Claude Code keeps long tool outputs in files of their own, and the log often lacks their text. 450 of them (92 MB) are in the private archive too, kept apart from the logs: `python3 llm-dlc/tools/artifacts.py list --kind tool-output`. They can probably be deleted. That decision is open and a person's. `artifacts.py withdraw --kind tool-output` would only hide them: no tool deletes stored bytes from the archive yet.
- **Until itl records every agent**: `python3 llm-dlc/tools/raw_logs_until_itl.py` says which logs have no complete private copy, and `save` saves them and adds new helper logs to the folder above. Nothing runs it by itself. Sessions that ran in a scratch folder are left out (the user's decision).
- **Take care**: several places use `subagent_files`, also through `transcripts_of` in [`sync.py`](../llm-dlc/tools/sync.py). Two matter most here. `seal_transcripts` puts the raw logs into the private archive. `sync_session` lists the redacted ones under `subagents` in the session's manifest, and a promotion publishes what the manifests list. A fix inside `subagent_files` would therefore also publish the redacted logs of Codex helpers, and count them in metrics and costs.
- **Needs**:
  - To publish them: read some of the redacted logs first, and measure what a save then costs. A helper's first entry names its main session (`session_id`), so its log can be listed under `subagents` in that session's manifest. 110 of the logs come from Codex's own "guardian" helper. Decide whether they are worth publishing.
  - When itl records every agent: itl needs a check of its own that says which logs have no complete copy. Then delete `raw_logs_until_itl.py`, its test and its lines in [the guide](../llm-dlc/README.md), and name it in [retired.md](../llm-dlc/retired.md).
- **Closes when**: the helper logs are published, or the user decides against it, and itl's own check has replaced the tool.

### VF-145: the old recording hooks stay until this repository has fully moved to `itl agents`

- **Importance**: 3
- **Status**: open, deferred on purpose. The user decided on 2026-12-23 to keep the old hooks until the migration is complete. For the owner of the `itl` command line ([`engine/`](../engine/README.md)).
- **Raised**: 2026-12-23 on `claude-vm` by the queue advisor (session `e61d882b…`), at the user's request. The plan for moving this repository to `itl agents` removed these hooks right after switching the new recording on. Read from the code at `ae8fc2104b8e`. No test was run.
- **Found**:
  - **What is meant.** The entries that call [`native_session.py`](../llm-dlc/tools/native_session.py): 13 in `.claude/settings.json`, 13 in `.codex/hooks.json` and the `itl-native` block with 6 in `.agents/hooks.json`. They act only in a session started through [the launcher](../llm-dlc/native-sessions.md), the only place that sets `ITL_EVENT_NATIVE`.
  - **Both can stay side by side.** The new hook does nothing when `ITL_EVENT_NATIVE` or `ITL_EVENT_INPUT` is set (`left_out` in [`hooks.rs`](../engine/cli/src/events/hooks.rs)). So a session from the launcher is recorded by the old hooks only, and one opened by its plain name by the new hook only.
  - **Codex is the exception to watch.** Its windows share one background process with the variables of the window that started it. If that was the launcher, the new hook also stays silent in windows opened later by the plain name.
  - **The launcher needs them.** Without these entries it still records that a client started and ended, but no prompts or tool calls.
  - **State on 2026-12-23**: the new recording is on here since 14:07Z, nobody uses the launcher since about 16:35Z, and Claude Code, Codex and agy were each seen recorded exactly once. One job and one queue run are still to be seen.
  - **Queue runs and the job runner switch the new hooks off** (`ITL_HOOKS=off` in `single_run.py` and `jobs/pipeline.py`). They need a recorder of their own before anything old goes, or they are unrecorded without a message.
- **Needs**:
  - Until then: leave the entries and the launcher in place. As the old hooks stay longer, their guide should say that they store most Claude Code results as `unknown` (point 3 of [VF-143](#vf-143-itl-agents-can-report-a-recording-that-has-stopped-and-lost-events-leave-no-mark)). It does since 2026-12-23.
  - Before the removal: the new recording is on here, and a check shows every session, command and job recorded exactly once, for Claude Code, Codex and agy. Nobody starts sessions through the launcher any more. The user confirms that the migration is complete.
  - The removal: take out the entries in all three files, together with the launcher and the test that requires them (`test_hook_matrix_is_guarded_and_does_not_bypass_existing_hooks`). Keep the hooks for commit and turn traces (`sync.py hook` and `hook-commit`) and agy's safety hook (`agy_guard.py`). [`evidence_coverage.py`](../llm-dlc/tools/evidence_coverage.py) and [`evidence_match.py`](../llm-dlc/tools/evidence_match.py) read the events already recorded through the same module, so that reader stays or gets a replacement.
- **Closes when**: the user has confirmed the migration, no hook file calls `native_session.py` any more, the trace and safety hooks still run, and a new session of each client is recorded exactly once.

### VF-140: setup agents work around tests that need the network, where stopping early and asking would be simpler

- **Importance**: 3
- **Status**: open. For the owner of the setup instructions ([`/run-setup`](../.claude/skills/run-setup/SKILL.md), the watcher's [`setup.md`](../.claude/skills/orchestrate-run/setup.md)). The user asked for it to be recorded (2026-12-22). Built on 2026-12-23 (`1163e09b491d`), and the rule in both pages completed on 2026-12-25. Left is one real case.
- **Raised**: 2026-12-22 on `claude-vm` by the watcher (session `6c5c7798…`), from the early setup of `boot-v01-v10-organic` (run `prep-boot-v01-v10-organic-7e07bfde013f`, Claude Opus 5.6).
- **The user's point**: when network access would probably solve the problem, an agent should not spend much on getting round it. A person or the watcher can supply the access later, before the brief runs, or requeue the case.
- **Found**:
  - **V03 (spring-boot #53003).** Resolution `20261222-145135-resolve-e274a021e3c4-v03-build-the-jars` failed at the fix and at the parent.
    - One of the 18 tests in `PropertiesMongoConnectionDetailsTests` was the cause. `protocolCanBeConfigured()` parses a `mongodb+srv` address, the driver makes a DNS query, and the job has no network. The pull request did not touch that test.
    - The agent's way round was to name the other 17 methods one by one and resubmit. It was cheap here, about three minutes of its time and a second resolution job. The brief's V03 claims do not depend on the missing test.
  - **U16 and U18 cost more.** Their tests download libraries while they run. The setup went through a withheld task, a replacement task and a pin correction, and ended with jars alone ([VF-135](#vf-135-tests-that-download-their-own-dependencies-at-run-time-cannot-be-made-ready-so-their-cases-fall-back-to-jars-alone)).
  - **The instructions do not single this out.** `/run-setup` allows two retries on any stuck case, whatever the cause. It has no outcome for "this needs the network while the test runs", and names nobody to ask for it.
  - **The cause is hard to see.** V03's receipt and collected log say only "There were failing tests". They name neither the test nor the DNS error, so each agent has to dig for it.
- **Built**:
  1. The setup step itself sets a test aside if it lacks a network at both revisions and the landing didn't change it. The agent no longer names tests by hand. That is the one fallback. If the landing changed the test, or no other test is left, the case is withheld as `needs-network`. [`/run-setup`](../.claude/skills/run-setup/SKILL.md) then allows no retry: the agent records it as waiting for the user and goes on with the other cases.
  2. The watcher puts such a case to the user before the brief starts, with the test and what it lacks ([`setup.md`](../.claude/skills/orchestrate-run/setup.md)).
  3. A withheld receipt names up to three of the tests. For `needs-network` it says what each lacked, with the host if the test's report gives one. For ordinary failures it gives the last exception of each.
- **Seen in a real setup**: V03 ran again on 2026-12-24 (receipt `268fd9819b3a`). `protocolCanBeConfigured()` was set aside, the other 58 test runs passed, and it took one resolution and no way round. The receipt says that the test "needs a network". It doesn't name the host.
- **Not seen yet**: a case withheld as `needs-network`. No receipt had that outcome on 2026-12-25.
- **Decided (the user, 2026-12-23, confirmed 2026-12-25)**: a test run with the network on never counts as evidence. The other answers offered were a labelled extra beside the offline evidence, and a run that counts with the user's approval. [`jobs/README.md`](../jobs/README.md#tests-that-need-a-network) and `setup.md` say so.
- **Closes when**: a later setup has a case withheld as `needs-network`, stops after that one fallback, reports the test and what it lacks, and leaves the choice to the user.

### VF-127: the concurrency proof library closed after round 8 at the user's word; its open gates wait for the efficiency fixes, and this is what resuming needs

- **Importance**: 3
- **Status**: open, parked. The user confirmed it on 2026-12-24: the open gates stay parked and are not given up. What it once needed first is gone or done: rounds were removed on 2026-12-22, transfer-10 has run, and later work showed that a shared schedule explorer serves other projects without the qualifier modules made for Jackson. What is left is the list of open gates (item 4 under *Found*).
- **Raised**: 2026-12-07 on `claude-vm`, by the advisor session at the user's word. [`in-the-loop-concurrency-proof-library-brief.md`](../llm-dlc/loops/in-the-loop-concurrency-proof-library-brief.md) ran from 2026-12-05 13:28Z to 2026-12-07 15:15Z: eight rounds, on Codex Astra max (parent session `c3caedf3`). From round 4, each case was a compacted fork of the parent. The parent's own work cost $364 over 27 turns. Each Jackson case of rounds 4–8 cost $18–34 (generate, setup and domain). A round took about 2.5–3 hours of wall-clock time, of which the proof jobs took minutes. Its results page: [`in-the-loop-concurrency-proof-library-brief-results.md`](../llm-dlc/loops/in-the-loop-concurrency-proof-library-brief-results.md).
- **Found**:
  1. **Why it stopped.** The user judged the per-round overhead inefficient (2026-12-07): about 12 minutes to write a case's brief, about 13 minutes of log adoption in a fresh workspace, setup, about 45 minutes of the fork's own work, and about an hour of the parent's leg, including a re-audit summary. Each round asked one narrow question. The user allowed at most one more round, recorded in the brief's Stopping point. The parent judged the work done after round 8 and wrote the results page and the short library reference.
  2. **What it established.** On repaired Jackson Core #1825 (`c89e614a44f9`), each successful non-null public link authorizes at most one typed callback entry on its pool with the original recycler, across arbitrary overlapping calls by two actors. Every completed wave of one link and two releases delivers it exactly once. Both results remove the operation-count bound, under sequential consistency with an exact returning leaf. The independent reconstruction re-derived 189,376 labelled edges, and the byte replay matched 1,136 retained transitions and rejected three altered inputs. Commissioning reproduced all 14 original verdicts of examples 342–344.
  3. **What it added to the product.** From rounds 1–3, the reusable core:
     - bounded schedule exploration whose receipts check every enabled actor, with independent replay (`examples/tools/targets/monitor_*`, `schedule_reduction`, `interval_cover`);
     - `VarHandle` reference-array atomics in the verifier (`lib/src/bmc/reference_handles.rs`, example 650);
     - two-actor field-publication and memory-order checks, with the plain-field refusal (example 651);
     - the caller's JDK resolved from its verified readiness inputs.

     From rounds 4–8, the composition of a proof outward: from the exchange (`frame_transfer`), through a saved receiver and a compiler bridge (`callback_entry`), to public method entry (`exchange_entry`). Each new claim shape added its own qualifier module (`project_frame_transfer`, `project_callback_entry`, `project_exchange_entry`). Those have only run on Jackson.
  4. **What stays open** (from the results page's stopping table, where each row also says what resuming needs):
     - the paired Jackson result: no independently qualified parent witness for the identical property and endpoints, and Q10, Q11 and Q12 open on both pins;
     - Jackson's Java-wide memory-order claim, which needs the array access modes and conflicting accesses bound under the Java memory model;
     - exceptional or reentrant callbacks, more actors or writers, and driver startup, which first needs the platform constructor (example 391's pre-start claims, `Thread.<init>`);
     - the three-worker duty mask (example 402);
     - the whole driver's denominator;
     - the upstream transfer: Kafka #24425's Java callback correspondence and Reactor #3707's field operation, both held under VF-061 after safety-filter stops. Their dispositions are sealed.
  5. **A maintainer question** (RC-53d7a4ff54): an already-owned recycler passed `null` raises `IllegalStateException` on the parent and `NullPointerException` on the repair, and both keep the incumbent owner. It is for the user to raise upstream if they choose; agents only prepare it.
- **Needs**: the user picks what a new brief takes first, or retires the gates. The candidates are the paired Jackson witness, the Java memory model for Jackson, and the platform constructor, which the three claims of [VF-056](#vf-056-three-ordinary-monitor-claims-stop-at-the-platform-thread-constructor-left-by-jbmc-java-semantics-gap) need as well. The Kafka and Reactor transfers stay held under VF-061. An ordinary brief is enough: start with the schedule explorer (`lib/README.md`, *Choosing a claim*).
- **Tracked in**: the results page above; `llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/`; VF-061 for the held transfers; the product backlog (#26 and the next-leg note).
- **Closes when**: the user resumes the open gates with a new brief, or decides to retire them.

### VF-121: order concurrent changes to delegation, run control and job admission

<a id="vf-121-every-change-to-shared-state-should-be-queued-recorded-and-serialised-source-grants-person-commands-and-the-trace-trailer-still-are-not"></a>

- **Importance**: 2
- **Status**: narrowed on 2026-12-25 to the remaining ordering and recovery gaps in the audit below. The three original cases have fixes. The commit writer settled case 3 and the race in case 2. The decision commands release their lock before committing (`c23ff9b2d7d3`, after `allow rekey` waited on itself for nine minutes). For case 1, [source decisions](../jobs/README.md#public-history-of-source-decisions) now go through the writer (`70b750ee21b1`).
- **Raised**: 2026-12-05 by the user, after their terminal commands crossed with incoming work. Written up by the advisor session from the watcher's account and the jj operation log.
- **The principle** (the user, 2026-12-05): "We should queue everything vigilantly given the pace at which we are moving." Every command that changes shared state should:
  - record the change on the line as a small change of its own, or as a queued operation;
  - take its turn with every other writer;
  - never leave the shared working copy dirty, and never rewrite another writer's commits that are not yet pushed.

  Since `in-the-loop-proof-workflow-operations` (VF-116), the brief queue's own commands (`add`, `move`, `remove`, `set`, `defaults`) work this way: each commits its own log line. The three cases below describe the earlier behaviour. As the user said of the queue lock on 2026-12-04, blocking is bad: the answer is to queue and serialise, not to refuse.
- **Found**, three cases on 2026-12-05:
  1. **A source grant is never recorded on the line.** `pipeline.py sources allow` and `sources replace` write the grant, with its `--reason`, only to a file beside the machine's runner settings (`fetch_grants_file()` in `jobs/pipeline.py`). Nothing is committed or logged. The five sources the user allowed on 2026-12-05 (`repo.gradle.org/gradle/`, `dl.google.com/dl/`, `releases.usethesource.io/maven/`, `storage.googleapis.com/r8-releases/`, `github.com/aeron-io/`) exist on this machine only. A reader of the repository, another machine or a promotion cannot see who allowed what, when or why, and there is no history to undo from. To the user it looked like work left uncommitted. *Still so on 2026-12-13: the user's two grants that day (`services.gradle.org/distributions-snapshots/`, `ajax.googleapis.com/ajax/`) are likewise in the machine's grants file only, and VF-104 and VF-105 were brought up to date by hand.*
  2. **A person's self-committing commands raced the watcher in the shared working copy.** The user ran `sync.py allow rekey` and `allow approve` in the default checkout while the watcher's queue commands were committing there. At 13:37:55–13:38:02 jj reconciled divergent operations, and the approval commit (`oxwwtvvt`) came out in two copies, which differed only in a session's trace manifest. The watcher found the extra copy (`3167e59f`) and abandoned it by hand. Not every jj writer in a workspace takes its turn with the others.
  3. **One workspace's commit rewrote the line's unpushed commits while a checkpoint pushed them.** At 13:42:20 a `sync.py commit` in `advisor-notes` added its `LLM-Trace` trailer to three line commits not yet on `origin`: `oxwwtvvt` (the approval), `qrxzspwq` (CLAUDE.md, VF-115 item 8) and `lvszlwut` (job results). At the same moment the watcher's checkpoint pushed them as they were (`dd8419a7`). Each ended up in two copies, and the advisor's working copy went stale. The watcher rebased onto `develop`, abandoned three duplicates and settled a manifest conflict by hand. The workaround until this is fixed: base side-workspace work on `origin/develop` right before committing, or ask the watcher to hold checkpoints.
- **Source decisions**. Only a person at a terminal can save a grant or replacement. The machine file holds the permission and a pending copy of the approved public entry. The writer commits one file per batch after the lock is free. A retry checks the bytes on the line before clearing that entry. Earlier grants need the person's review and omit private reasons. [Tests](../jobs/test_source_grants.py) use throwaway settings, a stand-in writer and unrelated working changes. No machine grants were imported during development.
- **Read-only audit, 2026-12-25**. The [action inventory](../factory/actions.md) covers the wider set. These are the commands the original finding left unchecked. The audit followed their code, without invoking them.

| Command | What survives | How it takes its turn and what remains |
|---|---|---|
| [`sync.py delegate`](../llm-dlc/tools/delegation.py) | Private grants and a signed decision log. Approvals normally commit the allow list. Withholding saves the manifest and a publication record. Masking updates local redactions. | [`locked`](../factory/older/sync.py) serialises each checkout. Appends take a separate log lock. Grant changes share a machine lock across checkouts. After confirmation, `on` rechecks the grant and requesting client before writing. |
| [`single_run.py start`](../factory/briefs/writer_runs.py) | With the writer, a launch command, its generation and receipts in the ledger, plus the run record. | Registration checks the generation under the writer lock. Launch takes a per-run lock. Without the writer, the loop lock guards the running controller only, after start preparation. |
| [`single_run.py unhang`](../factory/briefs/single_run.py) | The run's private `unhang.jsonl` names each wait before its signal, and how it went after it. | Two callers can still select and signal the same wait. |
| [`pipeline.py resolve`](../jobs/pipeline.py) | A resolution job and its operation. The [keeper](../factory/briefs/queue_keeping.py) journals the request and checks the writer receipt against the exact files. | The keeper takes the default workspace lock. Two direct calls can stage duplicate drafts for the same unanswered request. The user accepted this possibility on 2026-12-25. |
| [`pipeline.py admit`](../jobs/pipeline.py) | Removes the shared drain mark and nudges the runner. Neither preserves a history of admissions. | `drain` and `admit` now lock the same file beside the mark across workspaces. A replacement detected during the read stops removal. [Tests](../jobs/test_disk_admission.py) cover the lock and a competing replacement with the same timestamp. |
| [`artifacts.py withdraw`](../llm-dlc/tools/artifacts.py) | The private archive records each withdrawal and event. Its uploader publishes the marks later. | A person confirms the selection. A SQLite write transaction rechecks state, records the change and invalidates unused leases. Repeated withdrawal is harmless. No repository write is needed. |

- **Remaining work**. The finding stays open. Check competing starts where the writer is absent. Order competing requests to end the same wait. Decide how to handle admission history. The [round results](../llm-dlc/loops/job-queue-set-3-results.md) cover the decisions on direct resolution and delegation. Keep private state private. Cover each outstanding fix with a competing caller and an interrupted retry before closing this remainder.

### VF-070: what stops or slows an unattended setup phase: a register from the organic PR queue of 2026-11-25 and 26

- **Importance**: 3
- **Status**: open, a register to address later (the user, 2026-11-26). Each item says what happened, what it cost and a direction for a fix; none is chosen yet. Items with a finding of their own point to it.
- **Update 2026-12-13** Brief 19 strengthens items 11 and 12. Tests are counted once across steps and allowed parent failures cannot mask missing fix tests. A single offline round records all three missing vouchers in the [door fixture](../jobs/test_door.py). VF-076 now has real mid-proof evidence. Other items and the decisions on 8–10 stay open.
- **Raised**: 2026-11-26, by the watcher, from the advisor's draft, at the user's request. Facts from the watcher's product notes (`~/code/scripts/analysis/watcher-notes/organic-product-notes-2026-11-25.md`).
- **Found**: the queue ran setup phases (Claude Opus 5.5, `single_run.py setup`) for the generated briefs of entries 7 and 15 to 19 (L01-L20, M01-M10, N01-N05, Spring O01-O20, Spring P01-P30). Each was unattended between the watcher's verdicts, and most were held up at least once by one of these.

#### Blockers: the run stopped until a person acted

1. **A self-matching wait loop**, `until ! pgrep -f 'PATTERN'`, whose own command line matches PATTERN, so it never ends. Five occurrences:
   - L setup;
   - M setup, 36 min (21:04 to 21:40), ended outside the watcher's session after the classifier refused the watcher's kill;
   - the advisor's monitor;
   - O setup, on `case_job.sh O..`, 46 min;
   - P setup, on `review show`, not blocking; it timed out.

   **See VF-069.** The operating-notes rule ("Waiting for a command to finish") exists, but was not followed. Since 2026-11-26 the user lets the watcher kill such a loop by PID, within limits.
2. **A leftover daemon kept the run's systemd scope alive.**
   - After Spring P's first setup leg ended (04:15 UTC, 2026-11-26), the setup's private GnuPG keyring left `dirmngr --homedir ~/.cache/in-the-loop/spring-pr-links-p01-p30/gnupg --daemon` (pid 1993751) in `feature-loop-single-spring-framework-pr-links-p01-p30-brief-setup.scope`. The agent had stopped `gpg-agent` but not `dirmngr`.
   - `single_run.py start` refuses while that scope is active, and the restart at 04:35 ended at once with status 1. The classifier refused the watcher's `systemctl --user stop`, and the delegation covers only wait loops.
   - The queue stood idle for **about 7 h 50 min** (04:35 to ~12:23), until the user stopped the scope.
   - **Direction:**
     - the loop ends its scope when a leg ends (`systemctl --user stop`, or `KillMode=` on the scope);
     - or `single_run.py start` stops a scope that holds only known helper daemons (`dirmngr`, `gpg-agent`, `keyboxd`);
     - and the setup template has agents run `gpgconf --homedir DIR --kill all` when they finish with a private keyring.
3. **Build inputs that exist in no public repository**, so a historical build can't be configured.
   - **Affected cases:** Spring O11 and O14, and Spring P's seven 5.x cases (P05, P09, P11, P16, P18, P19, P23).
   - **What they need:**
     - `propdeps-plugin` 0.0.8 or 0.0.9.RELEASE;
     - `docbook-reference-plugin` 0.3.1;
     - dokka `integration` 0.9.15;
     - `spring-asciidoctor-extensions` 0.1.3.RELEASE;
     - `gradle-enterprise-conventions` 0.0.2;
     - Kotlin 1.4-M2 or other Bintray artifacts.

     These were served only by `repo.spring.io`'s private repositories (now 401) or by Bintray (closed in 2021). L15's Gradle `grolifant` 0.16.1 was found on a JCenter mirror with the pinned hash.
   - **How the cases went:** each case asked the user for a decision: credentials (unrealistic) or released jars.
     - Spring O's domain run settled it itself (60/63 claims decided): it compiled the pins' exact changed sources against released dependencies, labelled separately.
     - For Spring P the user decided on 2026-11-26: "Stuff that cannot be built should be verified against pinned JARS like Spring 0." The setup then built each 5.x pin's changed files into a slice against a pinned release. All seven cases behave as their PRs say: the fix's tests pass on the fix slice and fail on the parent slice, and fail the same way on the plain release. The slices' class digests repeat over two runs.
   - **Direction:** make the user's P decision the standing policy of the setup and domain templates. When a historical build can't be configured from public sources, use (a) a byte-identical artifact from a public mirror with the pinned hash, or else (b) the pin's exact changed sources compiled against the nearest pinned release, labelled as such. It is then decided once, not once per case.

#### Slowdowns: the run went on, but slower or noisier

4. **Commits took 5 to 15 minutes.** A sync cache shared between workspaces made every session re-sync on every other commit. **Fixed** by srqoyurr (merged 2026-11-25, develop 661006fa): commits and lands now take about 80 to 140 s. The item stays here only as the reason agents backgrounded commits, which is what set up item 1's waits.
5. **Allow-list churn from the runs' own names.**
   - **What was flagged:** setup and domain agents spent turns proposing false positives found in their own logs:
     - "long token" for artifact file names they created themselves (`L05-junit-framework-…jar`, 10 at once);
     - "public IP" for version strings (Liberica `17.0.21.1`, four-part Jackson versions), an RFC section number and long Java classpaths.
   - **Where it stands:** each proposal waits for the user's `allow approve`, since delegation is off. About 29 are pending, and 29 more sit uncommitted in the P setup's workspace.
   - **Direction:**
     - the redaction rules recognise dotted version strings in a version context;
     - they treat file names under the run's own cache folder as non-secrets;
     - or setup agents name their artifacts so they don't trip the long-token rule.
6. **`sync.py review show` takes over 200 s a finding**, and setup agents look at each warning masked before proposing it. That wait is also what item 1's P occurrence waited on. **Direction:** profile it as was done for commits; a batch `review show ID ...` would also help.
7. **Job results land on another head.** The pipeline collects a setup's jobs on the default line, not in the run's workspace.
   - Agents then read them "from the head where it recorded them" (P's 24 results: `933de3d18d34`).
   - One agent (M) waited for a commit instead.
   - **Direction:** `single_run.py jobs` (or the setup template) tells the agent where its collected results are, or the watcher moves the run's workspace onto the line before continuing it.

#### Inputs that limit evidence: recorded, not blocking

8. **Expired snapshot dependencies.**
   - Jackson's pinned `3.2.0-SNAPSHOT` parent is gone from the snapshot repository, so it was rebuilt from nearby upstream commits.
   - Reactor's `2020.0.0-SNAPSHOT` survives only as a later build.

   These are recorded per case, and need no fix beyond the label.
9. **Signature checks that can't be completed.**
   - Spring's signing key `9A2C7A98E457C53D` comes back from keyservers without user IDs and can't be imported, so the 5.x release jars' signatures are unchecked; their SHA-1 hashes match.
   - RxJava 2.1.14 and 2.1.15's key is revoked as compromised.
   - Solr 9.8.0 is signed by an expired key.

   These are recorded per case.
10. **Disk taken by setup caches.**
    - `~/.cache/in-the-loop/spring-pr-links-o01-o20` took 17 to 24 GB, and `…-p01-p30` 29 GB before its agent cut it to 25 GB.
    - The cache folder was 125 GB on 2026-11-26.
    - Nothing prunes a setup's build outputs once its brief is verified, and examples' replays may still read from them.
    - **Direction:** a per-batch prune step after the domain run lands, which keeps what the replays reference (grep the repository for the path first).

#### Added 2026-11-26 from the R01-R50 setup

11. **A setup job that passed without running a test.**
    - `20261126-172339-setup-build-junit-at-both-pins-of-5839-a` (R49 and R50) reported `passed`, 8 of 8 steps.
    - R50's three offline builds had stopped at the Groovy test compile, because 13 Groovy 4.0.26 modules that Gradle fetches only at compile time were not in the cache.
    - The agent's `junit_job.sh` exited 0 whatever the build did, and the job's expectations did not check that tests ran. The Calcite job's script had the same shape.
    - The setup agent caught it by reading the logs, fixed the resolution and the script, and queued a rerun (`20261126-180537-setup-rerun-junit-4466-r50-at-both-pins`).
    - **Direction:**
      - the setup template and `pipeline.py submit` require each build step to state a test count it must exceed, and a job whose steps ran no tests is not `passed`;
      - or the pipeline flags a passed step whose log has no test summary.
12. **Setup builds run inline, not as jobs.**
    - The R01-R50 setup's subagents ran most of the 48 builds and their upstream tests inside the loop's scope: 26 by 17:2x, with nothing submitted between 16:14 and 17:23, and the scope at 10.1 GB under one shared cap. Only the three largest went to the pipeline.
    - This is against `CLAUDE.md`'s rule (anything over a minute or 1 GB is a job) and the setup template. Nothing ran out of memory, and the setup was the fastest yet (about 2 min a case).
    - Observed by the advisor.
    - **Direction:**
      - the rule is enforced, not only stated (a memory or time guard on a fork's builds that points to `pipeline.py submit`);
      - or the user decides that a setup's builds may run inline within its cap, which would make this the standing practice.

- **Needs**: the user, to choose a direction for each item, or dismiss it.
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): two of its items have a mechanism now, shown on fixtures and on no setup phase yet. Item 11 (a job that passed with builds stopped at a test compile): a step of a second-format job that says it runs tests (`promises.tests`) is held to evidence of them, from JUnit XML reports or the log's summary lines, and a step that exited 0 and shows none is `failed` (`jobs/evidence.py`, `jobs/test_formats.py`). Item 12 (offline misses outside a case's own modules): a readiness operation is resolved by running the task itself offline until it runs through (VF-076). The status is unchanged.
- **Update 2026-11-28, later** (the same run's fourth cycle): items 11 and 12 were replayed on the S batch itself ([results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md#the-s-batchs-first-setup-as-a-control)). Eight of its cases (S01, S02, S08, S11, S15, S25, S42, S46) were submitted as one manifest from the cache as the setup's first resolution pass left it, each job needing its builds and landed tests ready at both pins. All eight came ready by one request each, in 1 to 13 offline rounds, with what the second pass had fetched served from a folder; six jobs then passed every step with no network and an empty home, S11 and S46 failed on the transplant alone as they did on 2026-11-27, and no job failed for want of an input (job `20261128-023835-replay-eight-of-the-s-batch-s-first-setu`, 11 of 11 checks, 51m32s). A receipt at the level `tests-run` is now withheld when the offline run shows no test that executed (item 11's fault, at the readiness too). What it cost: two thirds of the batch's time went into rounds that failed, each a Gradle start, so it is no faster than the second pass an agent wrote by hand; it needs no agent to find the gap. The status is unchanged: no setup phase has used it.
- **Update 2026-11-28, the setup-as-a-tool run** ([results](../llm-dlc/loops/in-the-loop-setup-as-a-tool-brief-results.md)): the recipe the setup agents repeated is a tool now, and the agent's part is the judgment calls. A setup is one request and jobs ([`/run-setup`](../.claude/skills/run-setup/SKILL.md), [`jobs/setup.py`](../jobs/setup.py)): a pin job and an input lock, one readiness operation and one job a task, and a setup record in five fixed sections. What that does for the items here:
  - **Item 2** (a leftover daemon kept the scope alive): signatures are checked with `gpgv` and `ssh-keygen` on a keyring made of the batch's own keys, so no `gpg-agent` or `dirmngr` is started; and every sandboxed step has a process namespace, so whatever a step starts ends with it. A daemon an agent starts in its own shell is still the loop's to end: the direction for the scope itself is not taken.
  - **Item 11** (a job that passed with no test): a task at the level `tests-run` is withheld unless its offline run shows tests that executed, and the setup record carries the count (955 tests across the sample's thirteen offline runs).
  - **Item 12** (offline misses outside a case's own modules, 41 of 49 first jobs): a task's build resolves at a repository door in one fetch run and is proved by one offline run. On a sample of the same batch (fourteen case setups, job `20261128-193627-the-acceptance-sample-of-setup-as-a-tool`, 22 of 22 checks, 58 minutes) thirteen were ready after one fetch run and one offline run each, from this machine's own mirrors and with nothing asked outside it, and no case's job failed for want of an input: nine passed and four failed on the transplant alone. The eight cases measured by rounds took 16 runs of their task where rounds took 60 (two starts of Gradle a run, in both), and 2,602 s in the build tool where rounds took 6,861 s; the two jobs ran under different quotas, so the seconds compare only roughly. The fourteenth (S16, from released inputs) is withheld with the files that differ.
  - **Inline builds by the setup agent** (item 12's other half, VF-072): the template and the watcher's page forbid them, the skill is where that work goes, and the job's own step (`setup.py pin --run`) refuses outside a job. No setup phase with an agent has run on the skill yet: the sample's gate played the agent's part from the 2026-11-27 task table.
  - **The whole batch** (the acceptance result; the fourteen above are a sample of it): the 47 offline cases as one request, from their pins and this machine's mirror (job `20261128-213300-the-s-batch-set-up-as-a-tool-its-47-offl`, and `20261128-233800-three-s-cases-the-whole-batch-run-left-w` for three cases the gate's own stand-ins had failed). 46 came ready after one fetch run and one offline run each; their jobs ended as each one's last job of 2026-11-27 did (43 passed, 3 failed on the transplant alone), where 40 of the 47 first jobs had failed in a step that builds or tests that day; 3,468 tests executed in the offline runs of the first 43. Two things it found about the setup of 2026-11-27 itself: **S19 passed only because its job had the network** (its smoke test asks `api.login.yahoo.com` for an OAuth2 issuer; the table marks it offline, and it is withheld in the sandbox), and **S20's parent step passed with no test run** (its landed tests are methods the fix added, which no source of the parent has: item 11 again). Marking S19 online, and what its verdict rests on, are for a person.
  - **Not shown:** what an agent's setup of the batch costs beside the five hours of 2026-11-27 (the gate replays that day's task table: one job of 2 h 41 min at three builds at a time, with no agent and every file already on the machine). Nor a setup that asks a repository outside the machine on purpose ([the follow-up brief](../llm-dlc/loops/in-the-loop-door-online-follow-up-brief.md)).
  - The status is unchanged: the items the user is to choose on are as they were.
- **Closes when**: items 2, 3, 5 to 7, 11 and 12 have fixes or are dismissed by the user. Item 1 closes with VF-069, and item 4 is already fixed. Items 8 to 10 close with a recorded decision.

### VF-065: real-world bugs the runs found in other projects, to confirm and report

- **Importance**: 3
**Reading this history.** A citation records an investigation. Open the [generated candidate index](review-candidates.md) for the latest recorded decisions and the [confirmation procedure](../llm-dlc/finding-confirmation.md) for how to interpret them. Preserve each observation and its original scope when later evidence changes the conclusion. The [December reconciliation](experiments/finding-confirmation/README.md) is a preview.


- **Status**: open: a register. The user asked on 2026-11-24 for every real-world bug a run finds in another project, a defect in released or merged upstream code shown by a replayed JVM witness, to be kept here until it is followed up. An entry is done when it has been confirmed and either reported upstream by the user or dismissed with a reason. The finding closes when every entry is done. **Open on 2026-12-25:** 19 things, each marked **Open** with the ID under which `python3 factory upstream show ID` has its report, and the JBMC reports under [Candidates to sort](#candidates-to-sort). A settled one only says how it ended. Its full text is in this file at `471939673256`. Nothing new is added here: a result is [judged in its case or noted beside it](../llm-dlc/finding-confirmation.md).
- **Raised**: 2026-11-24 by the watcher, at the user's request (relayed by the advisor), after the queued run `organic-pr-20-additional-cases` (Astra 6.2 at max effort, session `c3caedf3`).
- **Nothing outward-facing from an agent**: an agent prepares a report and its reproduction. The user files it, or decides not to.

#### For the user: questions and possible reports

What the maintainers of another project could be asked or told, collected for the user to go through (asked for on 2026-12-23).
The open ones stand first, then the settled ones. What was noted at first stays as it was, also where the check it asks for has been made since.
Only the user contacts maintainers. A row goes once the user has filed or dismissed it, with the decision recorded.

| Item | What to raise | State, and what was noted at first | Evidence |
|---|---|---|---|
| **U17.8** [#52826](https://github.com/spring-projects/spring-boot/pull/52826) `RC-096bb4d998` | Listing JUL loggers throws `NullPointerException` once after a logger was garbage collected. Introduced by this change ([entry 38](#entries)). | **Open,** ready to file as `RC-096bb4d998`, a report. Checked since then: it still happens in 4.2.1. Noted at first: **Report.** First run the reproduction on a released version. By reading, 4.0.11, 4.1.4 and 4.2.1 have the same code. | [notes](projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/evidence-notes.md) |
| **V10.8** [#52871](https://github.com/spring-projects/spring-boot/pull/52871) `RC-576af1b270` | An application marked its resource handler customizer `@Primary` and adds a resolver of its own. With the resource chain switched on, that resolver is now dropped without a message. Introduced by this change, which is planned for 4.2.1. | **Open,** ready to file as `RC-576af1b270`, a question. Checked since then: it still happens in 4.2.1. Noted at first: **Question,** the strongest of them. The other reading: the chain belongs to Boot once the property is on. 4.2.1 was not run. | [results](../llm-dlc/loops/boot-v09-v10-liquibase-mvc-results.md) |
| **V04.8** [#53001](https://github.com/spring-projects/spring-boot/pull/53001) | If a property’s instance getter reads a static field, the configuration metadata loses its description and default value. The property still binds. Introduced by this change. | **Open,** ready to file as `NT-78280ad51b`, a report. Checked since then: it still happens in 4.2.1. Noted at first: **Report or question** of low weight. A text search found no such case in Boot’s own classes. | [results](../llm-dlc/loops/boot-v03-v04-mongodb-lombok-results.md) |
| **V05** [#52994](https://github.com/spring-projects/spring-boot/pull/52994) | The new Checkstyle rule against `new T[]` in a declaration is escaped twice in the XML, so it misses `new Class<?>[]`. | **Open,** ready to file as `NT-76fa2b2857`, a report, with steps that show it on the expression itself. Checkstyle was not run. Noted at first: **Report** of low weight. Only read so far. First run Checkstyle 10.12.4 with the landed file on one such line. | [results](../llm-dlc/loops/boot-v05-v06-servlet-tomcat-results.md) |
| **U49, outside the rows** | `spring.task.execution.pool.keep-alive` under one second is cut to zero, which `ThreadPoolExecutor` refuses. So the application’s executor would fail at the start. | **Open,** ready to file as `NT-e8b236f5db`, a report. Checked since then: it still happens in 4.2.1. Noted at first: **Possible report.** Only read and tried on the JDK alone. First run it on Boot. | [results](../llm-dlc/loops/boot-u46-u50-customization-results.md) |
| **V09.10** [#52810](https://github.com/spring-projects/spring-boot/pull/52810) `RC-413dccbf96` | A deprecated key written as a YAML list is neither migrated nor reported. Older than this change. Issue #27854 fixed the same gap for maps. | **Open,** ready to file as `RC-413dccbf96`, a report. Checked since then: it still happens in 4.2.1. Noted at first: **Question** or small report. | [results](../llm-dlc/loops/boot-v09-v10-liquibase-mvc-results.md) |
| **V01.9** [#52984](https://github.com/spring-projects/spring-boot/pull/52984) `RC-4f6b74999f` | A channel name that an application maps itself is reported as supported, but creating the channel throws. Boot sets a load-balancing policy, which gRPC refuses on an in-process channel. Older than this change. One channel property avoids it. | **Open,** ready to file as `RC-4f6b74999f`, a question. Checked since then: it still happens in 4.2.1. Noted at first: **Question:** should such a name need a channel property? | [results](../llm-dlc/loops/boot-v01-v02-grpc-results.md) |
| **U35.5** [#50799](https://github.com/spring-projects/spring-boot/pull/50799) `RC-d45a747ada` | With overall gRPC health disabled, `check("")` always answers `SERVING`, also when an indicator is down. | **Open,** ready to file as `RC-d45a747ada`, a question. Checked since then: it still happens in 4.2.1. Noted at first: **Question:** what should the overall name answer when it is disabled? | [notes](projects/spring-projects/spring-boot/50799/d107f342f06ba4cc6b95cacc0e1bf91d646406d1-ace30667b88cb92237105522fc48e8d9fbe1ca5c/evidence-notes.md) |
| **I7.9 and I7.11** [Avro #2282](https://github.com/apache/avro/pull/2282) | `BigDecimalConversion.fromBytes` ignores a heap buffer's position and limit as well, not only a slice's offset ([entry 26](#entries)). For arrays of up to four bytes the checker proves that a buffer decodes to what its whole array decodes to. | **Report,** in one with entry 26. First run the reproduction on a released version. | [results](../llm-dlc/loops/proof-03-stateful-io-results.md#i7--equal-remaining-bytes-at-different-backing-offsets) |
| **I1.9** [Commons IO #860](https://github.com/apache/commons-io/pull/860) | A `BoundedReader` over a `StringReader` can step back with a negative `skip`. Since this change the step is not counted, so the window then ends that many characters early. | **Mention at most,** with entry 25. `Reader.skip` allows no negative request, only `StringReader` does. | [results](../llm-dlc/loops/proof-03-stateful-io-results.md#i1--how-far-did-the-underlying-reader-move) |
| **T6.3** [Commons CSV #613](https://github.com/apache/commons-csv/pull/613) | A single read that reports the end adds three to the byte count of `ExtendedBufferedReader` and one to its position. The same before and after this change. | **Mention at most.** The class is internal, and no caller of the public API was seen to notice. | [results](../llm-dlc/loops/proof-03-stateful-io-results.md#the-held-back-set) |
| **`UnsynchronizedBufferedReader`** [Commons IO #851](https://github.com/apache/commons-io/pull/851) | `skip` returns the reader's new position and not how many characters it skipped. After three reads `skip(2)` answers 5. Introduced in May 2026 and still on `master` on 2026-12-21 ([entry 39](#entries)). | **Report, before 2.23.0 comes out.** Release 2.22.0 is right. | [plain calls](../llm-dlc/loops/proof-03-stateful-io-results.md#defects-found-in-other-projects) |
| **`FastBufferedInputStream`** fastutil 8.5.19 | After a skip past its buffer, `position(p)` to a place shortly before gives bytes of the old buffer. Over a file, without an exception ([entry 40](#entries)). | **Report.** The strongest of the released ones. | [plain calls](../llm-dlc/loops/proof-03-stateful-io-results.md#defects-found-in-other-projects) |
| **`CircularBufferInputStream`** Commons IO 2.22.0 | It says that it supports marks, but passes `mark`, `reset` and `skip` to the stream behind its own buffer ([entry 41](#entries)). | **Report.** | [plain calls](../llm-dlc/loops/proof-03-stateful-io-results.md#defects-found-in-other-projects) |
| **`UnsynchronizedBufferedInputStream`** Commons IO 2.22.0 | After `mark(100)` and a skip of 10,000, `reset()` neither refuses nor goes back ([entry 42](#entries)). | **Report,** in one with the last. Its `builder()` is the inherited one and opens a stream without a buffer. | [plain calls](../llm-dlc/loops/proof-03-stateful-io-results.md#defects-found-in-other-projects) |
| **`skip(Long.MAX_VALUE)`** Commons Text 1.15.0, Groovy 5.1.3 | The usual way to skip to the end throws `ArithmeticException` in `TextStringBuilder.asReader()`, and answers -1 and goes a step back in Groovy's `CharSequenceReader` ([entry 43](#entries)). Commons IO fixed the same in [#932](https://github.com/apache/commons-io/pull/932). | **Report** of small weight, one for each project. | [plain calls](../llm-dlc/loops/proof-03-stateful-io-results.md#defects-found-in-other-projects) |
| **`CharSequenceInputStream`** Commons IO 2.22.0 | `reset()` without a mark neither refuses nor goes back to the start, as `InputStream` asks. | **Mention at most,** with the others. | [plain calls](../llm-dlc/loops/proof-03-stateful-io-results.md#defects-found-in-other-projects) |

Settled, with how each one ended:

| Item | How it ended | Evidence |
|---|---|---|
| **U44.5** [#53002](https://github.com/spring-projects/spring-boot/pull/53002). Printing a projection overflows the stack | Nothing to report: the projections are internal to Boot’s build tools. [`RC-6c3e89a91f`](review-candidates.md#rc-6c3e89a91f) | [notes](projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/evidence-notes.md) |
| **V08.10** [#52819](https://github.com/spring-projects/spring-boot/pull/52819). An `@` in an AMQP virtual host | Nothing to report: hardly any virtual host has an `@`, and it has a property of its own. [`RC-7b033464ba`](review-candidates.md#rc-7b033464ba) | [results](../llm-dlc/loops/boot-v07-v08-redis-amqp-results.md) |
| **V08.8** [#52819](https://github.com/spring-projects/spring-boot/pull/52819). An AMQP address that ends in `100%` | Nothing to report: the address is no legal URI. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register) | [results](../llm-dlc/loops/boot-v07-v08-redis-amqp-results.md) |
| **V09.5** [#52810](https://github.com/spring-projects/spring-boot/pull/52810). The migrator prefers the old name | Intended: having both names at once is no case the project considered. [`RC-feff4f90fb`](review-candidates.md#rc-feff4f90fb) | [results](../llm-dlc/loops/boot-v09-v10-liquibase-mvc-results.md) |
| **U13.5** [#52829](https://github.com/spring-projects/spring-boot/pull/52829). `common-messages` unset later | Nothing to report: it needs one message source that is configured twice. [`RC-1962e6ae62`](review-candidates.md#rc-1962e6ae62) | [notes](projects/spring-projects/spring-boot/52829/bab1d6ef59066459ced0ed18b5620d5d13374fc8-00eb79cfdf1e23790a25f63ecfd64ff4123bd8de/evidence-notes.md) |
| **U30.5** [#50432](https://github.com/spring-projects/spring-boot/pull/50432). `leave-group-on-close` unset | Nothing to report: Boot’s configurer runs first on purpose, so that others can change what it sets. [`RC-7573bff741`](review-candidates.md#rc-7573bff741) | [notes](projects/spring-projects/spring-boot/50432/42e725db10c06054db8960b587e891fea0add6ae-66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4/evidence-notes.md) |
| **U25.6** [#52509](https://github.com/spring-projects/spring-boot/pull/52509). `waiting on` in a thread dump | Nothing to report: the state line still says `BLOCKED`, and older Java versions gave the same text. [`RC-19e660450e`](review-candidates.md#rc-19e660450e) | [notes](projects/spring-projects/spring-boot/52509/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b-fc1dc39b342644ada72cc43f39ad7abde976ac67/evidence-notes.md) |
| **Setup of A4 and I7** (Avro [#2520](https://github.com/apache/avro/pull/2520), [#2282](https://github.com/apache/avro/pull/2282)). Wrong checksums of `apache-resource-bundles:2` | Nothing to report: published files stay as they are, and a newer Apache parent (40) doesn’t need this one. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register) | Compared on Central, 2026-12-24. [Setup of A4](../llm-dlc/loops/proof-01-arithmetic-setup.md), [setup of I7](../llm-dlc/loops/proof-03-stateful-io-setup.md) |
| **Setup of C2** (Eclipse Collections [#1786](https://github.com/eclipse-collections/eclipse-collections/pull/1786)). The build depends on the path of its folder | Nothing to report: it takes a build of that project itself in a folder whose path contains `test` or `impl`. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register) | [judgment of the earlier setup](setups/preservation-bytecode/setup-record.md) |
| **Setup of T5** (JavaParser [#5176](https://github.com/javaparser/javaparser/pull/5176)). Surefire 3.6.0 runs 0 tests | Repaired in Maven Surefire 3.6.1. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register) | Judgment J8 in the setup record of `proof-04-unicode-parsing`, which lands with that brief. 2026-12-24 |

The rows named after a setup come from `proof-01-arithmetic` to `proof-04-unicode-parsing`. The last nine open rows come from the brief `proof-03-stateful-io` and stand as that brief wrote them on 2026-12-24: nobody has judged them since. All others concern Spring Boot and come from the briefs U06 to U50 and V01 to V10.
Older candidates are not repeated here. They are in the [generated index](review-candidates.md) and under [Candidates to sort](#candidates-to-sort).

#### Entries

**1. Apache Lucene, [PR #15727](https://github.com/apache/lucene/pull/15727) (case J14): with a child filter, the fixed `ToParentBlockJoinSortField` treats filtered-out children as missing.** Repaired by [#17096](https://github.com/apache/lucene/pull/17096), released in 10.6.1. [Case](product-behaviour/cases/J14/case.json) · [Prediction and witness](product-behaviour/results/J14/first/summary.json) · [All its results](product-behaviour/results/J14/) · [Results page](../llm-dlc/loops/organic-java-pr-product-behaviour-20-additional-cases-results.md)

**2. Apache Avro, PR #3709. Reading a scalar-first union's array default throws.** Confirmed on the merge, the 1.12.2 release and `main` at `a3355d0826fa`. With default `[1]` and field type `["int",{"type":"array","items":"int"}]`, schema parsing succeeds. Both `Field.defaultVal()` and `IdlUtils.writeIdlSchema` throw `AvroRuntimeException`. Exchanging the branches produces the typed list and IDL initializer. The user can attach the witness to resolved AVRO-4211 or file a linked issue. [Report, reproduction and related tickets](merged-pr-links/upstream/README.md#apache-avro--scalar-first-union-throws-when-reading-or-emitting-an-array-default) · [JVM observations](merged-pr-links/upstream/411.json)

**Open,** ready to file as `NT-c413353b15`. Checked since then: it still happens in 1.12.2.

**3. ical4j, PR #931. Exchanging two distinct overrides drops a rescheduled occurrence.** Confirmed on the merge and `develop` at `2c5ff9f211a8`. A moves the July 15 occurrence onto B's original July 16 start. B moves the July 16 occurrence to 03:00. The two input orders return B alone and both A and B, respectively. Both replacement periods are inside the query window. Released 4.4.0 predates the fix and returns the master periods in either order. The user can file the development-branch reproduction. [Report, calendar and related tickets](merged-pr-links/upstream/README.md#ical4j--reordering-two-distinct-recurrence-overrides-drops-a-meeting) · [Typed periods and owners](merged-pr-links/upstream/412.json)

**Open,** ready to file as `NT-859e7e15f3`. Checked since then: it still happens in 4.5.2.

**4. jOOλ, PR #418. Widening a full window changes the last value.** Nothing to report: only offsets near `Long.MAX_VALUE` overflow, and a comment at that line already asks about it. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Report and related tickets](merged-pr-links/upstream/README.md#jooλ--widening-an-already-complete-window-changes-its-last-value) · [Both module receipts](merged-pr-links/upstream/419.json)

**5. picocli, PR #1529. Clearing a redundant alias removes the child’s primary command name.** Nothing to report: it takes an alias that equals the command’s own name and is removed while the program runs. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Report and reproduction](merged-pr-links/l01-l20/upstream/README.md#picocli-loses-its-primary-dispatch-entry) · [Current JVM receipts](merged-pr-links/l01-l20/upstream/425.json)

**6. JGraphT, PR #792. A returned GraphPath contains an edge outside its graph.** Suurballe and Bhandari both returned the expected vertex sequences and weights. The input graph did not contain the returned 3→7 edge object. The one-route control passed. Confirmed on release 1.5.3 and `master` at `ee3a1084f737`. The user can file the shared reconstruction witness. [Report and reproduction](merged-pr-links/l01-l20/upstream/README.md#jgrapht-returns-an-edge-outside-the-paths-graph) · [Current JVM receipts](merged-pr-links/l01-l20/upstream/429.json)

**Open,** ready to file as `NT-8a95413f3c`. Checked since then: it still happens in 1.5.3.

**7. Commons Statistics, PR #140. A small Cauchy scale with a subnormal probability gives infinite quantiles despite finite answers.** Nothing to report: only probabilities below the smallest normal double are affected. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Report and reproduction](merged-pr-links/l01-l20/upstream/README.md#commons-statistics-overflows-a-representable-scaled-cauchy-tail) · [Current JVM receipts](merged-pr-links/l01-l20/upstream/430.json)

**8. Apache Commons Compress, PR #334. A writer-produced ZIP preamble is invisible to the prefix getters.** On the merge, 1.23.0 and 1.28.0, both files have their first local header at byte 15 and yield the complete payload. The writer-produced file reports offset zero and a null prefix. The user can file the paired reader/writer reproduction against 1.28.0. [Report and caller](merged-pr-links/m01-m10/upstream.md#commons-compress-returns-zero-for-a-writer-produced-preamble)

**Open,** ready to file as `NT-43ca8f3002`. Checked since then: it still happens in 1.28.0.

**9. Agrona, PR #202. Copied primitive map entries violate the equals/hashCode contract.** Repaired by [#417](https://github.com/aeron-io/agrona/pull/417). [Report and caller](merged-pr-links/m01-m10/upstream.md#agrona-copied-entries-compare-equal-and-hash-differently)

**10. libGDX, PR #7278. A reused output polygon returns stale bounds after successful clipping.** Repaired by [#7522](https://github.com/libgdx/libgdx/pull/7522). Release 1.14.2 is right. [Release evidence and upstream repair](merged-pr-links/m01-m10/upstream.md#libgdx-repaired-the-reused-bounds)

**11. Spring Framework, PR #37193. An SSE retry field with a trailing space still sets the delay.** Nothing to report: a retry value may end with a blank. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Caller and observed event envelopes](../examples/466-spring-sse-retry/README.md) · [Release reproduction](merged-pr-links/o01-o20/upstream.md#server-sent-event-retry-hints)

**12. Spring Framework, PR #30530. Strict R2DBC constructor mapping rejects a complete row.** Nothing to report: Spring took the strict setter out in August 2023. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Release follow-up and upstream removal](merged-pr-links/o01-o20/upstream.md#strict-r2dbc-constructor-mapping) · [Application type and R2DBC readback](../examples/470-spring-r2dbc-mappers/README.md)

**13. Spring Framework, PR #29116. Direct JMS reinitialization leaves a closed connection installed after replacement fails.** After a reset, the merged factory closed the rejected B and returned a session on C. Direct reinitialization closed A and B but attempted the next session on closed A. [Public calls and provider record](../examples/475-spring-jms-replacement/README.md)

**Open,** ready to file as `NT-e461bbf9a5`. Checked since then: it still happens in 7.1.1.

**14. Spring Framework, PR #37325. WebTestClient can reject an append to its live default headers.** Initializing a header through defaultHeader and appending through defaultHeaders on the same retained builder threw UnsupportedOperationException on the parent, the merge and Spring 7.0.10. Seeding through the consumer allowed the append. A fresh derivative successfully copied the convenience-initialized list on the merge. [Caller, controls and release results](../examples/463-spring-client-defaults/retained-builder/README.md)

**Open,** ready to file as `NT-50c8b2483f`. Checked since then: it still happens in 7.1.1.

**15. Spring Framework, PR #36207. An empty YAML sequence ignores the caller's empty-value marker.** Nothing to report: an empty list stays an empty text, as before, and only subclasses can ask for another marker. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Caller and adapter comparison](../examples/481-spring-yaml-empty-values/README.md)

**16. Spring Framework, PR #36626. Copying a mail message can drop the date returned by an overridden getter.** Nothing to report: it takes a subclass whose getter answers something else than its field. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Mutation controls and both copy routes](../examples/484-spring-mail-date-copy/README.md)

**17. Spring Framework, PR #37559. The default protobuf JSON Lines encoder splits two records into twelve lines.** The merged encoder selected the advertised media type. The compact printer produced two independently parseable messages. With the default printer all twelve physical lines failed independent parsing. [Generated protobuf messages and line reader](../examples/489-spring-protobuf-json-lines/README.md)

**Open,** ready to file as `NT-d2cf4eea8b`. Checked since then: it still happens in 7.1.1.

Entries 15–17 reproduced on published Spring 7.1.0 with the original caller binaries. [Release reproductions and controls](merged-pr-links/p01-p30/upstream.md)

**18. Spring Framework, PR #30020. Disabling global parallelism does not clear the Jupiter configuration error that recommends it.** Nothing to report: the message names three ways out, and two of them work. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Diagnostic and engine reproduction](merged-pr-links/p01-p30/upstream.md#disabling-parallelism-in-a-recording-jupiter-test)

**19. Spring JDBC, PR #22392. A public script reader disappears between patch releases.** Nothing to report: it concerns release 5.1.5 of 2019. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Release reproduction and original invocation descriptor](merged-pr-links/p01-p30/upstream.md#historical-jdbc-compatibility)

**20. Spring TestContext, PR #34723. A test subclass cannot apply a bean override to a hierarchy inherited from its superclass in these fixtures.** The inherited hierarchy served both original beans, and both override scopes worked when the two context levels were declared on the concrete test. Moving only the hierarchy to its superclass made both fields fail before the test method on the landing and Spring 7.1.0. [Five histories, caller and released witness](../examples/501-spring-context-level-override/inherited-hierarchy/README.md)

**Open,** ready to file as `NT-ab4ce7c603`. Checked since then: it still happens in 7.1.1.

**21. Spring Framework, PR #37332. The second equal value cannot be removed through a composite map’s values view.** Nothing to report: the map promises only to be partly changeable. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Both backing maps and the captured view](../examples/513-spring-composite-map-values/README.md)

**22. Spring JDBC, PR #34709. Setting maxRows to zero suppresses every row.** Known already: [#37419](https://github.com/spring-projects/spring-framework/pull/37419) is open for it (2026-12-25). [List, callback, and stream readbacks](../examples/520-spring-jdbc-row-limit/README.md)

**23. Spring AOP, PR #35140. A large jitter can overflow before a reactive target is subscribed.** Nothing to report: it takes a jitter of more than 292 years. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Proxy, target counter, and positive control](../examples/535-spring-reactive-retry-jitter/README.md)

**24. Spring Core, PR #37465. Direct legacy callbacks on CompositeRetryListener stop reaching delegates.** Nothing to report: it takes a direct call of a callback that only the framework calls. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Direct and template-driven records](../examples/536-spring-retry-state-callbacks/README.md)

For entries 21–24: [Release witnesses and reporting scope](merged-pr-links/q01-q30/upstream.md)

**25. Apache Commons IO, PR #860. A bounded reader can skip past the read-ahead limit of a mark.** Settled by [877237ef5729](https://github.com/apache/commons-io/commit/877237ef57290934a14ec39c7ba5bc002e059707): the Javadoc now says that a skip may pass a mark. [Reproduction and global-bound control](merged-pr-links/r01-r50/upstream.md#commons-io-marks-and-skips)

**26. Apache Avro, PR #2282. BigDecimalConversion reads a preceding value outside a heap buffer slice.** A standalone copy decoded to 12.30. A slice exposing the same bytes decoded to the preceding 7, changing both the integer and its scale. [Two independent decodes](merged-pr-links/r01-r50/upstream.md#avro-big-decimal-buffer-slices) The position and the limit of a buffer are ignored too, each with a repeated counterexample ([I7](../llm-dlc/loops/proof-03-stateful-io-results.md#i7--equal-remaining-bytes-at-different-backing-offsets), 2026-12-24).

**Open,** ready to file as `NT-aa82d96d38`. Checked since then: it still happens in 1.12.2.

**27. Resilience4j, PR #2067. An asynchronous result-based stop publishes a negative-delay retry event.** Known already: [#2551](https://github.com/resilience4j/resilience4j/issues/2551) is open for it (2026-12-25). [Supplier and listener counts](merged-pr-links/r01-r50/upstream.md#resilience4j-retry-notifications)

**28. AssertJ, PR #3710. A constant JavaBeans getter can conceal unequal record components in recursive comparison.** Nothing to report: it takes a record whose getter and component of one name disagree. [Judged 2026-12-24](noticed/README.md#what-became-of-the-older-register). [Record fixtures and controls](merged-pr-links/r01-r50/upstream.md#assertj-record-accessor-precedence)

**29. Apache Commons IO. A fresh mark(2) at offset two makes a bounded reader report immediate EOF.** Repaired by [877237ef5729](https://github.com/apache/commons-io/commit/877237ef57290934a14ec39c7ba5bc002e059707). [Offset and reset measurements](merged-pr-links/r01-r50/upstream.md#mark-position-shortens-a-fresh-commons-io-read-window)

Entry 26 also reproduced on the released Avro 1.11.4 and 1.12.0. For entries 25–28: [Release comparisons](merged-pr-links/r01-r50/upstream.md#what-reproduced-on-published-versions)

Entries 30–32 come from the Proof Workflow's published reviews. [VF-113](#vf-113-remaining-defect-claims-in-published-reviews-are-not-triaged) sorted the rest.

**30. Jackson Core [#1818](https://github.com/FasterXML/jackson-core/pull/1818), decimal before long.** Settled in three parts. The rounding ([`RC-f640fc9808`](review-candidates.md#rc-f640fc9808)) is what the pull request wants. The lost overflow check ([`RC-ec0cc6d6f6`](review-candidates.md#rc-ec0cc6d6f6)) is [repaired on the main branch](https://github.com/FasterXML/jackson-core/commit/b7929af19cd065c6b5af355926e6d0b264a6878c) for 3.4.0. The order dependence of NaN ([`RC-9dafe4c4e9`](review-candidates.md#rc-9dafe4c4e9)) is described in #1818 itself. [#1814](https://github.com/FasterXML/jackson-core/issues/1814) · [original review](projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/review.md) · [Successor review](projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/review.md) · [Report draft, one-command caller and dated tracker check](projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/evidence-notes.md)

**31. Jackson Core, [PR #1693](https://github.com/FasterXML/jackson-core/pull/1693) and [PR #1695](https://github.com/FasterXML/jackson-core/pull/1695). When a stream throws the same exception object twice, Jackson's cleanup masks it with self-suppression.** Nothing to report: it takes a stream that throws the same exception object twice ([`RC-f422f19834`](review-candidates.md#rc-f422f19834), [`RC-06f827b619`](review-candidates.md#rc-06f827b619), [`RC-90e7f11e8c`](review-candidates.md#rc-90e7f11e8c)), or a recycler that throws when it is released ([`RC-7b7aa07c58`](review-candidates.md#rc-7b7aa07c58)). [Review of #1693](projects/fasterxml/jackson-core/1693/0bbc66d7d41a0f92f59316b4367fce3b94dca398-67f2d5fea86c02ef951f1513e29c1c579419de46/review.md) · [Review of #1695](projects/fasterxml/jackson-core/1695/bed91e176ec56a132c08bf55e8377954fdd79670-05ad83b681e60f5724c1a72094065d28a2069f74/review.md)

**32. Jackson Core, [PR #1693](https://github.com/FasterXML/jackson-core/pull/1693), both revisions. Two cleanup gaps when parser construction fails.** Nothing to report: whoever wraps a stream takes over closing it ([`RC-2459a9c1ba`](review-candidates.md#rc-2459a9c1ba)), and after an `Error` a program can’t rely on much ([`RC-374d74c99e`](review-candidates.md#rc-374d74c99e)). [Review, claims q9 and q10](projects/fasterxml/jackson-core/1693/0bbc66d7d41a0f92f59316b4367fce3b94dca398-67f2d5fea86c02ef951f1513e29c1c579419de46/review.md)

**33. Spring Boot [#52528](https://github.com/spring-projects/spring-boot/pull/52528). The basic JSON parser splits an escaped colon inside a quoted name.** Nothing to report: hardly anything writes a colon in a key that way, and the parser is the simple one for applications without a JSON library. [`RC-6faa6ff922`](review-candidates.md#rc-6faa6ff922). [Minimal Java reproduction and source explanation](projects/spring-projects/spring-boot/52528/26538599508a0a95c00c41298f8f2356a5a0436b-a8113be3b9b1263fbebafcf50c6c17d9341c68e6/evidence-notes.md) · [Review and control](projects/spring-projects/spring-boot/52528/26538599508a0a95c00c41298f8f2356a5a0436b-a8113be3b9b1263fbebafcf50c6c17d9341c68e6/review.md)

**34. Spring Batch [#5367](https://github.com/spring-projects/spring-batch/pull/5367). Two ExitStatus copy operations drop the exception.** Confirmed on parent `2dd83d7342fe` and landing `c91b8ac7b34b`. Open for the user to report or dismiss.

- Start each call with a fresh `b = new ExitStatus("FAILED", "d", e)` and a distinct exception `e`. Each method promises to preserve properties other than the one it changes. Both return values lose the failure while `b.getExitException() == e` stays true.
- **J02.5** (`RC-352996179f`) calls `b.replaceExitCode("STOPPED")`. It returns code `STOPPED`, description `d` and a null exception.
- **J02.6** (`RC-5481539ce2`) calls `b.addExitDescription("detail")`. It returns code `FAILED`, description `d; detail` and a null exception.
- Both methods call a two-argument constructor on these paths. The merge repairs a separate aliasing error in `and`. No later release was tested.

[Java reproduction and code paths](projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/evidence-notes.md) · [Review and controls](projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/review.md)

**Open,** ready to file as `RC-352996179f`. Checked since then: it still happens in 6.1.1.

**35. Spring Data Elasticsearch [#3172](https://github.com/spring-projects/spring-data-elasticsearch/pull/3172). Equal Criteria keys can miss in a fresh HashMap.** Nothing to report: hardly any program changes a criterion after it has built it. [`RC-a327f59881`](review-candidates.md#rc-a327f59881), [`RC-8b3cb068e7`](review-candidates.md#rc-8b3cb068e7). [Reproduction and source paths](projects/spring-projects/spring-data-elasticsearch/3172/9aa65560cc9e4c865c6f5ddc4d11170424917a8f-c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/evidence-notes.md) · [Review and controls](projects/spring-projects/spring-data-elasticsearch/3172/9aa65560cc9e4c865c6f5ddc4d11170424917a8f-c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/review.md)

**36. Spring Data Elasticsearch [#3337](https://github.com/spring-projects/spring-data-elasticsearch/pull/3337). The nanos reader rejects its predecessor’s output.** D08.5 (`RC-53fe4f09ad`) supplies the literal `2026-08-28T02:58:45.643933Z` to `ElasticsearchDateConverter.of(DateFormat.strict_date_optional_time_nanos).parse(text, Instant.class)`. Parent `cc7bd2b729ef` reads 643933000 ns. Landing `cd1bd5246635` throws `DateTimeParseException` with no cause. It correctly writes nine digits and preserves a one-nanosecond difference. Both revisions ran with reconstructed Spring Data 4.2.0-SNAPSHOT dependencies. This is a converter compatibility break. Entity-level fallback and later releases remain untested. Open for the user to report or dismiss.

[Reproduction and source paths](projects/spring-projects/spring-data-elasticsearch/3337/cc7bd2b729efbe05092fff16e91ef94feccdd189-cd1bd5246635e01033a37b3bd6d5ffadd25deba9/evidence-notes.md) · [Review and controls](projects/spring-projects/spring-data-elasticsearch/3337/cc7bd2b729efbe05092fff16e91ef94feccdd189-cd1bd5246635e01033a37b3bd6d5ffadd25deba9/review.md)

**Open,** ready to file as `RC-53fe4f09ad`. Checked since then: it still happens in 6.2.1.

**37. Spring Data Elasticsearch [#3074](https://github.com/spring-projects/spring-data-elasticsearch/pull/3074). Historical sort regression, repaired on the tested [#3082](https://github.com/spring-projects/spring-data-elasticsearch/pull/3082) landing.** Repaired by #3082. [`RC-5e04555af4`](review-candidates.md#rc-5e04555af4). [Reproduction and source paths](projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/evidence-notes.md) · [Review and controls](projects/spring-projects/spring-data-elasticsearch/3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/review.md) · [Independent repair check](projects/spring-projects/spring-data-elasticsearch/3082/2366f67bba249cdaa540ef98de8932997d0b4361-1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/evidence-notes.md)

**38. Spring Boot [#52826](https://github.com/spring-projects/spring-boot/pull/52826). Listing JUL loggers throws once after a logger is garbage collected.** U17.8 (`RC-096bb4d998`) starts a `JavaLoggingSystem`, obtains a logger that nobody keeps, forces collection until its own weak reference is clear, checks that the JDK still lists the name and calls `getLoggerConfigurations()` twice. Parent `15845e127061` returns the list both times. Landing `5367599f12c1` throws `NullPointerException` with no cause, then returns a list without the name. The merged single lookup answers null for a name without a logger, and the list still sorts every answer. Both revisions ran as reconstructed 4.0.11-SNAPSHOT archives on Temurin 25.0.5+8. Read from source on 22 December 2026, the 4.0.11, 4.1.4 and 4.2.1 tags carry the same code and 4.0.10 does not. A search of the project's issues and pull requests that day found no report. No released archive and no Actuator endpoint was run. Open for the user to report or dismiss.

[Reproduction and source paths](projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/evidence-notes.md) · [Registered histories](projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/plan.json)

**Open,** ready to file as `RC-096bb4d998`. Checked since then: it still happens in 4.2.1.

Entries 39–43 come from the brief [`proof-03-stateful-io`](../llm-dlc/loops/proof-03-stateful-io-results.md#defects-found-in-other-projects), on 2026-12-24. What the JDK promises of a stream, a reader or a channel was asked of 33 classes of other projects, and of the JDK's own buffered stream beside them. The checker refuted it for these and a fresh JVM repeated each refutation. Groovy's was found by a JVM at the registered points, and Commons Text's by its likeness to Commons Lang's `StrBuilder`. [One small program](experiments/proof-03-stateful-io/PlainCalls.java) shows all of them in plain calls on the released jars beside the JDK's own classes. No tracker was searched. All are open for the user to report or dismiss.

**39. Apache Commons IO [#851](https://github.com/apache/commons-io/pull/851). `UnsynchronizedBufferedReader.skip` answers with the position instead of the number of skipped characters.** Not released yet.

- Over `abcdefghij`, three reads and `skip(2)` give 5, then `skip(1)` gives 7. The reader itself stands in the right place, so only a caller that counts by the answer goes wrong.
- `skip` ends in `return incPos(amount)`, and `incPos` returns the new position. The change came with `26a6fbcdb0be` in May 2026 and is on `master` at `126ac9755` of 2026-12-21, version 2.23.0-SNAPSHOT. The method's tests ask only for `getPosition()`.
- 2.21.0 and 2.22.0 answer rightly. It can still be fixed before a release has it.

**40. fastutil 8.5.19. `FastBufferedInputStream.position` can go back into a buffer that a skip has left behind.**

- Over a file of `abcdefghij` with a buffer of four bytes: one read, `skip(5)`, `position(5)`. `position()` says 5 and the next read gives `a`, not `f`. With the default buffer of 8,192 bytes it takes a skip past that much.
- `skip` empties the buffer by `avail = 0` and leaves `pos`. `position` then takes a place up to `pos` bytes back for one that the buffer still holds. With `pos` set to 0 as well, none of 3,885 short sequences is wrong. As released 668 are. The source at `cbf3c2ec` of 2026-09-13 has the same code.

**41. Apache Commons IO 2.21.0 and 2.22.0. `CircularBufferInputStream` hands marks and skips to the stream behind its buffer.**

- It extends `FilterInputStream` and overrides only the reads and `close`. Over a stream that supports marks it says so too, but `mark(9)`, two reads and `reset()` go on with the third byte. After one read `skip(2)` answers 2 and the next byte is the second one, because the skip was taken from behind the buffer.

**42. Apache Commons IO 2.21.0 and 2.22.0. `UnsynchronizedBufferedInputStream.reset` loses what a long skip passed.**

- Of 20,000 bytes: one read, `mark(100)`, a skip of 10,000, `reset()`. No exception, and 18,190 bytes are left where 19,999 are owed. `InputStream` allows either a refusal or the bytes since the mark.
- A skip of more than the mark's limit goes to the source directly and leaves the mark standing. Its `builder()` is the inherited one and opens a stream that has no buffer. `new UnsynchronizedBufferedInputStream.Builder()` opens the right one.

**43. Commons Text 1.15.0 and Groovy 5.1.3. A reader over text fails when a caller skips to the end with `Long.MAX_VALUE`.**

- After one or more reads, the reader of `TextStringBuilder.asReader()` throws `ArithmeticException`. Commons Lang's deprecated `StrBuilder` does the same.
- After two reads, Groovy's `CharSequenceReader.skip` answers -1 and stands one character further back.
- In both the position and the request are added first and overflow. Commons IO repaired the same mistake in [#932](https://github.com/apache/commons-io/pull/932).

#### Candidates to sort

- **Unmerged proposal, [lz4-java #181](https://github.com/lz4/lz4-java/pull/181).** Nothing to report: it was never merged, its repository is archived, and the released versions read these blocks. [`RC-211eda77b2`](review-candidates.md#rc-211eda77b2) and three more of the same cause. [Reproduction, artifact and command](projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/evidence-notes.md) · [Original-JVM evidence](projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/compatibility/matrix.json)
- **What the Proof Workflow's reviews found** is listed in [`review-candidates.md`](review-candidates.md), with what was decided about each result. It took the place of adding entries here. [VF-113](#vf-113-remaining-defect-claims-in-published-reviews-are-not-triaged) has the history of the sorting.
- **Stock JBMC reports that do not reproduce on the JVM**, from the beyond-jbmc run:
  - 26 of stock JBMC's 100 reported target failures did not reproduce on the original JVM;
  - on Guava 33.4.8-jre, stock JBMC reported `ffffffff` as a hexadecimal round-trip failure that the released JAR does not show.

  These are defects in a real-world tool, not in the library. Sort them into [`llm-dlc/loops/jbmc-upstream.md`](../llm-dlc/loops/jbmc-upstream.md) (the drafted, unapproved brief for JBMC's upstream defects), or dismiss them as harness or profile artefacts, then remove them from this list. Evidence is in `llm-dlc/loops/beyond-jbmc-java-change-verification-campaign-results.md`.

### VF-063: the product's main gap is investigation and claim scaffolding, not solving

- **Retired (2026-11-27, change `vwytpwxy`):** this entry names `prove-java-change`, which is no longer in the repository. See [`llm-dlc/retired.md#plugin-and-runtime-mode`](../llm-dlc/retired.md#plugin-and-runtime-mode) for what replaced it and the last commit that has it.
- **Registered predictions, 2026-11-26.** Stage 3 generated old-API callers for all eight development cases. Its frozen first transfer recovered two of five disclosed cases. After additional recipe work all 31 questions on 13 cases had complete original-JVM observations. Three fixed-side predictions were refuted and two incorrect parent baselines stayed open. Cold discovery of customer intent remains open. [Campaign report](../llm-dlc/loops/in-the-loop-generated-observers-and-callers-brief-results.md) · [Per-question evidence](generated-observers/scorecard.json)
- **Follow-up on reviewed inputs.** The previously blocked Spring decimal formatter now runs on both pinned releases. Five callers produced the right outputs with different arguments and all five lost qualification. Two corrections to historical parent predictions could be scored from the original receipts. The next scoped caller needs to read `DecimalFormat.isParseBigDecimal()` on the same formatter after the public parser returns. [Supplementary measurements](../llm-dlc/loops/in-the-loop-generated-observers-and-callers-brief-results.md#supplementary-measurements-on-the-original-deployments)
- **Importance**: 3
- **Status**: open, as a product direction. The cold automatic rate has not moved over three panels: 0 of 16, 0 of 13, and then [0 of 20](../llm-dlc/loops/in-the-loop-blind-caller-and-pr-verification-brief-results.md). The user asked on 2026-11-24 for it to be tracked.
- **Raised**: 2026-11-24 by the watcher, at the user's request (relayed by the advisor), after the queued run `beyond-jbmc-java-change-verification-cam` (Astra 6.2 at max effort, session `c3caedf3`, 3 cycles).
- **Found**:
  - **When a case is supplied, the checker is strong.**
    - Strict native decided 179/187 historical claims (94 proofs, 85 refutations on the original JVM), against 147 for integrated staged JBMC and 144 for stock JBMC, with no decisions lost.
    - On the disclosed cases, it proved mixed-version wire, numeric and reflection-metadata claims.
  - **On unfamiliar upgrades, cold, it decided nothing.**
    - On the sealed panel of 16 release pairs (16 projects, 4 strata), the automatic workflow reached a selected public operation on both releases in 12/16 and decided 0/16 of the registered primary questions. The brief's suggested target was 8/16.
    - In one project, it nominated the registered annotation-index lookup and could not construct the class loader and resources it needs.
    - With the reference caller supplied, native decided 1 (Cactoos' sticky scalar).
    - The historical shadow of 32 external upgrades is still 0/32 automatic primary decisions.
  - **So the loss is upstream of the solver.** It lies in:
    - finding the public entry and the observation that changed;
    - generating a caller that runs on both original releases;
    - recovering class loaders, resources and startup state;
    - registering a question with its expected behaviour and an unchanged control.
- **Why it matters**: the product proves a change to Java code from a PR, a commit or a URL, with no user-written harness (`/prove-java-change`; the organic-PR briefs' "one URL from intake to a qualified verdict"). Every decision depends on this scaffolding being automatic. The queued organic-PR briefs exercise it directly, so their results are the next evidence.
- **What would close it**:
  - **A blocker ranking.** Rank the scaffolding blockers by how many independent projects each held up, starting with the 12 reached and 4 unreached blind pairs.
  - **Per-case measurements.** For each case, record whether the observation was discovered, whether the caller reached both releases, whether the question was registered before solving, and where scaffolding stopped.
  - **A cold, automatic decision rate** on a freshly drawn panel that moves well off 0/16, with zero known incorrect native decisions.
- **Scaffold-first follow-up, 2026-11-25.** The first two measurements are now available for all 16 projects. Among the four previously unreached projects, three lacked typed environment construction and one lacked grammar inputs. On the twelve with some public reach, four needed operation histories, four needed a complete reader or writer, three needed grammar inputs and one needed typed metadata. All supplied registrations ran in normal original JVMs and in separate resource-recording loaders before solving. A new artifact-only generator recovered the annotation indexer's lookup, resource classloader, duplicate-name observation and unpopulated control after disclosure. It transferred to Batik's service iterator and stopped at the entry shape for the other 14 projects. The prospective disjoint population has no scored decisions. [Per-project dispositions](beyond-jbmc/scaffold-first/RESULTS.md) · [Unopened acquisition state](beyond-jbmc/scaffold-first/prospective.json)
- **Second draw, 2026-11-25.** All 16 new projects have source-backed registrations, a caller compiled against the older binary, and an unchanged control. Thirteen qualified on the signed distribution graphs available locally. All three remaining consumers ran on both original JARs with pinned alternative Maven providers. The frozen artifact-only portfolio tried 44 callers in the first thirteen projects and decided none of their primary questions. The resource selector nominated none. The three alternative Maven deployments also yielded zero automatic primaries. With the supplied callers, the distribution graphs gave native two primary proofs, stock one, and integrated JBMC zero. Even three further successes would leave the frozen rate below the brief's target. After disclosure, a bytecode-driven signed integer workflow recovered DSI's original question and constructed an independent inverse control. It also generated the Lucene and Protobuf callers. Native and stock proved the primary on all six original deployments. The frozen measurement and this later recovery retain separate scores. [First stops and measured comparisons](beyond-jbmc/successor/SCORES.md) · [Original classloaders and alternatives](beyond-jbmc/successor/RESULTS.md) · [Post-disclosure transfer](beyond-jbmc/integer-codecs/RESULTS.md)
- **Update 2026-11-28, the product entry** (moved here from the old [`ARCHITECTURE.md`](https://github.com/pilifs/in-the-loop/blob/3556fdc29e72/ARCHITECTURE.md#what-is-not-built-yet)): there is no product entry today. The path is run by this repository's own watcher, and the plugin that offered it to others is retired ([register](../llm-dlc/retired.md#plugin-and-runtime-mode)). The direction is an entry built on the same path, a Java change in and evidence at a stated scope out. The benchmark of external upgrades measured the retired product and needs the new entry before it measures a later revision.
- **Related**:
  - **VF-054:** Avro, where the original scope was blocked at startup.
  - **VF-062:** the Batik and dom4j release-isolation investigation traced resource and factory lookup before qualifying either comparison.
  - **The queue:** `beyond-jbmc` queued again with `prompt=scaffold-first`.

### VF-059: nothing picks a brief up from the queue while no run is going

- **Retired (2026-11-27, change `sylnnqzv`):** this entry names `single-agent-run`, which is no longer in the repository. See [`llm-dlc/retired.md#single-agent-run`](../llm-dlc/retired.md#single-agent-run) for what replaced it and the last commit that has it.
- **Importance**: 3
- **Status**: open, parked. The user kept their decision of 2026-11-24 on 2026-12-24: this is recorded and gets built later. Until then the watcher starts the briefs. A live watcher notices a brief in the inbox by itself (`brief_queue.py watch`). Starting a waiting brief with no watcher is built and tested (`writer_polls.py`, once the queue's polling is armed and the `poll` consumer is served), but was never switched on, and stays off.
- **Raised**: 2026-11-24 by the advisor session, with the user, before the brief queue (`llm-dlc/tools/brief_queue.py`)
 was first used for real. The first queued brief is `trusted-kernel-and-receiver-recovery`, taken from the inbox
 after change-verification.
- **Found**:
 - **The queue moves only when a watcher runs `brief_queue.py next`**, at a handover, and `next --finished` after a
   run it judged finished. No daemon, timer or supervisor watches the queue file or the inbox
   (`~/code/scripts/analysis/queue/`). A brief in the inbox is read in only by the next `next`.
 - **Briefs that follow one another work:** each handover's `next` takes the next brief, inbox first.
 - **An idle queue doesn't:** once the queue is empty and no run is going, a brief added later waits. It waits
   until someone tells the watcher to run `next`, or runs it themselves. The same holds if the watcher session
   itself has ended or died: nothing restarts it, and on 2026-11-22 an out-of-memory kill ended one.
- **Needs**: an automated way to pick work up from the queue. In increasing order of size:
 1. **A rule in `/single-agent-run`'s section "A queue of briefs":** when no run is going, the watcher runs
    `brief_queue.py next` at each of its regular reports (every 30 minutes), so a brief added to the inbox or
    with `add` starts within one report. This needs a live watcher session.
 2. **A supervisor** (the brief queue's phase 3, not built): a small systemd user timer or service that starts
    the queue when it is idle, and restarts a watcher whose session has ended, so runs go on with no watcher
    open. It also needs a decision on who judges cycles when there is no watcher, and on how the
    watcher's delegated decisions carry over.
 - Either way, a start still follows the user's rules: no promotion to `main` and no default test run from the
   queue. The fallback rules for a cybersecurity-filter stop (VF-046) still hold.
- **Tracked in**: this entry. The queue's design is in `llm-dlc/tools/brief_queue.py`'s docstring and the
 skill section above.
- **Closes when**: a brief added while no run is going starts without anyone being asked to, and the arrangement
 is described in the skill and tested.

### VF-055: the native checker chose the declaration-order interface default, accepting a result the JVM refutes

- **Importance**: 1
- **Status**: fixed in the checker. The recheck of earlier verdicts is under way, approved by the user on 2026-12-23. Rerun before, with no verdict changed: 38 historical and 60 campaign statements and all 187 benchmark claims (`20261124-124601-recheck-the-exact-historical-187-after-t`). Queued since at low priority, everything in the examples that only an older checker had decided ([script](experiments/older-proofs-again/again.py)): 299 tasks of 48 examples with receipts (216 proved, 83 refuted) in batch `older-example-proofs`, and the 19 answers of six Spring examples beside the route (286 to 290 and 307) in batch `older-answers-beside-the-route`.
- **2026-12-24** · Both batches and the two jobs in VF-002 [wait for the same checker](../jobs/README.md#wait-for-the-checker-built-by-several-briefs). It comes from the first common tree after the domain landings of `proof-01-arithmetic`, `proof-02-collections`, `proof-03-stateful-io` and `proof-04-unicode-parsing`. All 61 jobs keep priority −1.
- **2026-12-25** · The two batches miss 30 answers of the older example layout: VF-158. "Everything in the examples" is complete only with them.
- **2026-12-25** · 30 answers were in neither batch, because the script read only `receipts/` and `besideRoute`. These examples (124 to 195) keep one `result.json` in their own folder. `again.py run NNN` now asks such an example again and compares the source, the domain, the verdict and every part of the answer. `again.py layout` writes [their batch](experiments/older-proofs-again/older-layout.json), one job an example. **It isn't submitted.** By the user's decision these jobs run together with the 61 others, once `proof-01-arithmetic` and `proof-03-stateful-io` are done.
  - As written, the batch takes the first tree with both landings, which can miss a fix that lands after them. To name the checker, write it again with `again.py layout CREATED REVISION`. That revision must already have this command.
  - The 61 queued jobs still wait for all four landings.
  - Three examples (137, 142 and 190) were run once by hand, to try the command on a checker built from `fa694bb5b603`. All three gave the stored answer. That doesn't count as their recheck.
- **2026-12-25** · 128 of the 299 stored answers were made with Bitwuzla (`JVMCONTRACT_SOLVER=bitwuzla-finite`, two with `bitwuzla-words`): rows 310 and 313 to 331. The queued jobs set no solver. Asked without it, 310's `clock-fix-observed` did not end in 600 seconds on 13 December ([brief 18](../llm-dlc/loops/18-jvmcontract-enhancements-results.md)), against 8 seconds as stored. By the user's decision each task is asked with the solver of its stored answer. `again.py run` reads the setting from the stored attempt, builds once for each setting, and counts the same verdict from another solver as changed. `again.py list` names the tasks. The written batch is the same, so no row gets new work from this.
- **2026-12-25** · "Everything in the examples" was still incomplete: 71 task answers of 12 examples (49 proved, 22 refuted) are kept neither under `receipts/` nor in a root `result.json`. Twelve are receipts that only a stage folder under `records/` or a job's results keep (360's eight `-observed` tasks and 366's four), named in [`stored.json`](experiments/older-proofs-again/stored.json). The other 59 were decided case by case by the selector tool (341, 345, 347, 354, 359, 363, 369, 370, 371, 372), 6,684 cases in all. The tool of November stopped at a task's first counterexample. Today's proves every admitted value first, so a repeat is 13,614 cases, and one task of 341 needs the tool's limit of cases raised to the 5,578 it was asked with. `again.py stored NNN` asks the first kind through `build.py` as the batch does. `again.py selectors NNN` runs the selector tool, compares the question, the status and every case, and keeps each case as the checker printed it. `again.py outside` writes [their batch](experiments/older-proofs-again/outside.json), `older-answers-outside-receipts`, one job an example, 12 rows. **It isn't submitted.** As written it waits only for `proof-01-arithmetic` and `proof-03-stateful-io`, like the batch of the older layout, so it is to be written again with the revision before it is submitted.
- **2026-12-25** · Seven examples' pages also rest on what experiment scripts printed outside any task: 71 stored outputs of nine experiments (308, 362, 365, 366, 370 with three, 371, 373), all from an older checker. [`experiments.json`](experiments/older-proofs-again/experiments.json) names each script as its job of November ran it and the folder of its stored outputs. `again.py experiments NNN` runs them and compares the target, the domain, the assumption, the assertion and the verdict of every stored output with the new one. Three of the scripts write where the stored outputs are, so the command moves those aside and puts them back. `ready_parser.py` got `--followup-only`, because its run also asked a checker build of November that nobody should ask again. 308's statement came from the example's own `pilot.py`, which runs again with Bitwuzla as in November. `build.py 308 --tasks score` would not ask the same question: the claim names no adapter, so it resolves to the library's method and not to `score.LcsScore#score`. Both of 308's jars are in the local cache of targets under their pinned digests since 20 November, so the pilot needs no network. `again.py statements` writes [the batch](experiments/older-proofs-again/statements.json), `older-experiment-statements`, 7 rows. **It isn't submitted.** No job has run these scripts since November. They still import and the shared functions they call still take their arguments, which is all that reading can tell. 368 and 374 are left out by the user's decision.
- **2026-12-27** · **The user decided 22 of the repeat's 29 open answers; seven proofs of row 345 still wait.** The twelve proofs of rows 339 and 347 count, with the charset sentence noted, for that one sentence only. A refutation that a real JVM reproduced may be noted whatever its assumptions and counterexample, which covers the ten refutations of rows 345 and 347. Each case is named on the results page. Row 345's seven proofs state the same sentence and are not named in the decision. The recheck tool follows it (`ADDED`, `refuted_on_a_jvm`) and now holds a refuted selector task against the stored refutation whatever value each stopped at, which repairs `esc-54f6257861de4aa69fc057253bd26ef3` ([what the user decided](../llm-dlc/loops/recheck-portions-results.md#what-the-user-decided)).
- **2026-12-27** · **Seven rows of the recheck ran once more, on a checker that answers the default-charset tasks again. No verdict turned into its opposite, and no proof is contradicted by a JVM.** Rows 316, 326, 338, 339, 345, 347 and 370 on `8c98ae9397b0`: of 96 answers asked, 94 have the stored verdict and 2 have none (row 316's `rows-fix` and `rows-parent`, still declined for the default charset). Row 326's three slow tasks are proved within its 120 seconds, row 338's receipt is saved, and row 370's statement `decision` is asked and proved. **29 answers wait for the user:** 19 proofs (339: 5, 345: 7, 347: 7) and 10 refutations at another counterexample than the stored one (345: 5, 347: 5) state one assumption that the stored answers don't, that Temurin 21.0.13+9 selects its default charset without an exception or application callback. The tool failed those jobs for it. Three refutations of row 339 carry the sentence too and are noted by the user's rule for refutations. The recheck tool doesn't show a refuted selector task at another value as differing (`esc-54f6257861de4aa69fc057253bd26ef3`, not repaired) ([the repeat](../llm-dlc/loops/recheck-portions-results.md#the-repeat-of-seven-rows)).
- **2026-12-27** · **The reports of the recheck keep what each new proof assumes, and the proofs already made are in one record.** `again.py` writes the full stated list of every new proof into its report and fails a job on an assumption that differs from the stored one and that nobody has accepted. The lists of the 397 proofs and decided selector tasks of portions 0 to M2 were taken from the jobs' folders into `verification/experiments/older-proofs-again/stated-assumptions.json`: none is missing, and all are the stored ones or an accepted rewording except two. Row 160 cites another proof of its changed helper, which the user accepted under conditions the tool now checks. Row 286-2 beside the route is a refutation with one sentence that says more than the stored one; the user allowed such a case to be noted where both runs have the same counterexample and a JVM reproduced it both times, which the tool checks too ([the full lists](../llm-dlc/loops/recheck-portions-results.md#the-full-lists-taken-from-the-jobs-folders)).
- **2026-12-27** · **Every released portion of the recheck has run. No verdict turned into its opposite, and no proof is contradicted by a JVM.** Of 437 answers asked again, 396 are the stored ones. 34 tasks got no answer because the checker no longer assumes the JVM's default charset (rows 339, 345, 347 and 316; the stop of [VF-210](#vf-210-l136-landing--the-jvm-default-charset-blocks-the-proof) to [VF-212](#vf-212-l134-landing--the-jvm-default-charset-blocks-the-proof)), and 5 because the checker ran into its time limit (row 287, and row 326, whose three tasks took 3 to 5 seconds in November and were stopped at the same limit of 30 seconds now). One answer came back as stored but its receipt was refused (row 338), and one statement was not asked because the recheck tool ended a script early (row 370; the tool is repaired, the row has not run again). The later portions are 7 (answers outside the receipts), 8 (experiment statements) and M0 to M2, the 11 rows whose commits are in a local mirror, on `ef378de5ff67`: each of their tasks names its mirror and its origin in the report. **What a proof assumes was compared by hand** from portion 8 on, because the tool compared verdicts only. Two sentences are stated in other words than stored, with the same verdicts: the class-path sentence since `eb98793d52` (37 outputs of row 370 and 8 tasks of row 355, all proofs over one class path), and for row 310 the sentence on a class initializer's observed state since `c7e7dedd7d`, which the user accepted for a proof with a single root. For example rows only the engine's own assumed sentences could be compared, since a job's outputs don't keep the full list a new proof states. PRF and pr-r counted every portion apart and agree. Still open: eight rows have to run again once their cause is settled (287, 326, 339, 345, 347, 316, 338, 370), and 13 rows have not run because their inputs are missing. None of that is released. [The portions](../llm-dlc/loops/recheck-portions-results.md#the-later-portions-7-to-m2).
- **2026-12-27** · **Portions 0 to 4 of the recheck ran, on `93f934a892f7`. No verdict turned into its opposite, and no proof is contradicted by a JVM.** Of 197 tasks with a stored answer, 186 got it again, each with the checker's statistics and the solver of its stored answer (30 rows of `older-example-proofs` and 5 rows beside the route). **Ten tasks got no answer.** Row 287 (2 tasks, stored established and refuted): the checker did not finish within its 600 seconds, the limit the stored answers had. By the user's decision the row counts as "no answer", its stored answers stay as they are and are marked as not confirmed, and why the checker no longer gets there is looked into separately. Row 339 (8 tasks, stored 5 established and 3 refuted): the checker now declines the question, "outside the fragment: Charset.defaultCharset()", since `5482ea1a9f`. **One task got its stored answer and lost its receipt** (row 338, `bytes-parent`): the example tools refuse a receipt whose checker output has one of two fields that `0abbbd90b8` added and the receipt schema does not name. The same refusal hid row 287's real outcome. The two jobs of VF-002 ran to the end for the first time, both as expected (147 unverifiable, 148 verified). The 30 answers of the older layout ran as portions 5 and 6, and all 30 are as stored ([VF-158](#vf-158-30-older-example-answers-are-in-no-recheck-after-the-checker-fixes-of-23-november)). Still to run: rows 287, 338 and 339 again, the answers outside the receipts, the experiment statements, the 19 rows that take a commit from a local mirror and the 5 that can't be prepared yet. [The portions, row by row](../llm-dlc/loops/recheck-portions-results.md).
- **2026-12-27** · The user decided how the rows that download get their inputs: a pinned commit comes from a local mirror, and a job with declared inputs still has no network. With `TARGETS_GIT_MIRRORS` set, the example tools take a commit from the project's bare mirror and from nowhere else, check its ID as before and record `fetchedFrom: local-mirror:NAME.git` with the project. 19 rows name the mirrors as a second readiness. **11 of them can run now** (310, 311, 313, 315, 316, 319, 320, 326, 335, 336, 346: 68 tasks, each prepared to the claim and the bytes of its stored answer). **8 wait for twelve commits of six projects** that no mirror has (285, 309, 321, 327, 328, 329, 307-1, 307-2). **5 rows still can't run on declared inputs**: four need a sources JAR from Maven Central, and 105 builds its project with Maven. Rows released before keep their revision and their jobs. The trial job and portion 0 (rows 197 and 312) ran on the repaired batch on 27 December, and nothing differs. [What was built, what is missing and from where](../llm-dlc/loops/recheck-mirrors-results.md).
- **2026-12-26** · The first portion of the recheck gave no result. Its three jobs (rows 197, 312 and 313 on `ffe23750de76`) stopped before the checker was asked: a job's step starts with an empty home folder since 25 December, and the batches declared tools only, so JDK 21, Bitwuzla and the cache of JARs were not there. **Nothing about the proofs follows from it**, and the rows count as not rechecked. Since round prf-4 a row that gets a revision names what it reads: one readiness operation in [`inputs.json`](experiments/older-proofs-again/inputs.json), no network and `JAVA_HOME`, and a row beside the route lays its pinned JARs from the cache in a first step. `again.py ready BATCH REVISION ROWS` runs a row's own steps in the job's kind of sandbox with a stand-in for the checker, before a portion is released. 84 of the 108 rows and the two jobs of VF-002 get as far as the checker that way. **24 rows can't run on declared inputs**, because their preparation downloads a pinned commit from github.com or a sources JAR (18 of `older-example-proofs` with 107 of its 299 tasks, 6 of the rows beside the route). `inputs.json` lists them with the reason, they are in no portion, and how they get their inputs is the user's decision. The recheck's revision must have this change, since five rows call a command that `ffe23750de76` lacks. [What was found and tried](../llm-dlc/loops/recheck-inputs-results.md). No job with the declared inputs has run yet.
- **Raised**: 2026-11-23 by the watcher, from the first cycle of jbmc-java-semantics-gap (decision single-jbmc-java-semantics-gap-D001). The advisor session asked for it to be recorded.
- **Found**:
  - **The bug.** When a class inherits a default method from more than one interface, Java selects the maximally specific one (JLS 9.4.1.3, JVMS 5.4.3.3). The native checker took the default declared first instead. In example 382 (refined default dispatch) both opening verdicts were wrong and contradicted the JVM:
    - `defaultdispatch-dispatch` was reported as a violation, though it holds;
    - `defaultdispatch-first-declared` was reported as **proved**, though it fails.

    The counterexample at `x = 0` replays on the original JVM. A proof of a false statement is the most serious kind of checker error.
  - **The fix.** Commit `stypsqmy` ("Check wide conversions and Java dispatch") resolves maximally specific interface defaults (`lib/src/bmc/`, `lib/src/classpath.rs`). After it, 382 `dispatch` is proved and `firstDeclared` is refuted, matching the JVM.
  - **What was rechecked.** All 38 historical and 60 campaign statements of the brief (jobs `20261123-101334-*`, `20261123-101335-*`), and the proof-tier conformance tests (`20261123-101413-*`, `20261123-104845-*`). All passed, and no other verdict changed.
  - **Exposure elsewhere.** No Java source under `examples/` declares an interface default method (a search of 1,023 files found none). An earlier verdict could still have gone through a library default, from the JDK or a dependency, wherever more than one interface in a hierarchy supplies a default for the same method.
- **A second checker fix in the same run:** in cycle 3 (commit `oultnyrq`), Astra found that a class initializer the interpreter refused could leave partial state, which a later interpretation in the same process could then see. Now a refused initializer that wrote state stops further interpretation on that machine. Replays on the original JVM were never affected. After the fix, the recheck of the 38 historical statements (`20261123-134806-*`), the 60 original callers (`20261123-134759-*`) and proof-tier conformance (`20261123-135311-*`) all passed, with no verdict changed. The audit below covers it too: any earlier verdict that rested on repeated interpreter runs in one process.
- **Needs**: an audit of earlier native verdicts that dispatch through inherited interface defaults. The cheapest form is to rerun the native replays of every example with an established or refuted native verdict on the fixed checker, as a job, and compare verdicts. Any change is a finding of its own.
- **Tracked in**: this finding. Evidence: `llm-dlc/loops/jbmc-java-semantics-gap-results.md` (row 382, "JVM-contradicted"), `verification/java-semantics-gap/scorecard.json`, and the jobs above.
- **Closes when**: every row of both batches (`python3 jobs/pipeline.py batch NAME`) has passed or its difference is recorded as a finding of its own (a job fails when a verdict changes), the records of the 19 answers name the new jobs and `accept.py` accepts them. A changed one is in `verification/experiments/older-proofs-again/results/`, with its whole receipt.

### VF-036: equivalence checks and the Terminal-Value tests leave their temp folders in `/tmp`, which ran out of inodes

- **Importance**: 3
- **Status**: open, built on 2026-12-23 at the user's word: `test_costs.py run` gives its tests a temporary folder of
  their own and removes it with the run. Two verifier test files left nothing behind. A whole default run has yet to
  confirm it. On 2026-11-17 the user had raised `/tmp`'s inode limit and cleaned it by hand.
- **Raised**: 2026-11-17 on `vm-1`, by the watcher session of the rehearsals, when a command could not start
  (`ENOSPC` on `/tmp`) with 160 GB free on `/`.
- **Found**: `/tmp` is a tmpfs (53 GB, 20% used), but 1,046,553 of its 1,048,576 inodes were used. About 640,000 of
  them were 18,276 folders `jvmcontract-equivalence-PID-NANOS-N`, back to 2026-11-15: `equivalence::run_check`
  (`lib/src/equivalence.rs`, the `None =>` arm of `options.work`) makes a work folder with
  `tla::tempfile_path` whenever no `--work` is given and never removes it, and the default test run calls it many
  times. About 321,000 more were `sf-case-*`, `sf-build-*` and `sf-m*` folders from
  `Terminal-Value/blog/software-factory/test/fixtures/cases.mjs`, another repository's tests. Anything that
  creates a file then fails, a test run included, for a reason unrelated to its code. The user raised the limit to
  8,388,608 inodes, since RAM is plentiful and `/tmp` on tmpfs speeds runs up, and removed the old folders.
- **Needs**: the check below. The verifier itself still keeps a work folder when it is called without `--work`.
  Terminal-Value's tests are another repository's. Folders of earlier runs are part of the clean-up of the home drive.
- **Tracked in**: nowhere else.
- **Closes when**: a whole default test run leaves no `jvmcontract-*` folder behind in its `TMPDIR`.

### VF-035: whole Python test files are tagged unit tier and take minutes, because the inventory doesn't see the processes their tests start

- **Importance**: 4
- **Status**: open, waiting for the user's refactor of test costs (2026-12-23: no more work on them before that). The tags are still wrong; give that work this entry as input.
- **Raised**: 2026-11-17 on `vm-1`, by the session that made the default test run parallel, from that run's own
  times (`~/.cache/in-the-loop/python-test-seconds.json`, a whole default run with three files at a time).
- **Found**: `lib/tests/costs.json` gives a Python test its tier from what its code calls, and a test that starts
  processes inside the module it tests shows no call. Four files are tagged almost wholly unit (in process, under 1 s
  a test) and are far from it:

  | File | Tagged | Took, the whole file |
  |---|---|---|
  | `examples/tools/targets/test_runtime.py` | 69 unit, 4 tool | 258 s |
  | `verification/test_pipeline.py` | 34 unit, 4 tool | 110 s |
  | `examples/tools/targets/test_receipt_streams.py` | 5 unit | 47 s |
  | `examples/tools/test_targets_contract.py` | 16 unit | 16 s |

  The times are under load (other files and the Rust binaries beside them), so they bound each file and say nothing
  of one test. The effect: `test_costs.py run --tier unit` is minutes of Python and not the quick run its name says,
  and the three slowest of these files are what the default run's Python half waits for.
- **Needs**: a decision on retagging. The options seen: time these files test by test (`test_costs.py python FILE`)
  and tag from the measured time; or teach the inventory to follow the module under test for spawned processes.
  Moving a test between tiers is the user's to approve.
- **Tracked in**: `lib/README.md`'s Tests section (the unit tier's note names the first two files).
- **Closes when**: the four files' tests carry tiers that a measured run agrees with, or the user decides they stay.

### VF-002: examples 147, 148 and 149 never reach a proof

- **Importance**: 4
- **Status**: open for two jobs. 149 has passed since 2026-11-07. On 2026-12-23 the last cause for 147 and 148 was fixed: `build.py` stages the contracts from the example's own folder in `run()`, with a test that goes through it. A second obstacle, contracts written for another JDK and for a call that is no gap any more, was removed from both files, and the texts say two contracts, as the user decided. A probe of each reached the expected verdict: 147 stops because a JVM refutes the contract, 148 is proved. Queued at low priority to record the results: `20261223-230904-example-147-advised-contracts-for-java-u-4385915c04ce` and `20261223-230907-example-148-advised-contracts-for-java-u-a3c8e43d178b`.
- **2026-12-24** · These two jobs wait for the four domain landings named in VF-055. Both use the same checker as those batches.
- **Raised**: 2026-11-06 on `vm-1`. Jobs `20261106-053555-example-147-b11-advised-contracts-a-cont`,
  `20261106-053555-example-148-b11-advised-contracts-full-j` (at `ef5d434c48db`) and
  `20261106-061323-example-149-b11-contract-library-full-ji` (at `8ea88f97e447`).
- **Found**: each fails within a second with "the patch does not change the subject file
  examples/apps/crosscut/src/main/java/net/terminalvalue/crosscut/retry/Jitter.java". The patches create that file
  (`--- /dev/null`), and `build.py`'s `excerpts()` requires the subject to exist before the patch. Deterministic: it
  fails the same on any machine, at the jobs' commits and still on 2026-11-06.
- **Needs**: either `excerpts()` accepts a subject the patch creates (an empty before side), or the examples' patches
  stop creating it. For whoever owns the advised-contracts examples (Phase 3 of the sound-verdicts brief).
- **Tracked in**: [`llm-dlc/loops/sound-verdicts.md`](../llm-dlc/loops/sound-verdicts.md#progress) (the entry of
  2026-11-06 on `vm-1`), and the notes of examples 147, 148 and 149.
- **Closes when**: the three jobs, resubmitted after the fix, pass with each example's expected verdict.
- **Seen again** 2026-11-07 on `vm-1`, in jobs `20261107-163046-example-147-b11-advised-contracts-a-cont`,
  `20261107-163047-example-148-b11-advised-contracts-full-j` and `20261107-163049-example-149-b11-contract-library-full-ji`
  (at `d32ddc64d1a4`, resubmitted unchanged by the cleanup loop's examples stream after the `excerpts()` fix). The
  subject check is no longer what stops them. Now each fails in 0.2 s at "apply the patch": `git apply` reports
  `crosscut/src/test/java/net/terminalvalue/crosscut/Tests.java:19: patch does not apply`. The three patches add
  their test classes to the suite list in `Tests.java`, whose context has since changed (the list gained entries
  with examples 150 to 152 and the later crosscut examples). I checked with `git apply --check` that they don't
  apply to the current tree either, so a rerun alone won't help. **Needs**: regenerate the three `change.patch` files
  against the current crosscut app (the examples stream; the patches also change `properties.contract` and
  `Jitter.java`, which should be unaffected), then resubmit. VF-002 stays open.
- **Rerun** 2026-11-07 on `vm-1`: jobs `20261107-165152-example-147-b11-advised-contracts-a-cont`, `-148-` and `-149-` at `35a9ea8fadaa`, after regenerating the patches. 149 **passed** (verified as expected, results applied). 147 and 148 fail in 3 s in `stage_contracts` (`build.py:432`): `FileNotFoundError: .../.build-py/examples-*/attempts/147/attempt-*/gaps.contracts`: `shutil.copyfile(folder / name, target)` reads `gaps.contracts` from the attempt's directory, where `build.py` hasn't copied it from the example's folder (149 uses the contract library, not a `gaps.contracts`). **Needs**: `stage_contracts` reads the example's own folder (the examples stream), then resubmit 147 and 148. The entry stays open until both pass.
- **Deferred by the timebox** of the cleanup loop after `stage_contracts` and `contracts_digest` were fixed
  (`xmsmzwoy`). **Decided** by the user on 2026-11-07: correct the wording of 148 and 149, whose titles, summaries
  and jobs named three contracts ("1 proved, 2 tested") although, with `Integer.numberOfLeadingZeros` no longer a gap,
  only the two tested ones may appear, and resubmit 147 and 148. For 148, the user decided to run it first and
  reword it after: its point was a contract proved against the JDK's bytecode, and only the run shows whether the
  agent's contract for `numberOfLeadingZeros` is still proved and counted.
- **Resubmitted** 2026-11-07 as `20261107-223430-example-147-b11-advised-contracts-a-cont` and
  `20261107-223430-example-148-b11-advised-contracts-full-j`, with 149's summary, explanation and resolution corrected
  to two contracts in the same commit (its passing result already reads `relying on 2 contracts ..., 2 tested`).
  148's job expects the verdict alone. VF-002 closes when both pass; 148 is then reworded to what its result shows.
- **Failed again** 2026-11-08 on `vm-1`: `20261107-223430-example-147-b11-advised-contracts-a-cont` and
  `20261107-223430-example-148-b11-advised-contracts-full-j` (at `a8b76de9c96f` and `b521d26a73ab`), each in 3.6 s,
  with the same `FileNotFoundError` as on 2026-11-07: `build.py:432` in `stage_contracts`, `shutil.copyfile(folder /
  name, target)` where `folder` is the run's attempt directory
  (`.build-py/examples-*/attempts/147/attempt-*/gaps.contracts`), not the example's folder, which holds
  `gaps.contracts` (committed). `run()` calls `RUNNERS[app][approach](out, example, tmp, module, result)`
  (`build.py:692`) with `out`, so `run_tool_property(folder, ...)` (`build.py:2365`) receives the attempt directory.
  So the earlier fix to `stage_contracts` and `contracts_digest` did not reach this call. It is `build.py`'s, not the
  pipeline's or the jobs': they are as they should be. I did not fix it or resubmit, since it would fail the same.
  **Needs**: the examples stream or whoever owns `build.py` passes the example's folder to `stage_contracts` (check
  `advice_record`, which gets the same `folder`), with a unit test that runs a B11 example with `approach.contracts`
  through `run()`; then resubmit 147 and 148 unchanged. VF-002 stays open.

## Decided and closed

### VF-212: L1/34 landing · the JVM default charset blocks the proof

- **Status**: closed on 27 December 2026. The [registered repeat](results/2026/12/27/20261227-045426-vf-212-to-vf-209-repeat-l1-34-through-l1-fd3b3b720e72/result.json) at `085246994ac6` restored the proof of [`L1.encoded-skips`](experiments/proof-03-stateful-io/runs/vf212-209-085246994ac6/L1/result.json).
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-l1-468e2ac3`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-l1-468e2ac3/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: proof → open against [`20261225-023200-proof-03-buffers-law-l1-dc71c623`](../verification/results/2026/12/25/20261225-023200-proof-03-buffers-law-l1-dc71c623/result.json). The merged checker stopped when the builder returned the JVM default charset. All 1,323 JVM points passed.
- **Question**. [`encodedSkips`](experiments/proof-03-stateful-io/cases/L1/Streams.java) must return true under `text.length <= 4 && p >= 0 && p <= text.length && n >= 0`. After `p` reads, the skip count is nonnegative and cannot exceed either `n` or the remaining byte count. The next read agrees with that count.
- **Cause**. The earlier checker at `5f6cad3a0f8d` fixed the default at UTF-8. VF-167 removed that assumption. The merged checker then stopped at `AbstractStreamBuilder.getCharset`. The builder creates and configures an encoder from the default before replacing it with the caller’s explicit UTF-8 encoder. The [repair](../lib/src/bmc/default_charset.rs) in `efbaa6ecd708` keeps that first encoder opaque. The [controls](../lib/tests/fixtures/claims/claims/Defaults.java) still refuse observations that depend on the choice.
- **Scope of L1/34–37**. The [registration](experiments/proof-03-stateful-io/registration.json) changed elsewhere after the earlier job. Its L1 section, source digests, fix-side Commons IO JAR, guards, assertions and JVM points match across all three runs. The [opener](experiments/proof-03-stateful-io/cases/L1/Streams.java) masks each character to seven bits. The native checks use strict mode, non-null `text`, array bound 8 and unwind bound 32. They assume successful JDK class initialization and cover all default charsets Temurin 21.0.13+9 can select without an exception or application callback. The [sample sweep](experiments/proof-03-stateful-io/measure.py) uses a JVM launched with UTF-8.
- **Repeat**. The strict proof was complete and non-vacuous with no assumed or contracted gaps. All 1,323 JVM samples passed again.

### VF-211: L1/35 landing · the JVM default charset blocks the proof

- **Status**: closed on 27 December 2026. The [registered repeat](results/2026/12/27/20261227-045426-vf-212-to-vf-209-repeat-l1-34-through-l1-fd3b3b720e72/result.json) at `085246994ac6` restored the proof of [`L1.encoded-empties`](experiments/proof-03-stateful-io/runs/vf212-209-085246994ac6/L1/result.json).
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-l1-468e2ac3`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-l1-468e2ac3/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: proof → open against [`20261225-023200-proof-03-buffers-law-l1-dc71c623`](../verification/results/2026/12/25/20261225-023200-proof-03-buffers-law-l1-dc71c623/result.json). The merged checker stopped when the builder returned the JVM default charset. All 188 JVM points passed.
- **Question**. [`encodedEmpties`](experiments/proof-03-stateful-io/cases/L1/Streams.java) must return true under `text.length <= 4 && p >= 0 && p <= text.length + 1`. After `p` reads, a zero-length read returns zero. The next read agrees with the unchanged position, including at end of input.
- **Repeat**. Under the startup conditions in VF-212, the strict proof was complete and non-vacuous with no assumed or contracted gaps. All 188 JVM samples passed again.

### VF-210: L1/36 landing · the JVM default charset blocks the proof

- **Status**: closed on 27 December 2026. The [registered repeat](results/2026/12/27/20261227-045426-vf-212-to-vf-209-repeat-l1-34-through-l1-fd3b3b720e72/result.json) at `085246994ac6` restored the proof of [`L1.encoded-resets`](experiments/proof-03-stateful-io/runs/vf212-209-085246994ac6/L1/result.json).
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-l1-468e2ac3`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-l1-468e2ac3/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: proof → open against [`20261225-023200-proof-03-buffers-law-l1-dc71c623`](../verification/results/2026/12/25/20261225-023200-proof-03-buffers-law-l1-dc71c623/result.json). The merged checker stopped when the builder returned the JVM default charset. All 12,400 JVM points passed.
- **Question**. [`encodedResets`](experiments/proof-03-stateful-io/cases/L1/Streams.java) must return true under `text.length <= 4 && p >= 0 && p <= text.length && limit >= 0 && q >= 0 && q <= text.length - p + 1 && n >= 0`. After `p` reads, a mark, `q` more reads and an optional skip, reset may throw `IOException`. If it succeeds, the remaining bytes and end of input must agree from the mark.
- **Repeat**. Under the startup conditions in VF-212, the strict proof was complete and non-vacuous with no assumed or contracted gaps. All 12,400 JVM samples passed again.

### VF-209: L1/37 landing · the JVM default charset blocks the refutation

- **Status**: closed on 27 December 2026. The [registered repeat](results/2026/12/27/20261227-045426-vf-212-to-vf-209-repeat-l1-34-through-l1-fd3b3b720e72/result.json) at `085246994ac6` reproduced the refutation of [`L1.encoded-unmarked`](experiments/proof-03-stateful-io/runs/vf212-209-085246994ac6/L1/result.json).
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-l1-468e2ac3`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-l1-468e2ac3/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: refuted → open against [`20261225-023200-proof-03-buffers-law-l1-dc71c623`](../verification/results/2026/12/25/20261225-023200-proof-03-buffers-law-l1-dc71c623/result.json). The merged checker stopped when the builder returned the JVM default charset. The JVM still failed at 146 of 188 points. The earlier counterexample stands.
- **Question**. [`encodedUnmarked`](experiments/proof-03-stateful-io/cases/L1/Streams.java) must return true under `text.length <= 4 && p >= 0 && p <= text.length + 1`. With no mark, reset must throw `IOException` or allow the entire input to be read again from the start.
- **Repeat**. Under the startup conditions in VF-212, the strict checker found the same witness as the earlier job, `text = [20]` and `p = 1`. That input satisfies the guard. The JVM replay returned false without throwing. The sweep again returned false at 146 of 188 points. A separate local check reproduced the witness under all 60 defaults. This closes the loss of checker coverage. The claim remains false.

### VF-213: U4/16 landing · a proof across the formatting and loop rules

- **Status**: closed on 27 December 2026 for `U4.content-slices-far` on **separate arrays**. The loop invariant excludes premature end of input. No feasible path to the proved result uses the formatting shortcut.
- **Raised**: 26 December, [merged U4](../verification/results/2026/12/26/20261226-155039-ask-merged-io-u4-65ff409d/result.json) on `a9502fa5cfe7` against the [earlier job](../verification/results/2026/12/25/20261225-023200-proof-03-buffers-law-u4-a7ff402a/result.json).
- **Found**: With the same [question](experiments/proof-03-stateful-io/registration.json) and class path, the earlier checker stopped on **reading** the string returned by `String.format`. The [merged checker](experiments/proof-03-stateful-io/runs/merged/U4/result.json) proved `result` with no exception allowed. The [stored answer](experiments/proof-03-stateful-io/runs/merged/U4/raw.tar.gz) (`U4.content-slices-far.fix.json`, SHA-256 `369f21c1d905…`) is strict, complete and non-vacuous. Both JVM sweeps passed 17,498 points.

**Domain.** [Streams](experiments/proof-03-stateful-io/cases/U4/Streams.java) supplies all `n` bytes to HttpCore 5.3.6 and advertises `0 ≤ m ≤ n`. The prefix length `0 ≤ p ≤ n + 1` fits an `int` under the recorded HotSpot ceiling of 2,147,483,645 elements. The run assumes initialized JDK classes and one executing thread.

The stored domain requires non-null arrays with `shared_arrays = false`. The guard alone allows aliasing. With `[65, 66]` as both arrays, `m = 2`, `p = 0`, `off = len = 1` and `cell = 0`, the JVM returned false. The copy changes the second expected byte to 65 while the buffer still holds 66. A separate destination passed. The independent reviewer also obtained a checker refutation for the shared-array variant.

**Loop.** At [Promise.reads](experiments/proof-03-stateful-io/shared/Promise.java) PC 2, let `i` count iterations, `a` be the expected cursor, `s` the source position, `h` the buffer position and `b` its filled length. The recorded relations give body position `a`, `a ≤ m`, `a ≤ i ≤ p` and either `i = a` or `a ≥ m`. Hence `a = min(i, m)`. The buffer holds a piece of the text starting at `s − b = a − h`, with `0 ≤ h ≤ b ≤ 2` and `b ≤ s ≤ n`.

All positions start at zero. Below `m` the next unread byte is `text[a]`. If the buffer is empty, `s = a < n` and one refill supplies one or two bytes. The body and the reference both use its unsigned value and advance the two cursors together. At `m` the stream returns −1 without advancing. Each comparison succeeds, and `i` reaches `p` without wrapping.

**Slice and last read.** For destination length `D`, `0 ≤ off ≤ D`, `1 ≤ len ≤ D − off` and `0 ≤ cell < D`. At `a = m` the bulk and final reads both return −1 and nothing is written. Otherwise the body caps the request at `k = min(len, m − a)` using long arithmetic. Capacity and direct-read threshold are both two.

| State | Returned count | [JVM inputs](experiments/proof-03-stateful-io/registry.py) classified by branch |
|---|---|---:|
| Advertised end | −1 | 12,431 |
| Unread buffer | `min(k, b − h)` | 1,680 |
| Empty buffer, `k > 2` | `k` directly from the source | 95 |
| Empty buffer, `k ≤ 2` | `k` after one refill | 3,292 |

An empty buffer leaves at least `m − a` source bytes. A direct read leaves the buffer empty. A buffered copy leaves any unread suffix aligned with the new cursor. For positive count `g`, `1 ≤ g ≤ len`, `off + g ≤ D` and `a + g ≤ m`. Thus `cell − off` cannot wrap. When this difference lies in `[0, g)`, the cell receives the source byte at `a + (cell − off)`. Every other cell keeps its old value, including the unused tail of a short read. After advancing by `g` the single-read argument applies again.

**Checker review.** In [loops.rs](../lib/src/bmc/loops.rs), `buffered` and `places` track the piece. [Array copy](../lib/src/bmc/arraycopy.rs) checks both ranges. [fills.rs](../lib/src/bmc/fills.rs) tracks the buffered contents and selects the old value outside a copy. In `covered` the checker varies written state, checks preservation on back edges and checks entry with `shown`. A weaker entry requires another round. Exits, exceptions and violations carry forward. A gap in the final round prevents coverage. The receipt reports 214 relations at unwind 1. It lists no assumption that the loop terminates.

**Exception boundary.** Nothing closes the stream. The prefix and last read can construct `ConnectionClosedException` at PC 60 of `ContentLengthInputStream.read()`, the bulk read at PC 102 of `read(byte[], int, int)`. All require −1 below `m`, excluded above.

Both sites use a constant with two plain `%d` conversions and a fresh two-slot array of boxed `Long` values, length then position. In [formats.rs](../lib/src/bmc/formats.rs), `asked_by` selects slots 0 and 1. `Takes::Whole` accepts both arguments and `format_string` checks every class alternative. None of the 20 pinned jars registers a decimal-symbol or number-format provider. The [dispatcher](../lib/src/bmc/mod.rs) permits this strict rule outside purity and frame checks. It returns a fresh string with opaque text. `HttpException.clean` immediately calls `toCharArray`, which stops strict checking on that text. The receipt gives no count of format calls during the search.

**Throwing control.** [ShortBody.contentSlices](experiments/proof-03-stateful-io/review/ShortBody.java) withholds byte 67 of `[65, 66, 67]` while advertising three bytes. With a separate five-byte destination and `off = len = cell = 1`, the JVM threw on the final read for `p = 1`, in the bulk read for `p = 2` and in the prefix for `p = 3`. All three threw `ConnectionClosedException`. The full source passed all three.

For `p = 2` with those lengths and free byte values, checker `13c2c588cc0e` stopped at the formatted-text read before covering a loop. The reviewer tested the same construction with variable lengths, valid slice arguments and `m = n ≥ 6`. Both controls below covered `Promise.reads` at PC 2 (native, `--gaps strict --assert result --unwind 1 --max-array-length 2147483647`).

| Prefix and request | Final read | Checker |
|---|---|---|
| `p = n − 2`, `len = 1` | The slice took the last available byte. The body promises one more and throws. | Open at the formatted-text read, 344 relations |
| `0 ≤ p ≤ n − 3`, `1 ≤ len ≤ n − 2 − p` | At least one byte remains even if the slice fills the request. | Verified, 441 relations |

For lengths 6 through 13 the JVM threw on all eight final reads in the first case. All 60 checks with the largest safe request in the second case passed.

### VF-158: 30 older example answers are in no recheck after the checker fixes of 23 November

- **Importance**: 1
- **Status**: closed 2026-12-27 by the recheck: a checker with both fixes decided all 30 again, each verdict was compared with the stored one, and none changed (the note of 27 December below). Before that: the script and the batch are there since `fcdb6d608a00` (round ink-7), and by the user's decision the batch ran together with the jobs of VF-055. No verdict is known to be wrong. The recheck that [VF-055](#vf-055-the-native-checker-chose-the-declaration-order-interface-default-accepting-a-result-the-jvm-refutes) asks for doesn't cover these 30.
- **2026-12-27** · **All 30 answers were decided again, and all 30 are the stored ones**: 16 established and 14 refuted, on `93f934a892f7`, a checker with both fixes (portions 5 and 6 of the recheck of VF-055, 30 jobs, all passed). Every other part of each answer is the same too: both versions of the source, the engine, vacuity and the obligations. Two differences are no other answer and were checked row by row: ten stored records name no claim ID and the new ones do, and three domains (140, 141, 142) now say ", not null" or "; no two the same array", words for a restriction that always applied. PRF and pr-r counted both portions apart and agree. No verdict changed, so there is no finding of its own to raise. The "61 waiting jobs" named below were not one release in the end: the user released the recheck portion by portion. [The portions](../llm-dlc/loops/recheck-portions-results.md#the-older-layout-portions-5-and-6).
- **Raised**: 2026-12-25 by the independent review of the Java checker, while it prepared the recheck of VF-055 (read at `cd9a38671a`, no job run). The advisor (session `e61d882b…`) logged it at the user's request and counted the 30 again from the repository, with the same result.
- **Found**: until `fcdb6d608a00`, [`again.py`](experiments/older-proofs-again/again.py) looked for older answers in two places, `examples/NNN/receipts/` and the jobs beside the route in `target.json`. Examples of the older layout keep a single `result.json` in their own folder, and the script never opened it. Thirty of these hold a verdict of our own checker from 4 to 8 November, before both fixes (`20db45cd35`, `45faa5d32e`): 16 proofs and 14 refutations.

  | Layout | Proved | Refuted |
  | --- | --- | --- |
  | `"format": 2`, engine `native`, 20 answers | 133, 144, 145, 149, 150, 152, 160, 170, 190, 195 | 132, 143, 151, 161, 171, 172, 191, 192, 193, 194 |
  | No `format`, "jvmcontract's own checker (CaDiCaL)", 10 answers | 125, 135, 137, 138, 141, 142 | 124, 136, 139, 140 |

  - All compare two versions of a method (approach B9), except 149 (B11).
  - The 20 answers name the commit that decided them, and none of those commits contains either fix. The other 10 name no commit. Their records were last committed on 4 November.
  - The reruns of 23 and 24 November were of statements and benchmark claims, not of these examples. A text search of the later job files found no job for any of the 30. A job with another wording could have escaped it.
- **Why it matters**: a checker without the fixes could prove a false claim, and 16 of the 30 are proofs.
- **Not part of it**: 41 answers of the older layout that JBMC decided, the unresolved answer of 196, and 147 and 148, whose jobs are under VF-002. 19 contract checks name no engine (014, 019, 025, 026, 028, 038 to 041, 110 to 119). Nobody has checked whether the two fixes concern them.
- **Not affected by a newer fault**: the same review found that the checker calls two versions equal when one returns `0.0` and the other `-0.0`. 150 and 152 were suspected of resting on that. They don't: their comparison covers only a `boolean` and `int` fields.
- **Built** in `fcdb6d608a00`: `again.py run NNN` asks such an example again and compares the source, the domain, the verdict and every part of the answer with the stored record. `again.py layout` writes [the batch](experiments/older-proofs-again/older-layout.json), one job an example.
- **Needs**: one release together with the 61 jobs of VF-055, on one checker revision and with their priority, as the note of 25 December there says. **Don't release the 30 alone.** The 61 still wait for all four proof landings, and writing this batch again with `again.py layout CREATED REVISION` changes nothing about that. Each job folder takes about 4 to 7 GB on drive 2.
- **Tracked in**: this finding. The table of all 91 older records is on this machine, in `~/.cache/in-the-loop/checker-review/areas/verdict/older-layout.json`.
- **Closes when**: a checker with both fixes has decided all 30 again, each verdict is compared with the stored one, and every changed verdict is a finding of its own.

### VF-215: The native checker refused a fresh class lookup table

- **Status**: closed for the pinned Temurin 21.0.13+9 image by the constructor check in [the class-table rule](../lib/src/bmc/class_tables.rs).
- **Raised**: 2026-12-26 by LAB in lab-12 at `35a039f0d151`. SHA reproduced it at `cc0d4d0111d1` in the named test below. Both were local checks.
- **Found**: The JVM confirmed `claims.ClassTableChecks#lookups`. The strict native checker refused the traversal at `Map.entrySet()` in `Tables.<clinit>`. No false proof was observed. The test had expected a proof since `ce2153f663`, but returned before asking the checker on the default Java 25.

#### Class table constructor state

On 13 December `944d0774854` routed strict application calls to `HashMap(int)` with concrete capacities through the JDK image. Merge `ff18b2471eca` brought it onto the line. Both destination maps use capacity 8. The first had exactly the image marker, load factor 0.75 and threshold 8. The old check required no fields, so it rejected the destination before reading the source entries.

The rule now accepts that constructor state for either name index and discards it only after checking every write. The [launch test](../lib/tests/claims.rs) `class_lookup_folds_and_local_resource_order_match_the_launch` failed before the repair and passed after it. The checker now refuses `exportedOrder` at the iteration of the finished inverse map. The JVM gave opposite last writers under forced identity hash collisions when the entries were reversed. The checker refused both orders, a changed destination, a null source value, an identity map for names and a cached view. It refuted a wrong lookup on the supported table. [Escape record](../llm-dlc/regressions/esc-7e8672444dff4391b6a8ec2060fc3ec5.json)

### VF-214: U4/15 landing · a proof across the formatting and loop rules

- **Status**: closed for `U4.content-empties-far` on 27 December 2026. The loop invariant excludes premature end of input. The two decimal conversions are safe. Reading the formatted message would still stop the proof.
- **Raised**: 2026-12-26, [merged U4](../verification/results/2026/12/26/20261226-155039-ask-merged-io-u4-65ff409d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: The [earlier job](../verification/results/2026/12/25/20261225-023200-proof-03-buffers-law-u4-a7ff402a/result.json) stopped on formatted text. The [merged answer](experiments/proof-03-stateful-io/runs/merged/U4/result.json) proves `result` with no throw allowed. Its [stored output](experiments/proof-03-stateful-io/runs/merged/U4/raw.tar.gz) names `Promise.reads` at PC 2, covered from entry at unwind 1. The same [registered question](experiments/proof-03-stateful-io/registration.json) passed 746 sampled JVM points in both jobs.

**Why the loop applies.** [Streams](experiments/proof-03-stateful-io/cases/U4/Streams.java) supplies the entire non-null array to HttpCore 5.3.6. The registered guard gives `0 ≤ most ≤ text.length` and `0 ≤ p ≤ text.length + 1`. The stated HotSpot limit of 2,147,483,645 keeps the addition and loop counter in range. At the head of [reads](experiments/proof-03-stateful-io/shared/Promise.java), after `i` reads, the expected cursor and `ContentLengthInputStream.pos` both equal `min(i, most)`. The recorded relations put the start of the buffered text at both `ByteArrayInputStream.pos − bufferLen` and `OfBytes.at − bufferPos`, with `bufferPos ≤ bufferLen` and the source position within the text.

All positions start at zero. An unread buffered byte is the next expected byte. When the buffer is empty the source position equals the expected cursor, so below `most` a refill gets one or two bytes. Each successful read advances the stream and expected cursors by one. At `most` the stream returns −1 without advancing. Thus each comparison succeeds and `i` rises to `p`. The stream stays open. Its bulk read with length zero returns zero at PC 20 without touching either position, so the final single read obeys the same argument.

In [loops.rs](../lib/src/bmc/loops.rs), `buffered` and `places` track the copied piece. `covered` varies the written state, checks preservation on the back edges and calls `shown` for entry. Weakening the invariant requires another iteration. A gap in the final iteration prevents coverage. The checker carries exits and violations forward.

**Exception boundary.** Only a return of −1 from the buffer below `most` reaches `ConnectionClosedException` in the single read (PC 60). The constant pattern takes two `%d` arguments, the advertised length and position boxed as `Long` in a fresh two-element array. The [strict rule](../lib/src/bmc/formats.rs) checks the constant, indices and every possible argument class in `asked_by`, `format_string` and `Takes::fits`. None of the 20 pinned jars registers a decimal symbols or number format provider. [The dispatcher](../lib/src/bmc/mod.rs) only offers this rule outside purity and frame checks. It gives a fresh string with opaque text. `HttpException.clean` immediately calls `toCharArray`, which `string_method` refuses on that value. The receipt gives no format-call count.

**Throwing control.** [ShortBody](experiments/proof-03-stateful-io/review/ShortBody.java) withholds the last byte only from the source. With `[65,66,67]` and `most = 3`, the JVM returned true for `p = 1` and threw `ConnectionClosedException` on the final read for 2 and inside the loop for 3. The full source passed all three. For `text.length == 3 && most == 3 && p == 3`, the merged native checker left `ShortBody#contentEmpties` open at the formatted-text read (`--gaps strict --assert result --unwind 1 --max-array-length 2147483647`).

### VF-207: A5.n-from-any parent · a JVM confirms the month control

- **Status**: closed for the measured change. The registered false control now has a JVM replay.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-months-a5-months-e60fff47`](../verification/results/2026/12/26/20261226-155039-ask-merged-months-a5-months-e60fff47/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → refuted against [`20261225-133831-proof-01-months-a5-months-d7edfb8c`](../verification/results/2026/12/25/20261225-133831-proof-01-months-a5-months-d7edfb8c/result.json). A JVM repeats the refutation of the intentionally false month rule. The earlier run timed out.

### VF-206: A5.n-last-month parent · a JVM confirms the month control

- **Status**: closed for the measured change. The registered false control now has a JVM replay.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-months-a5-months-e60fff47`](../verification/results/2026/12/26/20261226-155039-ask-merged-months-a5-months-e60fff47/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → refuted against [`20261225-133831-proof-01-months-a5-months-d7edfb8c`](../verification/results/2026/12/25/20261225-133831-proof-01-months-a5-months-d7edfb8c/result.json). A JVM repeats the refutation of the intentionally false month rule. The earlier run timed out.

### VF-205: B1/01 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run exhausted the loop bound. The new proof took 5.07 s. All 348 JVM points agree.

### VF-204: B1/02 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run exhausted the loop bound. The new proof took 9.10 s. All 2,148 JVM points agree.

### VF-203: B1/03 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run timed out after 240 s. The new proof took 100.59 s. All 1,248 JVM points agree.

### VF-202: B1/06 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run exhausted the loop bound. The new proof took 8.01 s. All 2,148 JVM points agree.

### VF-201: B1/07 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run timed out after 240 s. The new proof took 30.16 s. All 1,248 JVM points agree.

### VF-200: B1/11 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run timed out after 240 s. The new proof took 26.50 s. All 1,248 JVM points agree.

### VF-199: B1/15 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run timed out after 240 s. The new proof took 10.88 s. All 1,248 JVM points agree.

### VF-198: B1/19 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run exhausted the loop bound. The new proof took 1.37 s. All 2,253 JVM points agree.

### VF-197: B1/21 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run exhausted the loop bound. The new proof took 3.91 s. All 9,498 JVM points agree.

### VF-196: B1/23 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run left a candidate unresolved and exhausted its time for the loop. The new proof took 8.65 s. All 5,448 JVM points agree.

### VF-195: B1/25 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run exhausted the loop bound. The new proof took 1.04 s. All 498 JVM points agree.

### VF-194: B1/29 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run exhausted the loop bound. The new proof took 0.36 s. All 2,253 JVM points agree.

### VF-193: B1/31 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run exhausted the loop bound. The new proof took 0.55 s. All 9,498 JVM points agree.

### VF-192: B1/33 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run exhausted the loop bound. The new proof took 1.27 s. All 5,448 JVM points agree.

### VF-191: B1/35 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b1-a150bb5d`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b1-a150bb5d/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b1-dd4ee544`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b1-dd4ee544/result.json). The old run exhausted the loop bound. The new proof took 0.28 s. All 498 JVM points agree.

### VF-190: B3/04 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b3-acdfcb57`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b3-acdfcb57/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against `20261225-034600-proof-03-paced-laws-b3-22a52502` at `2157a6e54ddf` (local only). The old run timed out after 240 s. The new proof took 26.83 s. All 1,848 JVM points agree.

### VF-189: B4/04 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b4-21292c08`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b4-21292c08/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b4-769f8d55`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b4-769f8d55/result.json). The old run timed out after 240 s. The new proof took 22.96 s. All 1,248 JVM points agree.

### VF-188: B4/06 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b4-21292c08`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b4-21292c08/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b4-769f8d55`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b4-769f8d55/result.json). The old run exhausted the loop bound. The new proof took 26.41 s. All 3,048 JVM points agree.

### VF-187: B4/10 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-b4-21292c08`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-b4-21292c08/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-034600-proof-03-paced-laws-b4-769f8d55`](../verification/results/2026/12/25/20261225-034600-proof-03-paced-laws-b4-769f8d55/result.json). The old run timed out after 240 s. The new proof took 13.41 s. All 6,048 JVM points agree.

### VF-186: I1/06 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-i1-e0b2b8ef`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-i1-e0b2b8ef/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-023200-proof-03-buffers-i1-82d62be4`](../verification/results/2026/12/25/20261225-023200-proof-03-buffers-i1-82d62be4/result.json). The old run timed out after 240 s. The new proof took 86.27 s. All 1,080 JVM points agree.

### VF-185: I4/06 landing · the earlier CPIO proof returns

- **Status**: closed for the measured change. The earlier full pass and the new result agree under the stated premise.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-i4-73b3d3ec`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-i4-73b3d3ec/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4`](../verification/results/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4/result.json). The proof returns with the explicit 64 KiB JVM memory premise. All 65,280 JVM points agree.

### VF-184: I4/06 parent · the earlier CPIO refutation returns

- **Status**: closed for the measured change. The refutation from the earlier full pass has a fresh JVM replay.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-i4-73b3d3ec`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-i4-73b3d3ec/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → refuted against [`20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4`](../verification/results/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4/result.json). A JVM reproduces the refutation again. The sweep also fails at 47,208 of 65,280 points.

### VF-183: I4/07 landing · the earlier CPIO proof returns

- **Status**: closed for the measured change. The earlier full pass and the new result agree under the stated premise.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-i4-73b3d3ec`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-i4-73b3d3ec/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4`](../verification/results/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4/result.json). The proof returns with the explicit 64 KiB JVM memory premise. All 6,800 JVM points agree.

### VF-182: I4/07 parent · the earlier CPIO refutation returns

- **Status**: closed for the measured change. The refutation from the earlier full pass has a fresh JVM replay.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-i4-73b3d3ec`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-i4-73b3d3ec/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → refuted against [`20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4`](../verification/results/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4/result.json). A JVM reproduces the refutation again. The sweep also fails at 233 of 6,800 points.

### VF-181: I4/08 landing · the earlier CPIO refutation returns

- **Status**: closed for the measured change. The refutation from the earlier full pass has a fresh JVM replay.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-i4-73b3d3ec`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-i4-73b3d3ec/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → refuted against [`20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4`](../verification/results/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4/result.json). A JVM reproduces the refutation again. The sweep also fails at 4,758 of 6,800 points.

### VF-180: I4/08 parent · the earlier CPIO proof returns

- **Status**: closed for the measured change. The earlier full pass and the new result agree under the stated premise.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-i4-73b3d3ec`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-i4-73b3d3ec/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4`](../verification/results/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4/result.json). The proof returns with the explicit 64 KiB JVM memory premise. All 6,800 JVM points agree.

### VF-179: I4/09 landing · the earlier CPIO proof returns

- **Status**: closed for the measured change. The earlier full pass and the new result agree under the stated premise.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-i4-73b3d3ec`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-i4-73b3d3ec/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4`](../verification/results/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4/result.json). The proof returns with the explicit 64 KiB JVM memory premise. The single JVM point agrees.

### VF-178: I4/09 parent · the earlier CPIO proof returns

- **Status**: closed for the measured change. The earlier full pass and the new result agree under the stated premise.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-i4-73b3d3ec`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-i4-73b3d3ec/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4`](../verification/results/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4/result.json). The proof returns with the explicit 64 KiB JVM memory premise. The single JVM point agrees.

### VF-177: I4/10 landing · the earlier CPIO refutation returns

- **Status**: closed for the measured change. The refutation from the earlier full pass has a fresh JVM replay.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-i4-73b3d3ec`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-i4-73b3d3ec/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → refuted against [`20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4`](../verification/results/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4/result.json). A JVM reproduces the refutation again. The only point in the sweep also fails.

### VF-176: I4/10 parent · the earlier CPIO refutation returns

- **Status**: closed for the measured change. The refutation from the earlier full pass has a fresh JVM replay.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-i4-73b3d3ec`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-i4-73b3d3ec/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → refuted against [`20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4`](../verification/results/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4/result.json). A JVM reproduces the refutation again. The only point in the sweep also fails.

### VF-175: U1/46 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-u1-13d164fd`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-u1-13d164fd/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-023200-proof-03-buffers-law-u1-70c67676`](../verification/results/2026/12/25/20261225-023200-proof-03-buffers-law-u1-70c67676/result.json). The old run exhausted the loop bound. The new proof took 0.88 s. All 4,748 JVM points agree.

### VF-174: U2/59 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-u2-c788e56b`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-u2-c788e56b/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-023200-proof-03-buffers-law-u2-2178dd71`](../verification/results/2026/12/25/20261225-023200-proof-03-buffers-law-u2-2178dd71/result.json). The old run exhausted the loop bound. The new proof took 0.73 s. All 4,748 JVM points agree.

### VF-173: U6/10 landing · the merged checker proves a previously open claim

- **Status**: closed for the measured change. The queued measurement supplies the previously missing verdict.
- **Raised**: 2026-12-26, [`20261226-155039-ask-merged-io-u6-5a6a0dca`](../verification/results/2026/12/26/20261226-155039-ask-merged-io-u6-5a6a0dca/result.json) on `a9502fa5cfe7`. The receipt identifies the runner.
- **Found**: open → proof against [`20261225-023200-proof-03-buffers-law-u6-82e334a2`](../verification/results/2026/12/25/20261225-023200-proof-03-buffers-law-u6-82e334a2/result.json). The old run exhausted the loop bound. The new proof took 1.20 s. All 17,498 JVM points agree.

### VF-172: replay could lose the caller's array or list observation

- **Status** closed on the prepared checker `7bd6130eef4c` by the [interpreter and stream regressions](jobs/2026/12/25/20261225-194501-check-the-interpreter-against-java-and-r-fb2e1f03f5cf.json).
- **Raised** on 2026-12-25 from direct interpreter comparisons at `e2de711ce3e4` with JDK 21 and 25.
- **Found** A range passed to `Arrays.equals` could panic. The interpreter ignored a comparator or the class requested for an array copy. It compared signed zeros as equal, NaNs with different payloads as unequal and hashed boolean cells as integers. Boxed narrowing via long missed saturation to int. A list search could invoke the wrong object's `equals` or miss a replacement it made.
- **Correction** [Array and number observations](../lib/tests/fixtures/claims/claims/ReplayChecks.java) exercise the four overload refusals, primitive equality and hashing, and narrowing. [List searches](../lib/tests/fixtures/claims/claims/ListSearch.java) exercise the query's callbacks, reverse search and removal. Structural changes during a search now stop replay.
- **Scope** These faults could change witness replay and interpreter-derived contracts. Recheck older contracts that relied on these operations. The registered stream refutations have independent JVM checks.

### VF-171: Base64 could encode stale bytes

- **Status** closed by `607d996928cc`. [Repeat on the corrected checker](jobs/2026/12/25/20261225-185434-confirm-all-ten-cases-on-the-final-strea-36442fac09f9.json) at `3faa65e6fef1`.
- **Raised** on 2026-12-25 on vm-1. [Independent cases](jobs/2026/12/25/20261225-181943-build-the-baseline-checker-for-the-ten-v-42c573eb5015.json) on `9ad09ed1b58c`.
- **Found** A loop or a computed store after an unrelated allocation marked a 66-byte array unknown. The encoder read old zeroes and proved both claims about the encoded text. A JVM refuted the loop claim for every length from 30 to 60 and the store claim for each index from 0 to 5. The encoder now requires current bytes. The loop gives a counterexample and the computed store leaves the claim open.
- **Scope** Check older proofs of the basic encoder after an array summary. The [regression](../lib/tests/fixtures/claims/claims/Encoded.java) exercises both ways to lose the bytes.

### VF-170: a labelled continue could hide the rest of an iteration

- **Status** closed by `7ae4ca51bb2e`. [Repeat on the corrected checker](jobs/2026/12/25/20261225-185434-confirm-all-ten-cases-on-the-final-strea-36442fac09f9.json) at `3faa65e6fef1`.
- **Raised** on 2026-12-25 on vm-1. [Independent cases](jobs/2026/12/25/20261225-181943-build-the-baseline-checker-for-the-ten-v-42c573eb5015.json) on `9ad09ed1b58c`.
- **Found** The outer loop's last back edge can precede the code that changes a local and jumps back into the loop. The checker accepted result zero at both bounds. On a JVM the value became one at 5,000. The search now declines crossing intervals and exceptional re-entry before using an invariant.
- **Scope** The [countermodels](../lib/tests/fixtures/loop-countermodels/lo/L.java) also cover a late exception and restarting a scan after a repair.

### VF-169: one covered back edge could discard a loop exit

- **Status** closed by `8e500075b2f6`. [Repeat on the corrected checker](jobs/2026/12/25/20261225-185434-confirm-all-ten-cases-on-the-final-strea-36442fac09f9.json) at `3faa65e6fef1`.
- **Raised** on 2026-12-25 on vm-1. [Independent cases](jobs/2026/12/25/20261225-181943-build-the-baseline-checker-for-the-ten-v-42c573eb5015.json) on `9ad09ed1b58c`.
- **Found** The checker verified a zero result when it explored only a jump to a covered head. The JVM returned one on three zero inputs. The jump now executes on its own path, including a switch target. The other path still has to justify its result.
- **Scope** The [test](../lib/src/bmc/mod.rs) forces unanswered branch probes on a conditional and a switch. The measurement includes the original product 68,988,439,549 and a control using 6.

### VF-168: configured heap limits could be mistaken for usable memory

- **Status** closed by `89bae68e7385`. [Repeat on the corrected checker](jobs/2026/12/25/20261225-185434-confirm-all-ten-cases-on-the-final-strea-36442fac09f9.json) at `3faa65e6fef1`.
- **Raised** on 2026-12-25 on vm-1. [Independent cases](jobs/2026/12/25/20261225-181943-build-the-baseline-checker-for-the-ten-v-42c573eb5015.json) on `9ad09ed1b58c`.
- **Found** With a 2 MiB maximum heap and Serial GC, the JVM reported 1,966,080 bytes. The checker proved a 2 MiB lower bound under an assumption that excluded this working configuration. The fix allowed any nonnegative reading of all three Runtime memory figures.
- **Scope** The [platform control](../lib/tests/fixtures/claims/claims/Platform.java) checks the small heap. In the [CPIO diagnostic](jobs/2026/12/25/20261225-184835-isolate-the-usable-heap-change-in-the-cp-b3883eb92cc7.json), five proofs reopened and five refutations repeated.
- **Final pass** From `5482ea1a9ffc` on, the total and the maximum are taken to be at least 64 KiB, and a result that asked for them states this. JDK 8, 17, 21 and 25 reported no less than 1,048,576 bytes in total and 1,507,328 at most, with the smallest heap that each of their collectors accepts. The five proofs hold again in tries, and the claim about 2 MiB stays open.

### VF-167: an unnamed UTF-8 default could determine a proof

- **Status** closed by `c12fd6ed837f`. [Repeat on the corrected checker](jobs/2026/12/25/20261225-185434-confirm-all-ten-cases-on-the-final-strea-36442fac09f9.json) at `3faa65e6fef1`.
- **Raised** on 2026-12-25 on vm-1. [Independent cases](jobs/2026/12/25/20261225-181943-build-the-baseline-checker-for-the-ten-v-42c573eb5015.json) on `9ad09ed1b58c`.
- **Found** Both a direct lookup and a reader using its default charset appeared to require UTF-8. Both answers changed on the JVM under LC_ALL=C with -Dfile.encoding=COMPAT. The embedded model leaves the default unspecified.
- **Scope** Recheck callers relying on an implicit encoding. The [controls](../lib/tests/fixtures/claims/claims/Defaults.java) cover both paths.
- **Final pass** The fix also refused code that only keeps the default until its caller names a charset, as the stream builders of Commons IO do. Beside ten CPIO sides this lost 20 recorded answers. From `5482ea1a9ffc` on, the checker carries the default as a reference that it knows nothing of, and refuses whatever depends on which charset it is. The controls hold eleven such ways and four that do not depend on it. All 30 answers came back in tries.

### VF-166: equivalence could hide the sign of a floating zero

- **Status** closed by `45fbc1e9c687`. [Repeat on the corrected checker](jobs/2026/12/25/20261225-185434-confirm-all-ten-cases-on-the-final-strea-36442fac09f9.json) at `3faa65e6fef1`.
- **Raised** on 2026-12-25 on vm-1. [Independent cases](jobs/2026/12/25/20261225-181943-build-the-baseline-checker-for-the-ten-v-42c573eb5015.json) on `9ad09ed1b58c`.
- **Found** The JVM exposed different bits for both widths, yet the harness accepted equality of positive and negative zero. Default comparisons now use canonical bits for scalar results, array cells and fields. Two NaNs still agree.
- **Scope** The generated code also used integer loads on floating arrays. `3faa65e6fef1` corrects the loads and stores. Recheck older equivalence proofs with floating-point observations. The [paired test](../lib/tests/pairing.rs) also compares distinct NaN payloads.

### VF-165: shortening a large array witness could abort the checker

- **Status** closed by `4af140cf348a`. [Repeat on the corrected checker](jobs/2026/12/25/20261225-185434-confirm-all-ten-cases-on-the-final-strea-36442fac09f9.json) at `3faa65e6fef1`.
- **Raised** on 2026-12-25 on vm-1. [Independent cases](jobs/2026/12/25/20261225-181943-build-the-baseline-checker-for-the-ten-v-42c573eb5015.json) on `9ad09ed1b58c`.
- **Found** The length search read a SAT model after arithmetic alone had answered. At a bound of 100,000 the process aborted. At 2,147,483,647 it reported 1,073,807,360 elements. The search now obtains a satisfying SAT model before reading its lengths.
- **Scope** The [CLI regression](../lib/tests/claims.rs) requires exit 1 and an open result naming 70,001 elements at both bounds. An abort provided no verdict.

### VF-164: a later loop could keep two changed arrays equal

- **Status** closed by `c7c38a930f11`. The paired checker now records a write when a named array’s contents change or lose their name.
- **Raised** on 2026-12-25 on vm-1. [The first comparison](jobs/2026/12/25/20261225-173210-read-the-second-loop-comparison-as-text-b471af42f4f4.json) used `6c7153f3e345`. [The repeat](jobs/2026/12/25/20261225-173212-compare-the-corrected-array-summaries-wi-19d40416eaec.json) used `30374af398da`.
- **Found** in a synthetic pair. Both versions fill a table of 256 integers in the same loop. In a second loop at index 50, one stores 1 and the other stores 2 into cell zero. The JVM returned those different values for x = 0. The first checker verified equality in strict mode. It reused the name for the contents of the first loop because the individual cells were already unknown. The corrected checker refuted equality at x = 0.
- **Scope** covers paired comparisons past the unwind bound. The 2,267 stateful I/O measurements are single-side properties. None used the paired rule. Recheck an older paired proof if a later loop can change an array whose contents were shared after an earlier summary. The checker from before the brief, `0dad3736c209`, has the same error, and so has proof-01's at `33ad3c1a1011`. The regression is in [pairing.rs](../lib/tests/pairing.rs).

### VF-163: a boolean array could pass for a byte array

- **Status** closed by `9871ab90a1b8`. The [repeat on the corrected checker](jobs/2026/12/25/20261225-174441-recheck-both-false-array-claims-against-2a67e05c0472.json) refuted both this claim and the two-loop claim in strict mode.
- **Raised** on 2026-12-25 on vm-1. [The earlier checker](jobs/2026/12/25/20261225-173940-check-the-component-type-of-a-new-array-8acca23436d1.json) at `30374af398da` verified that `System.arraycopy` from a freshly allocated boolean array to a byte array could complete normally for every length from 0 through 100,000. JDK 21 and 25 threw `ArrayStoreException` at 0, 1 and 100,000. The repeat refuted the claim at zero.
- **Found** in the [decoder](../lib/src/classfile/bytecode.rs). The arrays use the same load and store instructions, but `newarray` operands 4 and 8 denote different component types. Both the native checker and interpreter now retain that distinction. [Lengths.java](../lib/tests/fixtures/claims/claims/Lengths.java) covers a valid boolean copy and a rejected mixed copy.
- **Scope** includes code that observes the type or representation of a newly allocated boolean array, including through callees. Recheck older proofs on this route. The registered stream callers contain no direct boolean array allocation. That check alone cannot exclude allocations in library or JDK code.

### VF-162: a proof under `--gaps assume` could take a returned object for one of exactly its declared class

- **Status**: closed 2026-12-24 by `7ca240dcf7cb`. No recorded answer rests on it.
- **Raised**: 2026-12-24 on `claude-vm` by the brief [`proof-03-stateful-io`](../llm-dlc/loops/proof-03-stateful-io-results.md), while looking for relatives of an error in its own new code.
- **Found**: under `--gaps assume` the checker makes up what a JDK call without a model returns: an object of the declared class or of any class below it. Where such a path met one that had made an object of just that class, `Engine::alike` ([`mod.rs`](../lib/src/bmc/mod.rs)) compared class and fields and left out whether the class was only assumed. The two became one object of a known class. For a method declared to return `Object`, the checker then proved that the result is no `Comparable`, although a JVM returns a `String`. The error is in the checker from before the brief, `0dad3736c209`.
- **When it could happen**: only under `--gaps assume`, and only if the checker joined the two objects. By default it does that after 1,024 paths. The strict mode refuses such a call, so no strict proof is affected.
- **Evidence at review.** No dependency found. Each of the 2,267 available stateful I/O checker outputs says `strict` in both `search` and `stated`. In `lib/benchmark/results.json`, the 16 native or auto verifications listing assumed gaps have constructor, void-method or invokedynamic gaps only. Ten report zero merges and six omit the count. The eight such verifications in the earlier benchmark receipt (`20261106-094317-benchmark-corpus-step-5a-both-engines-un`) have zero merges. The two archived native `gapMode: assume` example records (144 and 145, jobs beginning `20261106-025930-example-`) also report zero merges. Their current example records say strict. A refusal suggesting the option and assumptions about the JVM environment do not establish that a reference return was assumed.
- **Fixed by**: two objects are joined only if both classes are known or both are assumed. [`tests/heap.rs`](../lib/tests/heap.rs) has the returned object in both orders, next to what a JVM says. [`random_programs.rs`](../lib/tests/random_programs.rs) now holds the checker to small generated programs whose answers a JVM gave.
- **Not covered**: the random programs don't use `--gaps assume`.

### VF-161: the checker's own interpreter could confirm or reject a counterexample that a JVM treats otherwise

- **Status**: closed 2026-12-24 by `143bf1214e08`.
- **Raised**: 2026-12-24 on `claude-vm` by the brief [`proof-03-stateful-io`](../llm-dlc/loops/proof-03-stateful-io-results.md).
- **Found**: a counterexample is replayed in the tool's interpreter, or on a JVM where the interpreter can't run it. Two of the interpreter's answers were not a JVM's.
  - **Large arrays.** It threw `OutOfMemoryError` for every array over 2^24 elements. A program that allocates one was then said to throw, whatever memory its JVM has. HotSpot 21.0.13 and 25.0.5 refuse only the two lengths 2,147,483,646 and 2,147,483,647 always.
  - **Characters.** `Character` and the case-insensitive comparisons of `String` were answered from Rust's Unicode tables. Over the 65,536 units they differ from JDK 25.0.5 on 365 for `isDigit`, 957 for `isLetter`, 2,153 for `toUpperCase` and 8 for `isWhitespace`. The last are partly ASCII controls, such as U+001C.
- **What it could affect**: a replay, and a contract derived by running the interpreter over characters. A proof never uses the interpreter, and the checker has the JDK's own tables. So a wrong answer could confirm another tool's false counterexample or reject a true one of the checker's. All 70 recorded replays give the same answer after the fix.
- **Fixed by**: the interpreter leaves both to a JVM where it can't know the answer: arrays over 2^24 elements, and characters from U+0100 on. Below that it gives the JDK's answers. If the statement assumes that there is enough memory, a JVM that runs out of it during a replay shows nothing. Tests in [`claims.rs`](../lib/tests/claims.rs) compare with a JVM.
- **Not checked**: whether an older derived contract covers characters from U+0100 on. Deriving it again now says so by stopping there.

### VF-160: the checker's own interpreter could confirm a false counterexample about a set or a sorted map

- **Status**: closed 2026-12-24 by the commit that adds this entry. No recorded answer rests on it.
- **Raised**: 2026-12-24 on `claude-vm` by the brief [`proof-03-stateful-io`](../llm-dlc/loops/proof-03-stateful-io-results.md), while it admitted the JDK's own `TreeMap`.
- **Found**: two versions can be equal and yet be reported as changed, "replayed in the interpreter". Both causes are in the checker from before the brief, `0dad3736c209`.
  - **Listing.** The interpreter kept a `HashSet`, a `TreeSet`, a `TreeMap` and what `Set.of` and `Map.of` make in the order in which the elements came, and listed them so. A JVM lists the first by hash, sorts the next two, and orders the last two by a number it draws at its start. One version put `c + 2`, `c + 1` and `c` into a `TreeSet` and returned the first, the other returned `c`. The answer was "before 2, after 0". A JVM gives 0 for both.
  - **Comparing.** The results of two versions are compared as text. Two equal `HashSet`s that were filled in another order had different texts, `[0, 1]` and `[1, 0]`.
- **When it could happen**: for a counterexample found by JBMC, whose stubs return anything, or past an invariant. The checker's own engine refuses these collections or runs the JDK's code. It proves the two `HashSet` pairs equal, so the two engines contradicted each other.
- **What rests on it**: nothing that is recorded. Where a result names such a collection beside a replay, the strict checker had refused the call, or the counterexample is about numbers alone. All 70 saved replays give the same answer after the fix.
- **Fixed by**: `TreeSet` and `TreeMap` run as the JDK's own bytecode, as `HashMap` already did. Of the others the interpreter refuses to list two or more elements, and a JVM is asked instead. What doesn't depend on the order is still answered. For the comparison, a set's elements are put in one order. [`values.rs`](../lib/tests/values.rs) compares 18 calls with a JVM, and the texts of equal sets. The four pairs that were reported as changed no longer are.
- **Not covered**: a behaviour contract still shows a returned `HashSet` in the order its elements came. It would report a change if only that order changes.

### VF-159: a counterexample made smaller could be an input on which the claim holds

- **Status**: closed 2026-12-24 by the commit that adds this entry. No recorded input is affected.
- **Raised**: 2026-12-24 on `claude-vm` by the brief [`proof-03-stateful-io`](../llm-dlc/loops/proof-03-stateful-io-results.md), from a test of its own.
- **Found**: `prove` and the regression check make a counterexample smaller by running smaller inputs in the interpreter. All of them ran on one machine, whose static fields kept what the runs before had written. `lo.L.callee(n)` calls a method that sets a static field on its seventh call. The claim `result == 0` was refuted at `n=7`, and then `callee(n=0)` was reported, with the outcome 0 that the claim asks for. The checker from before the brief, `0dad3736c209`, does the same.
- **What it could affect**: only which input is shown. The verdict was right, because the input found first was run on a new machine.
- **What rests on it**: nothing that is recorded. 825 recorded counterexamples were made smaller. Of the 729 that keep an outcome, each breaks its claim or tells the two versions apart. The other 96 are of contracts and keep none.
- **Fixed by**: the smaller input is run once more on a new machine. If the claim holds there, the search is repeated with a new machine for each input. [`loop_countermodels.rs`](../lib/tests/loop_countermodels.rs) asks for the least input of 15 such programs.

### VF-134: seven of proof-backlog-stages-2-3's eight pilot project reviews fail staging and land unstaged

- **Status**: closed 2026-12-25. All seven reviews are published. Each passed the check that had refused it. **Nothing is left to publish.** The cause was found and fixed on 2026-12-23 (`0900dc46c241`).
- **Raised**: 2026-12-15 by the watcher, at the end of proof-backlog-stages-2-3's domain phase (Codex gpt-6.3-astra at max, product session `dace6fcc`), prepared tip `b1667b57ad1a` ("Seal wave B and the final proof backlog scorecard").
- **Found**:
  - **Why the watcher staged them.** The run's client (Codex's automatic approval review) refused `brief_queue.py project-publish --stage`, reading staging as the watcher's. The writer accepts staging only from the producer's private workspace (`writer_staging.current` refuses the watcher checkout). So, with the user's authorization and after the run had ended, the watcher ran `project-publish URL --revision FIX --assessment KEY --stage` from the run's workspace, `foundation-domain-streams`.
  - **One staged.** S11, Agrona #385 (`backlog-s11-v1`), staged (state `reported`). So did the two Jackson Core reviews (R01, R02), during the run.
  - **Seven refused.** S01 Commons Lang #1749, S02 Commons Collections #704, S03 Commons IO #932, S08 Commons Lang #1733, S09 Commons Lang #1718, S10 Commons Lang #1758 and S12 Spring Boot #52557 each failed with "finite JVM evidence does not match the caller in its job source". The check is `project_review.current_public_caller`: each digest an attempt's `observations.json` records for its inputs (and its `comparison.json`) must match the file in the assessment's public asset, or that file at the job receipt's `sourceCommit`. For each of the seven, at least one matches neither.
  - **What sets them apart.** The seven used each project's own generated public job (the results page, *Frozen pilot*). S11 used its predecessor's resolution adapter and retained inventory. Two explanations, not told apart: a caller or comparison changed after its job ran, so the evidence does not bind the current caller; or the check cannot read the generated job's source commit.
  - **The user's decision (2026-12-15).** Land without them and take this up in a follow-up brief, as before. The grades, the results page, the roster and S11's review land. The seven stay unstaged, and staging cannot run once the prepared commit is on the line.
  - **The cause** (2026-12-23). Neither explanation was right. The registered `comparison.json` of the seven spells a character as `\u2019`. The worker loaded the file, wrote it again with the character itself, and recorded the digest of that copy. The registered file in that form gives the recorded digest in 7 of 7 cases. The worker now copies the registered bytes, and the checks accept the earlier form of the same document. No job has to run again.
- **Published** on 2026-12-25 between 04:00 and 04:03 UTC, by the watcher from the integration checkout:

  | | Review | Commit |
  | --- | --- | --- |
  | S01 | [Commons Lang #1749](projects/apache/commons-lang/1749/1a7ffb62400e6d7a666943de7f0c81d218ea7d0c-98dc24990bf93234cf63ed5c5dd43a4f07847baa/assessments/backlog-s01-v1/review.md) | `bab67c2ed5` |
  | S02 | [Commons Collections #704](projects/apache/commons-collections/704/b219ccbe7b95250abd3ba3143edf340b7fad1943-6171ecbb1dc89f3e2d3bae659b6364995fbc6027/assessments/backlog-s02-v1/review.md) | `5bf89a2319` |
  | S03 | [Commons IO #932](projects/apache/commons-io/932/841736875c179084964a688753c3857003e709a1-8b35938f980905e35a0f5274d0afaf5f2d5e2bd9/assessments/backlog-s03-v1/review.md) | `5498c15adc` |
  | S08 | [Commons Lang #1733](projects/apache/commons-lang/1733/c3e09d34864d434ad671944d693d67ee07206cfc-aafee70bfdfc7617ed509b54e3971441a3a5f57d/assessments/backlog-s08-v1/review.md) | `7de3a0918a` |
  | S09 | [Commons Lang #1718](projects/apache/commons-lang/1718/034fea0a8d8b87cd3bacdf52334186d3ec74aa97-3e50a7f9cf103357d781483d41ec9c9386e69e9d/assessments/backlog-s09-v1/review.md) | `2c01280434` |
  | S10 | [Commons Lang #1758](projects/apache/commons-lang/1758/e0394dccff43d878051c7cbcbf3255b47858a439-4c83821cf01bfd13314ffb6a026b9c2e96fd2b63/assessments/backlog-s10-v1/review.md) | `856a3c4353` |
  | S12 | [Spring Boot #52557](projects/spring-projects/spring-boot/52557/7c1bef5e4d7d74642eca5defe24beec37f57810f-9ef5b48b9a077778763fc95224136c3aec843144/assessments/backlog-s12-v1/review.md) | `807b72af29` |

  S10 brought one new result into the [list](review-candidates.md), the remaining defect `S10.5`. It is judged in its case, as the same thing as `RC-2d1cca9756`.
- **Tracked in**: [`llm-dlc/loops/proof-backlog-stages-2-3-results.md`](../llm-dlc/loops/proof-backlog-stages-2-3-results.md) (*Final scorecard*, its Delivery row) and the roster's `backlog-s01` to `backlog-s12` rows.
- **Closed when**: the seven reviews are published with matching receipts, or recorded as superseded by later jobs. The first holds.

### VF-113: remaining-defect claims in published reviews are not triaged

- **Status**: closed 2026-12-25. All 140 results are judged, and `review_candidates.py list --open` names none (`toJudge` is 0). The last one, `RC-f9513f7408`, was recorded in `9b09bb794e`. It is no defect of another project: it is the decoder that our own Example 341 gets wrong on purpose.
- **How it stands** (2026-12-25). What follows below is the history of the sorting. The [generated list](review-candidates.md) has the state of today.
  - Of the 140, 47 show something a caller can see go wrong, 4 are a question to the maintainers and 89 hold nothing to report. `python3 factory upstream` lists 35 things that the user can file: 23 from these results (20 reports and 3 questions), and 12 that were noticed beside the claims and are not in this list.
  - **The count to go by** is `toJudge`, or the lines that `review_candidates.py list --open` prints. The `states` in the summary under them say what was known before the judgments. Their 139 `to-classify` was read as 139 open claims when this round was planned.
  - Not results, so nothing is judged for them: 25 questions that the plans asked, each in a pull request that has a judged claim, and 4 predictions that no JVM has observed (Kafka #24425 `q5` and `q6`, Parquet #3950 `q5`, JUnit #6046 `q5`).
  - A new result is judged in its case with `python3 factory result judge`. That command took the place of `classify`. It refuses a comparison that is no pull request, such as the one of Example 341, which still takes `preview` and `record`.
- **Raised**: 2026-12-04 by the advisor, at the user's request, after the user asked about the Jackson Core findings. The register VF-065 had gained no entry since 2026-11-26, though the Proof Workflow had published reviews with defects in them.
- **Found**: the newest published review of 49 cases, from 2026-11-26 on, holds 71 claims with the role `Remaining defect`, each a registered prediction of a defect, mostly observed on the original JVM at both pins. In 29 the parent's and the merge's predictions differ (a candidate regression, or an intended change). In 36 they're the same on both revisions (a defect the PR left in place). Six have another shape. The reviews' headlines say "covered" or "open", and none of the claims reached VF-065 until entries 30–32 (Jackson Core #1818, #1693 and #1695). Count them again from each case's newest `review.json` (`claims[].role`). The 29 that differ are in Commons Collections #696 and #731, Commons Imaging #551, Commons IO #874, Commons Lang #1758, Log4j #4420, Lucene #16139 and #16271, AssertJ #4280 and #4423, Jackson Core #1693, #1695 and #1818, Jackson Databind #6453, #6454 and #6462, Guava #8882, Logback #1051, #1052, #1072 and #1077, Resilience4j #2507 and Vavr #3353.
- **Also open on 2026-12-04, outside those claims**:
  - two maintainer questions: Maven #12744 (the PR description keeps a nonmatching packaging profile; the merged transformation drops it) and Commons Imaging #551 (whether the list budget includes the 24-byte allowance decides whether admission at capacity three is a regression);
  - Micronaut #14581's merged revision threw `RuntimeException` in all three caller claims, unexplained and more likely the harness.
- **The work**: classify each claim as one of:
  - a regression introduced by the merge;
  - a defect the PR left in place;
  - a harness or fixture artefact;
  - intended or documented behaviour;
  - a question for the maintainers.

  Each classification carries its evidence link. Start with the 29 that differ. Each confirmed upstream defect becomes a VF-065 entry with a minimal public-API reproduction, ready for the user to file. Nothing goes outside the repository: the user files, or decides not to.
- **The list to work from** (2026-12-04, the run `in-the-loop-review-defect-register`): [`review-candidates.md`](review-candidates.md), generated from every published review and rendered again by each landing; `python3 llm-dlc/tools/review_candidates.py list --open` prints what nobody has classified. It reproduces the count above from the records (71 claims in 49 pull requests: 29 differing, 36 the same on both revisions, 6 that no JVM observed), and adds what the count did not have: three maintainer questions (Maven #12744, Commons Imaging #551 and Resilience4j #2507, whether repeated `build()` on a configured builder is supported), and six claims whose fix side did not bear out its prediction (Micronaut #14581's three, JUnit #6281's `q1` and `q2`, Commons CLI #443's `all-padding`). 80 candidates in all. Record each result with `review_candidates.py classify ID --as KIND --why TEXT --evidence LINK`, and here.
- **Decided so far** (13 of the 74 that were observed or asked; the 6 unobserved predictions have nothing to classify until a JVM observes them):
  - **In the register, by entries 30–32 of VF-065** (the advisor, 2026-12-04; nine candidates): Jackson Core #1818 `q6` and `q7` regressions and `q5` left in place (entry 30); #1693 `q8` a regression and `q7` left in place, #1695 `q6` and `q5` regressions, `q5` pending whether a throwing release is a supported configuration (entry 31); #1693 `q9` and `q10` are in entry 32 with no classification recorded, since the entry leaves their intent to be checked before reporting.
  - **A harness or fixture artefact**: Micronaut #14581's `metadata`, `schema` and `control`, which threw `RuntimeException` on both revisions in the first assessment. The later assessment `processor-path-1` registers that failure as its missing-dependency control (the processor path without org.jspecify's annotations) and observes it on both revisions, while with the path complete the same histories return their values. The first run kept no cause chain, so this rests on the later assessment reproducing it. [Review](projects/micronaut-projects/micronaut-core/14581/e63b92c178b05bc16a590bf53d94937ab1c5e91b-d9ef39aeed1a3c93a04a664b705a77eaedc52057/assessments/processor-path-1/review.md)
  - **A defect the pull request left in place**: Logback #1077 `q5`. Its two observations differ (`…|false|miss`, then `…|false|1,7`), which put it among the regression candidates, but by the claim's own statement the defect it registers is the generic regex missing the real file name, the `false` that is the same on both revisions; what differs is the fixed-date regex matching on the merge, the pull request's fix at work. A differing observation is not yet a regression: one observed string can carry the defect and the fix. [Review](projects/qos-ch/logback/1077/c74b5f592959c2df6740b3a3cf1c951f561d02b3-a82d3fa6e3a928a81bf01e0639c45feb362a203a/review.md#remaining-defect--q5)
- **Still to classify on 2026-12-04: 61.** 25 were regression candidates on a merged revision and came first on the page: the 23 `Remaining defect` claims that differ and are neither in the register nor classified, and JUnit #6281's two, where the merge recorded `[A-in, A-out]` and the plan predicted `[A-in, A-out, after]`. Then 32 `Remaining defect` claims the same on both revisions, Commons CLI #443's `all-padding` (an open pull request; the JVM refuted the property at five inputs on the parent and three on the submitted revision), and the three questions. Beyond the thirteen above, none was classified by the run that built the list: telling a regression from the change a pull request intended takes the project's own documentation, its tracker and a reproduction on a release, which is this entry's work.
- **Closed when**: `RC-f9513f7408` is recorded, so that `list --open` names nothing. The other half was done before: publication lists such claims and regressions in a review's first lines and as register candidates by itself (VF-117).

### VF-156: after a partial commit in a merge, a file you moved away can come back

- **Status**: closed 2026-12-25 by round ink-6. Two tests make both steps, and the old file stays deleted.
- **Raised**: 2026-12-24 by in-r in the review of the monitor fixes. INK (session `d47ff0bb…`) repeated it in a throwaway repository and found the second step below.
- **Found**: the working copy is a merge in progress, and you move a file that the other side has added or edited. `sync.py commit --only` treated the two ends of the move as two files.
  1. **The commit took half of the move**: the new file with the other side's text, under your message. The old file's deletion was held back.
  2. **The next commit of the whole merge brought the old file back**, on disk too, and said nothing. Once the new file is committed, `jj diff` takes the missing file for one that moved there, and names neither.
  3. **It could also take a file off the line.** If you moved a file of the line onto one that the other side had added, its deletion was committed and the new file held back.
- **Decided by the user on 2026-12-25**: in a merge, `--only` keeps the two ends of a move together, so that both are held back and named.
- **How it is built**: both ends are held back and named if one can't stand on the line alone, or if only one is named. They are committed with the merge. If both are named and nothing of the other side is in them, the move is committed whole, as before. INK built that last case on its own reading and asked. The user confirmed it on 2026-12-25. Holding it back too would make a commit with such a move wait for somebody else's open merge in a shared checkout.
- **Fixed** in [writer_commit.py](../factory/landing/writer_commit.py): `beside_merge` holds both ends, and `unnamed_deletions` compares the files of the merge with those of its parents, so a deletion that jj doesn't name is committed, or held back and named.
- **A copy is a file of its own.** `--only` commits it, with the other side's text in it, and its original stays. If the original is deleted later, that is a change of its own: `--only` holds it back and names it, and the whole merge commits it. A file that moved to two names is one move and one copy.
- **What stays**: jj pairs files by how alike they are. A file that was moved and mostly rewritten counts as one deletion and one new file, and `--only` can commit the new one alone. The old one stays deleted. The other way round, a file that somebody else deleted can hold a new one of yours back in a merge, if the two look alike. The message names both, and nothing is lost. The older `--only`, for a repository without the commit writer (`beside` in [sync.py](../factory/older/sync.py)), is unchanged.
- **One change also reaches commits without a move**: a file with a letter such as é in its name can now be committed. Before, the writer refused it in any commit, because it wrote the name in a form that jj doesn't read. A held move can bring such a name into a commit that didn't ask for it, so the merge needs this. The user agreed on 2026-12-25 that ordinary commits take such names too.
- **Otherwise a commit outside a merge is unchanged**: old and new code made the same 35 calls to jj and Git in five cases, moves and copies among them. A merge without a move takes two or three more calls and gives the same commit. Outside a merge `--only` still takes one end of a move if only that one is named.

### VF-157: a stop didn't reach two runs for hours, and their newest work was only in scratch

- **Status**: closed 2026-12-25 by the commits of round spy-3, the last of which adds this line.
- **Raised**: 2026-12-25 by the advisor, at the user's request. SPY (session `98159796…`) builds the fixes, sp-r reviews them.
- **Found**: proof-01 and proof-03 (Claude Opus 5.6 at effort `max`) were still in their first cycle after 33 hours.
  1. **A stop waited for the end of the cycle, which didn't come.** A cycle ends when the agent ends its turn. At its compaction point Claude Code compacts and goes on in the same turn. What was left was to kill the turn together with its builds. **Fixed**: the loop gives Claude Code a hook for each cycle, and `single_run.py stop` reaches the agent through it after its next tool call ([conductor.py](../factory/briefs/conductor.py), `STOPPING`).
  2. **The watcher was asked at few compactions**, only at one with no commit since the last. Until 11:45 UTC that was 3 of 19 for proof-01 and 11 of 26 for proof-03. Its `stop` killed the turn. **Fixed**: every compaction during a turn asks, and `stop` works as in point 1 ([compaction_watch.py](../factory/briefs/compaction_watch.py)). Of the 143 compactions that past runs recorded, 44 asked. All 143 would now ([replay](../replays/compactions/component.py)).
  3. **Nothing kept a run's scratch.** What an agent has only there is lost if the folder is. Both agents had also chosen a folder of their own, as `CLAUDE.md` allowed. **Fixed**: the loop copies the run's `TMPDIR` into a private folder of the proof storage, at each compaction, at the end of each turn and before `stop --now` ([scratch_copy.py](../factory/briefs/scratch_copy.py)), and `CLAUDE.md` says that only this folder is copied. On the scratch of the two runs (35,378 and 70,973 files) a first copy took 14 and 24 seconds, the next one under a second, and a restored copy was identical.
  4. **Nothing said that scratch held newer work.** proof-03 had last committed 8 hours earlier. About 3,800 changed lines of its checker were in two scratch copies, and its workspace was clean. **Fixed**: each copy of the scratch is compared with the last commit ([scratch_newer.py](../factory/briefs/scratch_newer.py)). The questions, `status` and the handover name the folders with newer work, with the lines and how long ago they were changed. On proof-03's scratch it finds `dev2` (3,483 lines) and `dev3` (3,789 lines) in about a second. It warns and blocks nothing. It misses a small copy under another folder name in which nearly every file was changed: seen in a trial, where the names alone were left as evidence, and results have equal names too. The copy of point 3 holds it all the same.
- **Point 1 was tried** on 2026-12-25 with three made-up runs on Haiku 5.5, stopped in the middle of their work. Each was told within a second, committed what was tested, wrote down the rest and ended its turn after 15 to 27 seconds. The run was over after 45 to 71 seconds, with its compaction and summary and status 0.
- **Not covered by point 1**: agents of Codex and Antigravity. `stop` says so, and their cycle ends by itself as before. Codex 0.180.0 does pass such a text on to a running turn, but it only runs hooks that a person has trusted, and none are in a run's workspace (tried offline against a made-up model server).
- **Points 3 and 4 were tried** in the same way with a run that worked only in its scratch. After `stop --now` its scratch folder was deleted, and the copy gave every file back. `status` and the handover named the folder in two of three trials. The third is the case that point 4 misses.
- **Checked again 2026-12-26** in [round ink-10](../llm-dlc/loops/ink-10-stopped-review-guards-results.md#vf-157): quick tests now cover a stop at the next compactions and the order of the copy. The small fault they left, that `cycles +0` took a stop from the agent, was [repaired in round ink-11](../llm-dlc/loops/ink-11-limit-and-stop-results.md#only-more-work-takes-a-stop-back) the same day.

### VF-154: `itl why` and the backup miss some of what the shared history knows

- **Status**: closed 2026-12-25. The four regression cases pass. The first two were reproduced on `471939673256` before fixing the reader.
- **Raised**: 2026-12-24 by SPY (session `98159796…`), at the user's request. Each limit was tried with the installed `itl` (`61bfa4b848a5`), in a throwaway home, and with a build of the faster write path (`d8067176704f` with its reviewer's changes), which behaves the same in the first three. Its next revision, `6434719c4712`, changes nothing in the code behind them.
- **Found**:
  1. **`itl why COMMIT` stops if Git no longer has the commit.** It says "Git commit history unavailable locally" and ends with exit code 2, although `itl work list --key commit=COMMIT` still finds the landing. Only a commit that this checkout's own history has seen gets an answer. The shared history isn't asked ([report.rs](../engine/cli/src/report.rs), `Selection::commit`).
  2. **A tool call that still waits in another checkout looks like an unknown one.** A hook puts its event into the queue of its checkout, and the queue is saved after the turn. `itl why` saves the queue of its own checkout first and doesn't look into the others. Until then it says "none of the N journals here has it so far" ([shared.rs](../engine/cli/src/shared.rs), `Leads::find`).
  3. **For a session that worked in two checkouts, `itl why` could name the wrong turn.** It took the first history that has the session, its own before the others, and counted the turn from that one alone. In the trial a turn had been broken off in the first checkout, and the commit was made in the second one. Asked in the first, the answer was the broken turn with its 4 tool calls. Asked in the second, it was the right one ([named.rs](../engine/cli/src/named.rs), `sessions`).
  4. **The backup barely compared a shared history with its last good copy.** It only compared the number of entries, so another history with as many or more passed, and then counted as the last good copy. **Fixed on 2026-12-25** ([backup.py](../factory/services/backup.py), `closing`): the entry that ended the last good copy has to be at the same place, also if `itl work pack` has compressed that part since. This needed no change in `itl`. It was tried with journals that the installed `itl-d871f7926927` wrote, packed and restored. A copy from before `itl work upgrade` is not compared. No good copy on either disk has that older format any more, and the one journal that was switched goes on from the files which the switch had set aside (compared by hand on 2026-12-25).
- **Effect**: an answer that is missing or, in the third case, wrong. No record is lost, and `itl work` itself reads everything.
- **Point 1** is covered by [why_can_find_a_full_commit_only_the_shared_journal_knows](../engine/cli/tests/work.rs). A full ID absent from Git and local history now shows the shared landing and its request. Unknown IDs still fail and missing Git facts stay explicit.
- **Point 2** is covered by [a_call_waiting_in_another_checkout_stays_pending_until_its_own_hook_writes_it](../engine/cli/tests/agents.rs). The remote queue stays byte-identical. A matching start in a different repository is ignored. After normal capture the same query gives one inspectable call. Replay of the saved pending answer stays pending.
- **Point 3 checked on 2026-12-25** in [the two-checkout regression](../engine/cli/tests/agents.rs), `same_session_in_two_checkouts_leads_to_the_committing_turn_from_either`. The original reader selected the first checkout's interrupted history. Both checkouts now identify the second turn and its single call. A verified writer receipt fixes the cutoff even when a later command runs. Without a receipt, the reader compares timing evidence and leaves competing candidates unresolved.
- **Point 4** is covered by [test_a_shared_journal_that_was_replaced_is_a_problem_however_many_entries_it_has](../factory/test_backup.py). Point 3 landed in `a99cc0454de4`.

### VF-143: `itl agents` can report a recording that has stopped, and lost events leave no mark

- **Status**: closed 2026-12-25. Each closing condition is met.
  - **Hooks that are switched off** (point 1): `itl agents` says when it last heard from each running session, counts those that have been silent since their start, and names a setting that switches all hooks off. `the_switch_changes_only_its_own_lines_and_shows_which_sessions_it_misses` in the [agent tests](../engine/cli/tests/agents.rs) holds it (since `5cf45877380a`).
  - **Lost events** (point 2): a full disk, a message that breaks off, a hook that the client stops and a full queue each leave a mark in `itl agents` and a gap in the history (`an_event_that_gets_lost_leaves_a_gap_whatever_the_cause`, same file, since `1b0561dc1327` and `65a48d0a1c0c`).
  - **What leaves no mark, and stays so**: a hook that never starts, for example because `itl` is missing or broken, a disk on which not even an empty file fits, and a power cut at that moment. None of our programs runs then, or nothing can be written. `ITL_HOOKS=off` and another `XDG_STATE_HOME` are somebody's choice. [The guide](../engine/local/README.md#the-queue-for-agents) says so.
  - **The old hooks** (point 3) stay until [VF-145](#vf-145-the-old-recording-hooks-stay-until-this-repository-has-fully-moved-to-itl-agents), and [their guide](../llm-dlc/native-sessions.md#what-each-provider-can-report) says what their results are worth.
  - **The cost of a write** (point 4): since `a4dc4e1f36a0`, in use as `itl-d871f7926927` since 2026-12-25, a write reads some rows and the last group instead of the whole history. Only if the rows are gone or damaged, the next command reads everything once to make them again. Measured with that version on made-up histories in both formats: one write read about 40 to 60 KB at 1,000 events and at 300,000, while a full check grew from 1 MB to 282 MB (459 MB in the second format). Now and then a write puts rows together in a larger table after its answer is out, here up to 5 MB. `with_its_rows_an_unrelated_write_does_not_replay_the_history` in the [lookup tests](../engine/local/src/lookup/tests.rs) writes beside an old group that nobody can read any more. For many programs at once there is `a_crowd_of_programs_hears_what_became_of_each_event` in the [tests of the shared work](../engine/cli/tests/work.rs) (since `532aa35ae5be`). Of 60 writes by 12 programs at once, the second format took all in 0.13 s. In the first, 1 was refused after waiting its two seconds, against 14 on 2026-12-23. A hook loses nothing by that, since its event stays in the queue. `itl pick`, `itl link` and some options of `itl run` [still replay the history first](../engine/local/README.md#what-a-write-checks).
- **Raised**: 2026-12-23 on `claude-vm` by the queue advisor (session `e61d882b…`), from reading the Claude Code integration that landed as `aa3b502e79c0` (series tip `25ae08536e53`) and its independent review. No test was run. Points 1 and 2 come from the code and have not been reproduced. Points 3 and 4 are measured.
- **Found**:
  1. **The status can say "all recorded" when nothing arrives any more.**
     - `show` in [`agents.rs`](../engine/cli/src/agents.rs) counts a running session as recorded once any event of it was ever stored (`reported` in [`hooks.rs`](../engine/cli/src/events/hooks.rs)). If hooks are switched off later, or later events are lost, the session still counts.
     - It checks that the settings contain the hook. It does not check whether they also switch all hooks off (`disableAllHooks`). A session that never sent anything gets the advice to restart, which cannot help then.
  2. **A lost event leaves no mark.**
     - Once 10,000 events wait, `observe` drops each new one without a count. A full disk, input above 64 MiB and a hook that the client stops after its 5-second limit are just as silent.
     - After the queue has drained, neither `itl agents` nor the history shows that something is missing. The history does get a gap when a session's start is missing, but not for this.
     - It needs a history that stays unwritable for long. One busy session made 715 tool calls in 24 hours, roughly 1,500 events. Four like it would fill the queue in under two days (an estimate).
  3. **The Python hooks in use until then do not know what succeeded.**
     - In the default checkout's journal, 632 of 639 finished tool calls from `native/claude` have the status `unknown`, and none of the 1,525 events has a turn (exported 2026-12-22).
     - [`native_events.py`](../llm-dlc/tools/native_events.py) reads `turn_id` and an `exit_code`. Claude Code sends `prompt_id`, and reports a failure through a hook of its own. The Rust reader handles both.
     - Until the old hooks are retired, these events cannot support a statement about whether a command passed, for example in a dark run.
  4. **All sessions of one checkout share one history, and each write reads it whole.**
     - A conversation belongs to the folder it started in. Here most sessions start in the default checkout, even if they work in another workspace. That journal also holds the mirror of the writer's ledger.
     - A full read takes 0.07 to 0.10 s at 47,808 events, against the hook's 5-second limit. The implementer estimates about 20 ms more per day at the current rate. So this is a trend, not a fault today. At the limit it would turn into the loss of point 2.
  - **Measured again on 2026-12-23**: a full read took about 150 ms at 62,000 events. With 12 programs writing at once, 14 of 60 writes were refused and lost. The user decides on the architecture first; the shadow recorder of [VF-149](#vf-149-the-speed-of-the-shadow-recorder-has-not-been-measured-yet) is an experiment for it.
- **Needs**:
  - Points 1 and 2 before `itl agents on` is used in this repository. They do not depend on faster writes. The status shows when each running session was last heard from, and says so if the user's settings disable hooks. One marker covers every cause of loss. `itl agents` shows it, and the history gets a gap once it can be written again.
  - Point 3: a note in the guide that these statuses are unknown, or the retirement of the old hooks.
  - Point 4: the cheaper write that [`engine/local/README.md`](../engine/local/README.md#the-queue-for-agents) already asks for, before this repository moves to the new hooks.
- **Closes when**: a test shows that a session whose hooks were disabled after its first event is no longer reported as fully recorded. Another drops events for two different causes and finds the marker in `itl agents` and a gap in the history. The old hooks are retired or their guide carries the note, and the cost of a write no longer grows with the whole history.

### VF-133: `setup.py released` looks for the git mirror under the job's empty home, so a released-inputs fallback cannot run

- **Importance**: 4
- **Status**: closed 2026-12-25 by the user: the fault in the tool is gone, and J10's result is a true answer. The condition below says that all the pins pass, and J10's fix doesn't. The four match jobs ran again that day with the same request, and each compared all its candidates:

  | Side | Result | Releases that hold the changed file | Job |
  |---|---|---|---|
  | J09, fix | passed | 4.3.0-M1, 4.3.0-M2, 4.2.2 | `20261225-020923-match-released-inputs-for-j09-of-the-set` |
  | J09, parent | passed | 4.2.0, 4.2.1 | `20261225-020924-match-released-inputs-for-j09-parent-rel` |
  | J10, fix | failed: no match | none of 4.3.0-M1, 4.2.1, 4.2.2 and 4.3.0 | `20261225-020924-match-released-inputs-for-j10-of-the-set` |
  | J10, parent | passed | 4.2.0 | `20261225-020925-match-released-inputs-for-j10-parent-rel` |

  - **Why J10's fix matches none of the four**: the 4.2 line went from the version before the fix straight to one with more on top of it. The fix changes one main source file, `FlatFileItemReaderBuilder.java` (blob `a9feb798bd`): the builder now always hands its list of comment prefixes to the reader, even an empty one.
    - 4.2.0 still has the file from before the fix (`9f43f685aa`).
    - 4.2.1 (`dd742d162d`) has the fix and a further change to the same feature: the list starts with the reader's default prefixes, and `comments(...)` replaces it where it used to add to it.
    - 4.2.2, 4.3.0-M1 and 4.3.0 share one file (`d3222779bb`). It is 4.2.1's with two changed checks around the line tokenizer and a new copyright year.
    - So none of these jars can stand for J10's fix. Without comment settings, the builder at the fix hands over an empty list, and from 4.2.1 on the default prefixes. Releases of older lines were not compared.
  - The setup's [lock and record](setups/spring-04-batch/setup-record.md) are written again from these results. The domain run of `spring-04-batch` ended without them.
- **Raised**: 2026-12-14 by the watcher, from the spring-04-batch setup.
  - Jobs: `20261214-210208-spring-04-batch-pin-released-j09-8294d25f` and `-cf469892`; the `released-j09-parent`, `released-j10` and `released-j10-parent` pins.
  - Line: `2d2ec22de2be`.
- **Found**:
  - **Why the fallback was needed.** J09 and J10 (Spring Batch 4.x, Gradle) need `io.spring.gradle:spring-io-plugin:0.0.5.RELEASE`. Only `repo.spring.io/plugins-release` served it, and that now answers HTTP 401, so their resolutions were withheld at the fetch stage (`repository-unavailable`).
  - **What failed.** Under the user's 2026-11-26 decision, the setup fell back to released Spring Batch jars (candidates 4.2.0–4.3.0) with `setup.py released` match jobs. Each crashed in under a second, before comparing anything. `git -C /run/itl-home/.cache/in-the-loop/git-mirrors/spring-batch.git diff …` exited 128: the job sandbox gives an empty `HOME` (`/run/itl-home`), and the tool resolves the mirror under `~`, where nothing is.
  - **Effect.** No request change can work around it. J09 and J10 stay withheld, and the spring-04-batch domain run goes ahead on the other cases.
- **The fix** (`28020cf491`, 2026-12-15): the runner now takes a release match for one of its own services, as it does the pin (`storage_service_step`, [`jobs/pipeline.py`](../jobs/pipeline.py)). The step runs the runner's own `setup.py` with the real home, and may read only the mirror, the keys and the files its request names. Two tests in [`jobs/test_setup.py`](../jobs/test_setup.py) hold that.
- **Closes when**: J09 and J10's released-match pins pass, and their tasks are ready or withheld for a reason in the releases themselves.

### VF-135: tests that download their own dependencies at run time cannot be made ready, so their cases fall back to jars alone

- **Importance**: 3
- **Status**: closed 2026-12-25. U16 and U18 ran all their landed tests with no network, from what setup had prepared:

  | Case | Tests run | Receipt | Resolution | Job |
  |---|---|---|---|---|
  | U16 | 281, none failed or set aside | `d23e379a2975` | `20261224-223019-resolve-d23e379a2975-u16-build-the-jars` | `20261223-233000-setup-three-builds-t-u16-landed-tests-7ac68282` |
  | U18 | 112, none failed or set aside | `ef4ed2115b09` | `20261224-232058-resolve-ef4ed2115b09-u18-build-the-jars` | `20261223-233000-setup-three-builds-t-u18-landed-tests-d95a3f47` |

  - It is option 2 below, built as `1163e09b491d`: the repository door also answers a test's own JVM, under the repositories' names ([tests that need a network](../jobs/README.md#tests-that-need-a-network)). The [setup record](setups/setup-three-builds-trial/setup-record.md) holds both cases.
  - A test that needs something other than a repository, such as a DNS server, is [VF-140](#vf-140-setup-agents-work-around-tests-that-need-the-network-where-stopping-early-and-asking-would-be-simpler)'s.
- **The user's principle** (2026-12-21): tests have no side effects, and their dependencies are set up in advance.
- **Raised**: 2026-12-21 by the watcher (session `6c5c7798…`), from the early setup of `boot-u16-u20-logging` (run `prep-boot-u16-u20-logging-3ac20591b10b`, Claude Opus 5.5).
  - Resolutions `20261215-175019-resolve-d5a1e525ea6e-u16-build-the-jars` and `20261215-175019-resolve-46a2faa50008-u18-build-the-jars` were withheld at the consumer stage.
  - The later resolutions `20261221-081243-resolve-16d87705f484-u16-build-the-jars` and `…-87fcedc0570d-u18-build-the-jars` were for `jars-offline` at level `builds`. They stopped before the build because the request hashed the files as written. Commit `6dc79e9d` corrected both pins to hash sorted JSON. Neither task retried the landed tests.
- **Found**:
  - **What the tests do.** The landed `Log4J2LoggingSystemTests` of U16 (spring-boot #50779) and U18 (#52434) carry `@ConfigureClasspathToPreferLog4j2`, a `@ClassPathOverrides` of `log4j-core` and `log4j-slf4j-impl` 2.24.3. U16's `LogbackLoggingSystemTests` has two `jbossLogging*` tests with `@ClassPathOverrides` too.
  - **Why setup cannot serve them.** Spring Boot's `ModifiedClassPathClassLoader` resolves those artifacts inside the test JVM, from `~/.m2/repository` and then Maven Central directly. It never asks the build's repository door, so the fetch run cannot see the request and the bundle never holds the artifacts.
    - Offline, all 112 such test results failed with `UnknownHostException`, already in the fetch run.
    - `skipTests` drops only whole classes, so a retry fails the same way.
  - **What the cases got instead.** Setup gave U16 and U18 a second task, `jars-offline`, at level `builds` (receipts `13cf9ce955c3`, `5163561cbb35`): the jars of both pins and the runtime closure of `core/spring-boot`, with no landed test run.
  - **The watcher's acknowledgment.** Under the user's delegation, the watcher acknowledged both withheld landed-tests jobs for handoff only (`brief_queue.py preparation --acknowledge-withheld`, 2026-12-21). The domain agent must not count any U16 or U18 landed test as seen to run. The blocked jobs stay visible.
  - **Same class as S19.** S19 of the setup-as-a-tool batch also needed the network while its test ran (`llm-dlc/loops/in-the-loop-setup-as-a-tool-brief-results.md`, *The whole batch*). [VF-076](#vf-076-a-domain-run-meets-offline-gaps-the-setup-never-resolved-and-only-a-job-that-fails-finds-each-one) covers the neighbouring problem: dependencies a domain run reaches that setup never resolved.
- **Needs**: a way for setup to provide test-time dependencies, so the test runs with no network and no side effects. Options to explore:
  1. **Static discovery.** Read `@ClassPathOverrides` (and similar annotations, such as Testcontainers image names) from the landed test sources at the pin. Add the coordinates to the readiness request, so the fetch run resolves them through the door. The offline run then serves them from a `~/.m2/repository` seeded from the bundle, which `ModifiedClassPathClassLoader` reads first.
  2. **Route the test JVM's traffic through the door during the fetch run.** Use a proxy or a host override for `repo.maven.apache.org`, or the resolver's own settings, so the door sees and records what the test asks for and the bundle holds it.
  3. **A container per test step** (Testcontainers or a network namespace). Its only egress is a recording cache or the door. A test's network use is then prepared in advance, recorded and replayable rather than refused, and anything that is not a dependency (S19's server) is reported as a side effect.
  - All three keep the rule that a test run reads only what setup prepared. None allows the network while the test runs.
- **Tracked in**: the setup record `llm-dlc/loops/boot-u16-u20-logging-setup.md` (J3, J4, J6, J8, on the setup's private line until Boot's turn lands it).
- **Closes when**: U16's and U18's landed tests reach `tests-run` offline from prepared inputs, or a product change makes such tests ready by one of the options above and a rerun of their tasks shows it.

### VF-102: a second pin job forgets the unlisted sources the first one fetched from

- **Status**: closed 2026-12-24. The user allowed the five sources (`xerial`, `grpc`, `gradle`, `netty` and `micronaut-projects`) at 18:30 UTC, with `javaparser` and `jgrapht` beside them. `python3 jobs/pipeline.py sources` lists all seven, and no source is left to answer. The bug itself was fixed on 2026-12-13 (`c2cfb292f9a7`): a second pin job keeps a source that nobody has answered. [`test_unanswered_sources_remain_proposed_after_a_second_pin`](../jobs/test_setup_hardening.py) holds that.
- **Raised**: 2026-12-03 by the brief queue's watcher, during the setup of `guided-java-pr-calibration-10` (pin jobs `20261203-170600-guided-java-pr-calib-pin-90085505` and `-997de36f`, vm-1).
- **Found**: the first pin job cloned three repositories from sources outside the machine's list (`https://github.com/xerial/`, `https://github.com/grpc/`, `https://github.com/gradle/`), and `verification/setups/guided-java-pr-calibration-10/pins.json` named them under `unlisted` (commit `38ac826d76ff`); `sync.py check` warned about each and `pipeline.py sources` proposed them. The second pin job, which pinned only the build tools once the mirrors held the revisions, wrote `pins.json` again with no `unlisted` (commit `d907e0afb1a9`): `jobs/setup.py` builds the field from what that run fetched, and the second run fetched nothing outside the list. `pipeline.py proposed_sources` reads the pins as they stand, so the three proposals and their warnings vanished although no one allowed them, and the setup agent noticed the warnings were gone without knowing why. Entry 47's setup (`verification-intake-fast-follow-10`) lost Netty's and Micronaut's the same way: its `pins.json` names no `unlisted` now. The fetches themselves were within the rule (the user, 2026-11-29); what is lost is the reminder that a person has to answer them.
- **Needs**: the pin job (or `proposed_sources`) to keep an unlisted source once fetched until a person answers it, for example by carrying the earlier pins' `unlisted` forward when it writes the file again, or by reading it from the file's history or from the mirror's own record; with a test of two pin runs in a row. Meanwhile the user's answer on the five sources: `python3 jobs/pipeline.py sources allow https://github.com/xerial/` (and `grpc`, `gradle`, `netty`, `micronaut-projects`), or why not.
- **Closes when**: a second pin run leaves an unanswered unlisted source proposed, and the five sources are answered.

### VF-115: values of review kinds are redacted by default; what was built, what the replays showed, and what is left

- **Status**: closed 2026-12-24. Everything under *Left* is done or a stated limit. Done: both lists have keyed names (1 and 3), the new wording is in `CLAUDE.md` (8), a delegated watcher's commands and records show no masked value any more (4), a log line is read as JSON does since redaction policy 12 (9), and `review accept` refuses a value that is already redacted (11). Limits that stay: what was published before stays public (2), one key a machine (5), the shared caches are made again after a change of the rules (6), and what no rule detects is published (7). The private record of values only grows and needs nothing at its present size (10).
- **Raised**: 2026-12-04 by the redact-by-default work ([brief](../llm-dlc/loops/in-the-loop-redact-by-default-brief.md), [results](../llm-dlc/loops/in-the-loop-redact-by-default-brief-results.md)), after VF-109.
- **Built** (redaction policy 10, [`specification.md`](../llm-dlc/specification.md#redaction)):
  - A value of a review kind (`public-ip`, `ipv6`, `mac-address`, `other-home-dir`, `auth-header`, `long-token`) is replaced at sealing by `[REDACTED:kind#id]`, unless an approved allow-list entry names the value. What the redactor already removed is removed as before, first.
  - The id is keyed (HMAC-SHA256 under a key in the machine's state folder, never in a commit, a log or the archive), so a marker and a proposal say nothing of the value to anyone without the key. The value of each marker is kept in the machine's private record, which is how a person is shown what they approve.
  - `check` says an unreviewed redaction in a note. No warning, no proposal and no allow-list change is needed for a commit, a landing, a checkpoint or a promotion. A proposal is for readability, and holds an id, a kind and a reason: no value and no masked value.
  - An approval keeps the value in every log sealed afterwards. A log sealed and not uploaded is sealed again before its upload, with the approved values put back (and, for a log made before policy 10, the unapproved ones redacted); the digest the commit names and the digest published are both recorded, in the manifest, the publication facts and the promotion's receipt, and both logs are in the private archive. A published log is never touched.
  - `sync.py allow rekey` names the allow list's entries under the machine's key: a person's command on the real list, anyone's with `--dry-run` or on a copy (`--copy PATH`).
  - What a value is only the start of goes with it, as `[REDACTED:rest]`: the rest of a header's value, the dotted tail of a token, what is left of a value that overlapped another. It names nothing and is never put back.
- **An independent review** (a second agent, given the brief and the diff and none of the author's conclusions, 2026-12-04) confirmed twelve defects in the first version, each reproduced with made-up values. All twelve are fixed, each with a test: a log withdrawn after it was sealed again was published a second time through the log the commit names (the uploader, the upload list and the inventory now let the withdrawal stand for both); a marker replaced only the matched text, so the rest of a cookie or half a token went out with no rule reporting it; a restore that the rules refused dropped the marking of unapproved values with it; a proposal made before policy 10 could not be approved; the marking stopped after three rounds and left the fifth of five adjacent values; a value sealing left as found by a decision (accepted before policy 10, or approved under another kind) was still open to readers of the scan cache, so its log was sealed again for nothing on every upload and `check` said it would be redacted; a list with approvals from two machines was an error on both; `allow rekey` and `allow propose` ran under a throwaway key when the key file was unreadable; placing markers in a string with colour codes was quadratic; an approval under one kind did not put back a marker of another; `rekey` misreported entries it left out; and a test wrote the machine's own record of values when its file was run directly.
- **Replays** ([`verification/experiments/redact-by-default/replay.py`](experiments/redact-by-default/replay.py), run on 2026-12-04; counts and digests only):
  - *Redaction.* The log of jsoup #2595's generation that held the 105 section numbers as found (session `01a2400f-be56`, log `b8e103b8cee1`, sealed under policy 9) was given to a stand-in phase's session as its transcript, in a scratch repository with no allow list. `sync.py commit` sealed it under policy 10 with 105 `public-ip` markers, one a value, and the rules find no value of a review kind left in it. `check`: 0 errors, 0 warnings, one note for the session ("105 value(s) of review kinds (public-ip ×105) are redacted in 1 log(s) not uploaded yet, and nobody has reviewed them"). The phase's line changes its own file and its session's records and no allow list; `sync.py decisions --at` is in order; the checkpoint to the stand-in remote went through.
  - *Restore.* The phase was promoted on stand-ins (a folder for the remote, the CDN and the archive's store, as a rehearsal sets them; no default run, as a rehearsal tells its writer), which published the first log with its markers. The session wrote on (a second log, 105 markers), and the 105 approvals of 2026-12-04 were written into the scratch repository's copy of the allow list. `check` then says "105 value(s) a person approved since stand redacted in 1 log(s) not uploaded yet: each log is sealed again with them before its upload". The second promotion sealed that log again, published it under its new name with all 105 values back and no marker left, and its receipt names both digests; the new log is byte for byte what sealing the transcript under the approvals gives. The log as first sealed was not published. The first, published log is unchanged in the folder and still holds its 105 markers. The real allow list was read and never written (its hash before and after is the same).
  - *Keyed ids.* The 105 ids that `rnxxpwrx` published for these proposals are plain hashes: hashing the 3,276,800 dotted numbers of four parts (the first three up to 31, the last up to 99) took under four seconds and recovered all 105 values. The same candidates match none of the 105 marker ids of those values, hashed plainly with the kind or bare, under this machine's key or under a made-up one, and the ids under the two keys share nothing. `sync.py allow rekey --copy` on a copy of the real list (1,027 entries: 1,026 approved, 1 proposed) named every entry under this machine's key. The approved entries of the copy are, entry for entry, the decisions of the original, and none is left under a plain hash. No proposal was left that it could not re-key: the one open proposal's value is held on this machine. The real list was not written.
- **Left**:
  1. **The real allow list is still named by plain hashes.** **Settled 2026-12-05** by the user's command. What it said: re-keying it is the user's command at their terminal: `python3 llm-dlc/tools/sync.py allow rekey` (`--dry-run` first shows the same counts as the copy above). Until then `check` notes it, approved entries count as ever (by value), and a new proposal is named under the key beside the old names.
  2. **History keeps what was published.** The ids of proposals made before policy 10 are in the commits of `main` for good (those of `rnxxpwrx` among them), and so are their masked values. For a proposal that was approved since, the value is in the list anyway. For one that was dropped or is still open (one is, today), the plain id stays the only public trace of the value, and it can be searched as the replay searched. Re-keying changes the file from now on, not its history.
  3. **The reviewed findings keep plain hashes.** `llm-dlc/reviewed-findings.json` names findings of the kinds the redactor removes by the unkeyed id, with a masked value, and is published. The brief leaves those kinds as they are. The same enumeration applies to them in principle (a username or an e-mail address from a short list), so keying them is the natural next step, with a re-keying command of the same shape; it needs the values, which are held only where the finding was accepted. **Built 2026-12-24** without the values: a name is the keyed hash of the plain id, and a private record on the machine leads back ([specification](../llm-dlc/specification.md#reviewing-a-finding)). The user ran the command the same day (`107476bc565c`). It first waited for its own lock (VF-121).
  4. **A delegated watcher's records still print masks.** `sync.py delegate approve`, `delegate mask` and `review escalate` print or record a masked value (`delegation.py`), into a session whose log is published. `sync.py review` and `review show` no longer do for a redacted value in an agent's session. The delegation commands were left alone: they act on values a watcher was asked to decide, and changing what their records hold is a change to the delegation's evidence. **Settled 2026-12-24**: they name each finding by its id and kind. The evidence never used the mask, and no watcher was delegated at the time.
  5. **One key a machine.** A marker made on one machine is put back only there, a proposal names a marker only under its machine's key, and `check` notes a list named under another key. Approved entries are by value and work everywhere. A second machine that seals logs would need either its own proposals or the key shared out of band; nothing does that today.
  6. **The transcript, scan and check caches are shared by every workspace of the machine and keyed by the rules' fingerprint**, so while a workspace on the old rules and one on the new both commit, each one's next pass is a cold one. It ends when every line carries policy 10.
  7. **What no rule detects is published as before** ([specification](../llm-dlc/specification.md#redaction), *What is not detected is still published*). Redaction by default narrows what an unreviewed log can hold to what the patterns miss; it does not make reading a log before a promotion unnecessary.
  8. **`CLAUDE.md`'s wording on findings** still tells an agent to propose every false positive. The results page holds the replacement text, for the user to apply. **Settled 2026-12-05**: at the user's word, the five edits of the results page's *For the user*, item 2, were applied to `CLAUDE.md` verbatim, each after checking that the sentence it replaces was still there word for word (the checkpoint bullet, the three levels of `check`, the false-positive bullet, the stamp, and the private key and record beside the secrets).
  9. **Rule defects the review met that this change did not make** (the detection patterns are out of the brief): sealing and scanning split a transcript on every line break `str.splitlines` knows while sealing again splits on `\n`, so a line holding a raw U+2028 or U+0085 is read as two fragments and a value after it can go unmarked and unreported; a lone surrogate in a transcript line makes sealing raise; `-u` followed by an e-mail address is not redacted the same way twice (the curl-user rule runs before the e-mail rule); and the `signed-url` rule reads an older marker followed by a comma as a value, which is what the 42 warnings about one session's published logs (`051e402b`) are. **Settled 2026-12-24** with policy 12 (`5bf7b87f07dc`), except for that last one: it only concerns logs already published.
  10. **The private record of values only grows**: every value ever marked on the machine is kept, and the file is read, merged and written whole when a sealing marks something new. A value marked during a scan is filed under the session that asks next. Neither loses anything; both want a look once the file is large.
  11. **`review accept` of a redacted row** (a person's command) writes a masked value into the reviewed findings and keeps the value in later logs, and does not put it back in a log already sealed. The allow list is the way for a review kind; `review accept` could refuse those kinds.
- **Closes when**: the allow list is re-keyed, `CLAUDE.md` says what the tools do, and items 3 to 5 are decided or moved to entries of their own.

### VF-131: the local commit writer's first live use: every commit's metrics delivery fails, and admission, deliveries and a session's first capture need attention

- **Brief 21, private verification of items 1–6 and retention.** The synthetic warm capture median
  was 0.320 seconds for 74.3 MB. The [retention drill](../llm-dlc/tools/test_writer_gc.py) reduced
  28 fixture refs to 23 and restored a verified post-cleanup backup. The [results page](../llm-dlc/loops/21-writer-hardening-results.md)
  separates private evidence from live follow-up.
- **Brief 21, private verification of items 8–11.** [Lifecycle and backlog tests](../llm-dlc/tools/test_writer_backlog.py)
  cover 11 terminal deliveries and a 58-delivery, 19-command historical queue. [Review controls](../llm-dlc/tools/test_writer_gates.py)
  exercise rewritten commits, controller identity, a failed checkpoint, a pending journal and finish replay.
  The watcher still owns live reconciliation and the operational acceptance check.
- **Brief 21, private verification of item 7.** [Producer merge tests](../llm-dlc/tools/test_writer_merges.py)
  join 359 and 360 bindings into 361, exercise capture custody and regenerate a conflicting index.
  A racing projection forces a second attempt against the original two-parent producer. Admission
  and the first operational check remain with the watcher.
- **Status**: closed 2026-12-24. All three closing conditions are met, and items 1 to 11 are done. The last step was the old rows of item 9. The watcher ran `sync.py writer reconcile-backlog` at 22:27 UTC at the user's word. It settled the 54 deliveries and 27 commands from before 2026-12-14 that the preview had named, and started nothing. A new preview names none. It keeps 88 other rows, which are live or have no matching receipt of a successor.
- **Raised**: 2026-12-13 by the brief queue's watcher (vm-1).
  - **Install.** The user asked to enable the writer on their return. `sync.py writer init --base 6c545ae54169` was refused at first by an orphan `events.sqlite-shm` (from 02:33 the same day, with no database or WAL beside it and no process holding it). The same attempt had already retired an earlier ledger, with no events, attempts or commands, into `.git/itl-writer-v1/retired-eqhx5uwm/`. The watcher moved the orphan beside it, and the second `init` installed paused (import `0597b230`). `writer activate --version 1` then made it active (generation 2) at 15:20 UTC.
  - **First commits.** The advisor's VF-061 update (`lrrznkwo`, `7dad57b8`, from the advisor-notes workspace) went first, then the watcher's queueing of 13b (`lystmyxl`, `68e5f920`) and parking of 13b (`oulrupls`, `6c13f8b3`), the last two from the integration checkout.
- **Found**:
  1. **Every commit's metrics delivery fails.**
     - A commit through the writer binds the session's log as a cut, and the manifest it commits carries `"log": {..., "gzip_bytes": null}`: the gzip is assembled later, by `private-transfer`.
     - `trace_publisher.render_summary` formats `m['log']['gzip_bytes'] / 1e6` (`llm-dlc/tools/trace_publisher.py`, line 151), so `writer work metrics` fails with `TypeError: unsupported operand type(s) for /: 'NoneType' and 'float'`, and the delivery stays in `retry`.
     - Both commits so far left one. The session summary pages and the metrics they would render are not updated until it is fixed.
  2. **The renderer works under `/tmp`.** The failing render ran in `/tmp/itl-writer-*/workspace`, against the rule that temporary files stay off `/tmp` on this machine (its `/tmp` is memory with a quota per user).
  3. **A commit from another workspace is only prepared.** From advisor-notes, `sync.py commit --only ...` printed `committed lrrznkwoslrz` and `{"state": "prepared", ...}`, and `writer receipt` read `pending` (`writer_commit.py`: a phase's private commit is retained until its watcher admits it). Nothing told the committer the change was not on the line yet, and a `prepared` that follows `committed` reads as done.
     - The watcher admitted it with `writer submit --submission KEY --attempt ID --expected 6c545ae5… --rev 7dad57b8…`, which was accepted in 3 s. The integration checkout followed the admitted commit on its own.
     - A commit from the integration checkout is submitted and admitted in the same call.
  4. **Deliveries run only when asked.** After an admission, `writer reconcile` indexed the new descriptor and scheduled `notify`, `private-transfer` and `projections`, and those fanned out to `finding-numbers` and `metrics`. Each ran only when the watcher called `writer work CONSUMER`. No consumer is served by default, so without that step nothing reaches the private archive.
     - `private-transfer` verified 25 occurrences in 19 s, then 13 in 17 s; the other consumers finished within a second.
  5. **A session's first commit through the writer is slow.** The advisor's commit took about 5 minutes (its own account) and the watcher's first took 33 minutes (15:43 to 16:17 UTC). Both were spent almost entirely sealing the whole session into `trace-cuts` at about 30 records a second, with a file and an fsync for each record. The same session's next commit took 28 s, so the cost is paid once per session. While it lasts, the commit holds the capture locks, and another session's commit waits or races it to the tip.
  6. **The new path prints no `check` summary line**, so a committer no longer sees `0 error(s)` after a commit; `sync.py check` run on its own still reports 0 errors.
- **Needs**:
  - The fix for 1, and either a recorded `gzip_bytes` or a renderer that reads it once the transfer has assembled the gzip. Then `writer retry EVENT metrics` for the two deliveries left in `retry`.
  - For 2 to 6: main:2's writer fixes, reviewed by the user.
  - The user's choice of whether consumers are served (`writer serve`) or run by the watcher after each admission.
- **Tracked in**: this entry; the watcher's log for the user (`~/.cache/in-the-loop/advisor/away-log-2026-12-13.md`); the advisor's product notes (P500).
- **Closes when**:
  - a commit through the writer settles every delivery it schedules, metrics included, with no step by hand beyond what the user chooses;
  - a non-integration commit says plainly that it waits for admission;
  - the two `retry` deliveries are settled.
- **Update 17:40, the fixes landed and maintenance piloted live** (the watcher, at the user's word, following main:2's instructions):
  - **Landing.** Two commits from the writer-throughput workspace were admitted in dependency order with `writer submit`, each accepted in about 1.5 s: main:2's `lzyvqkxt` (`e300df56`: batched capture, cut-aware rendering, `writer serve maintenance`, temporary workspaces on disk) and main:9's `nxxlpsqm` (`fa5528cf`: capture index hardening, maintenance ordering, projection materialization). The line went `da53471a` → `fa5528cf`. The integration checkout was refreshed by the same rebase `writer_workspace.refresh` makes, and both receipts read `accepted`.
  - **Maintenance pilot.** `writer serve maintenance` runs in tmux `main:12` (`writer-maintenance`), with `TMPDIR` under `~/.cache/in-the-loop/writer-tmp`.
    - It drained all 34 deliveries in about 2 minutes, the four stuck metrics deliveries included, and rendered `cb83a728` (625 files: the full rebuild expected after the renderer changed).
    - The integration checkout followed its generated commits on its own. `check` went from 2 errors (the two authoring sessions' logs not yet copied) to 0.
    - The session summaries behind the VF-061 and 13b commits render with their gzipped sizes (9.1 MB and 11.1 MB). Item 1 is fixed, and the two `retry` deliveries are settled.
  - **First ordinary commit after the fixes** (the watcher's unparking of 12b, `yoptyvsu`, `5e7b1dcc`, from the integration checkout):
    - 17.2 s wall, peak RSS 1.8 GiB (the largest child), 24 s user and 20 s system time; the trace-cut store grew by about 105 KB.
    - Maintenance settled its 7 deliveries within 50 s of admission, with no step by hand, and rendered `40a66963` (6 files). So a new commit no longer re-renders the whole history.
    - The maintenance process held about 277 MB after 9 minutes.
  - **Closing conditions.** Conditions 1 and 3 are met. Condition 2 (a non-integration commit says plainly that it waits for admission) has not been seen live since the fixes: brief 19 was re-committed from the integration checkout (item 7).
  - **7. A conflicted rebase of a writer-era session manifest comes out short.** Brief 19's candidate (main:10's `qpnqvxpr`, made on `6c545ae5`) had to be revalidated against the tip, and its session's manifest conflicted. `merge_resolution.py resolve` regenerated that manifest from the session files on this machine. The result had 29 logs where the tip and the candidate had 36: it dropped the logs that exist only as cuts in the capture store. The writer refused the candidate ("missing prior binding fd6bbba7 … 1ee0e3ea …: the manifest producer owns repair"), which is right. Hand edits under `llm-dlc/traces/` are not allowed, so at the user's word the watcher re-committed the brief from its own session on main:10's behalf, and the process is to be fixed later.
  - **Needs, now.** A cut-aware manifest merge, or a producer-side revalidation path that does not regenerate manifests from legacy session files (main:2). A live sighting of condition 2 at the next non-integration commit.
  - **8. A domain run that lands its own commits skips the product review.**
    - **What happened.** Brief 12b's domain agent (Codex, session `2aa7ef54`, thread `01a27080`) admitted its work onto the canonical line during the run. It used the writer's explicit form (`sync.py commit --submission KEY --expected SHA`), in batches named `proof-follow-ups-2/jackson-inputs`, `/reports`, `/ordinary-inputs`, `/entry30`, `/lz4-inputs`, `/lz4-providers` and `/results`. Its brief asked for "the landed event-driven commit and the review publication paths".
    - **The consequence.** When the run ended, `brief_queue.py next --finished` reached `review-start`, which found the workspace already merged (`landing.merged_in`). It recorded "pre-landing review skipped (no unlanded commits in workspace)", so 12b landed without the agy review the product kind gets.
    - **Why.** The queue's review gate assumes nothing lands before `domain-land`, and the writer lets any producer admit its own commit. Nothing failed, and the skip is recorded in the entry's `reviewNote`, but the gate did not apply.
    - **Needs.** The user's decision, with main:2: whether a reviewed product run may self-admit, and if not, how the writer or the queue holds its commits for review (for instance, refusing an explicit submission from a workspace whose run has a review phase pending). Then whether 12b gets a review after landing.
    - **The second product brief, 13b, landed unreviewed too, by another path** (20:07 UTC). Its agent did not self-admit, so `review-start` had commits to review. But the review run could not start: "the review workspace does not descend from the authorized parent" (`single_run.py`, line 564).
      - On an initialized line, a run's launch ticket selects the canonical tip as its parent, and a review must descend from it.
      - The domain workspace was made before the line moved under it: maintenance's generated commits (metrics, inventories, candidate pages) and the watcher's collected results land on the line throughout a run. So the check fails for any run longer than a few minutes.
      - The queue then landed 13b with a `pre-landing review warning`, as designed for a review that cannot start.
    - **So, at present, no product brief gets its pre-landing review on the writer line.** Brief 19 (setup-hardening), started at 20:08, will meet the same check unless it is fixed first. Needed: the review launch takes the domain workspace's own parent (or rebases it onto the tip) rather than the current tip (main:2).
  - **9. Two delivery faults, seen at 21:55 UTC.**
    - **A projections delivery has retried 35 times over four hours.** The error is "collector path and receipt identify different jobs" (`writer_projections.schedule`, line 56).
      - The scheduler takes every changed path under `verification/results/` that ends in `/result.json` as a job's receipt. A job's own outputs can hold a file of that name too.
      - Brief 13's two Gradle #39630 architect jobs (`20261213-143500-backlog-13-architect-{fix,parent}-*`) carry one under `outputs/verification/projects/.../runs/JOB/result.json`, with no `id`. So the event can never settle.
      - Needed: match only `verification/results/YYYY/MM/DD/JOB/result.json`.
    - **Operator deliveries are never attempted.** At 21:55 these were pending with 0 tries, the oldest about four hours: 4 `launch` (ContinueRun), 2 `wake-queue` (AgentLegEnded), 2 `poll` (OrdinaryPollDue) and 12 `review-intake` (ReviewEvidenceAvailable).
      - The queue ran on `brief_queue.py` and `single_run.py`, so nothing drains them.
      - The watcher deliberately left `launch` alone, since it could start agent runs.
      - Needed (main:2): say which operator drains these on the writer line, or whether they may be retired while the queue runs on its own path.
  - **10. Brief 19's landing (23:03-23:07 UTC) failed twice in `domain-land`, both times after its commit was accepted.**
    - **First failure.** `single_run.py land` committed the watcher's decisions (`577016b9`, accepted on the line), but the integration checkout was not refreshed afterwards. The next commit then failed with "stale integration parent adc751c6...". The watcher moved the checkout onto the tip by hand (`jj rebase -r @ -d TIP`; the overlapping files were byte-identical to the tip).
    - **Second failure.** On the retry, the queue's commit of its log was accepted (`4e5ed4f8`, *Record the brief queue's handover*). But `brief_queue.commit` raised "the queue change has no matching canonical acceptance receipt" anyway. Maintenance's *Render metrics* (`8a62450f`) had been admitted seven seconds before it, which may be why the receipt and the descriptor it compares did not match.
    - A third `next` carried on and landed 19.
    - **Needed (main:2).** Refresh the integration checkout after every accepted commit made from it. Make `brief_queue.commit`'s receipt check tolerate a projection admitted between its commit and its read.
  - **11. Finished runs keep their 8 GiB session reservations in the runner's shared budget** (seen 2026-12-14 09:15 UTC).
    - **What the watcher found.** `verification/.state/assembly-budget.json` held controller reservations for six runs that had ended and landed: `proof-follow-ups-2`, `proof-follow-ups-3`, `proof-backlog-sweep-2`, `proof-backlog-sweep-3`, `setup-hardening` and `20-strict-native-pr-verifier-expansion`. Each held 2 CPUs and 8 GiB.
    - **The effect.** Together with the running setup's own reservation, they took 56 of the policy's 64 GiB. So spring-01-core's ten 6 GiB resolution jobs sat queued for an hour: "waiting for shared memory capacity", while the host had 88 GB available. A runner started meanwhile ended having finished nothing.
    - **What the watcher did.** It released the six with `assembly_capacity.release` and started a runner. The builds then began.
    - **Needed (main:2).** A Brief Workflow run's reservation must be released when its phase lands or ends. Today only the Proof Workflow paths (`batch_queue`, `proof_line`, `give_back`) release theirs.
  - **Update 2026-12-14 (Phase 0 + Phase 1 unblock fixes prepared in workspace `writer-unblock`):**
    - **Fixed in `writer-unblock`:**
      - **Item 10 (stale integration parent & false receipt failure):** `writer_workspace.refresh()` resolves byte/mode-identical overlaps; `sync.py writer submit`/`resume` auto-refresh the integration checkout; integration `writer_commit.commit()` and `single_run.py land` retry on `stale` (abandoning stale candidates); `brief_queue.checkpoint`, `queue_state.Landed`, `landing.merged_in`, and `landing.onto_line` read canonical `LINE`.
      - **Item 11 (host-budget reservation leak):** `writer_runs.release_host_budget()` now releases slots on `ended()`, `stop()`, `_start()` failures before spawn, `_finish()`, `cmd_land()`, `land_phase()`, `set_aside()`, `give_back()`, and `cli_remove()` for Brief Workflow and whole-brief runs as well as Proof Workflow runs.
      - **Setup stop/continue deadlock (`spring-01-core-setup`):** `writer_runs.register()` enables `private_continue` for any non-review continued run with unlanded private commits descending from `startRevision`, and supersedes stale unreserved `recorded` commands when `parent`, `envelope`, or `continuation` changes.
      - Temporary renders and stale merges clean up their own jj heads. `writer prune-heads` now selects only unpinned empty, undescribed single-parent heads outside working copies and named refs. A stale attempt can still contain authored edits.
      - `collect --keep-staged` persists through retries. `--release-staged` checks the exact admitted receipt, and the keeper can finish a release after a crash. The view caches immutable result sets and falls back to per-path source history for jobs changed more than once.
      - The writer replaces a pending launch atomically and leaves a newer reservation alone on a repeated completion. Lost spawn acknowledgements retain capacity until reconciled. Maintenance releases interrupted leases by token, blocks after 20 consecutive non-transient failures and allows `retry --include-leased` only with workers idle.
    - **Spring follow-up, 14 December.** Spring-02’s controller started before `192389765a45`. Replaying
      its matched terminal receipt returned 8 GiB and two CPUs. The watcher can now recover that missed
      release on `wait` or `jobs`, while a later leg keeps its reservation. An isolated launch replay
      resumed the private setup by name after collection. Spring-01’s domain landing succeeded but a
      separate handover lost the race to a projection. The queue now reports the two outcomes separately.
    - **Remaining open items (7, 9b, plus mid-run isolation & hygiene):** commissioned in [`llm-dlc/loops/21-writer-hardening.md`](../llm-dlc/loops/21-writer-hardening.md).

### VF-139: no single command says "hold the queue once this running brief is done", and each route to it has a trap

- **Status**: closed 2026-12-25. `brief_queue.py hold --after NAME [--finish-setup NAME ...]` records the hold while briefs run (`planned_hold.py`). `status` shows it as planned until it takes effect. Every brief whose domain run has started by then still goes through its review, final pass and landing, and with several named the hold waits for the last. A setup that may finish keeps its permit until it is ready, whatever changes in the queue. A test takes a queue with a running domain and a running early setup through one such command, and another sets a new `holdAfter` and leaves the permit intact. A plain `hold` still stops every brief at its next phase. It now names the setups it stops, and the refusal of `holdAfter` names the new command.
- **Raised**: 2026-12-22 on `claude-vm` by the watcher (session `6c5c7798…`). The user asked to hold after `registered-schedule-checks` to update the `itl` version. Its domain was running, and the early setup of `boot-v01-v10-organic` ran beside it.
- **Found**:
  - **`holdAfter` says what was meant and is refused.**
    - `intake update registered-schedule-checks --set holdAfter=yes` answers "a review amendment needs a stopped domain and its selected completion".
    - `set` accepts only `run` and `generatorRun` for a brief that came through intake and sends the caller back to `intake update`.
    - The setting is read only when the brief completes, so storing it earlier would not disturb the run. VF-137 made it possible for a stopped domain only.
    - Once `next --finished` has run for that domain it is refused again: "a handover has already been requested for this domain leg". So it can be set only between the end of the domain and its handover.
  - **A plain `hold` stops the running brief too, at its next phase.** Its domain runs to the end. Then `next --finished` answers `heldAt: review-start`, and the final pass would stop the same way (`_held` in `brief_queue.py`, before the review and before `_launch_final`).
    - An earlier version of this finding said the brief goes on to its review, final pass and landing. That was wrong, and the watcher had told the user so. The run skill's `queue.md` says that a hold "pauses the queue between briefs" and lists generation, setup and domain runs as what it stops, without the review.
    - What worked on 2026-12-22: `resume`, `next --finished registered-schedule-checks`, then `hold` again. Nothing else started, but nothing recorded the user's intent while the hold was off. A plain `next` in place of `next --finished` started nothing and left the queue open for a minute. A final pass would need the same steps again.
  - **Both routes stop an early setup that is under way.**
    - Under a hold its permit ends ("queue held"). Behind a brief with `holdAfter=yes` it ends as well ("behind holdAfter"). Its waiting jobs then stay in the queue and its session cannot be continued.
    - `preparation --allow-held NAME` gives the permit back, for one named setup, and only after the hold exists. `hold` does not say which setup it has just stopped.
    - The exemption is tied to that one hold, so a hold set again needs `--allow-held` again. Without it, `next --finished` on a setup that has ended answers "queue held". It is also tied to the active family and the list of `holdAfter` briefs. Setting `holdAfter` on any live brief, or a change of family, drops it.
  - **The queue cannot show the difference between a hold that is coming and one that has arrived.** `status` says "HELD since" from the moment of the command, while the brief may run for hours more.
- **Needs**: one command that records the intent while briefs run, for example `hold --after NAME [--finish-setup NAME ...]`.
  - It is accepted while NAME is running, lasts across sessions, and takes effect when NAME has landed.
  - It names every early setup it would stop, and keeps those the user lets finish until they are ready, whatever else changes in the queue.
  - `status` shows it as planned until it takes effect.
  - Until then, `queue.md` and the refusals should say that `hold` also stops the running brief's review and final pass, and name `preparation --allow-held`.
- **Closes when**: on a queue with a running domain and a running early setup, one command records the hold. The brief then goes through its review and landing, the setup reaches `ready`, and nothing else starts. A test covers this, and one covers a new `holdAfter` that leaves the setup's permit intact.

### VF-146: two kinds of Claude Code log entries are left out of the session logs

- **Status**: closed 2026-12-24 with redaction policy 12. Both types keep their type and their time, and nothing else (`CLAUDE_METADATA` in `trace_cut.py`). A test with made-up entries holds that `input` and the other fields are left out, and a commit prints no warning for them any more.
- **Raised**: 2026-12-23 on `claude-vm` by the queue advisor (session `e61d882b…`), at the user's request. Known since 20 December from the warning that every commit prints: `trace_cut: skipped unreviewed claude record type(s): call-started, continued-in`.
- **Found**:
  - [`trace_cut.py`](../llm-dlc/tools/trace_cut.py) doesn't know these two types. `normalize` drops such entries and warns. That is the safe side: nothing unreviewed gets into a stored or published log.
  - Counted in one session's log of 291 MB, by field names only. No contents were read:

    | Type | Entries | Fields besides `type`, `timestamp` and `sessionId` |
    |---|---|---|
    | `call-started` | 1,201, from 2026-12-21 on | `toolUseId`, `name`, `input`, `promptUuid`, `lastRowUuid` |
    | `continued-in` | 1 | `continuedInSessionId` |

  - `input` is presumably the full input of the tool call, such as a command. The log should have it once already, in the assistant's message. Letting it through would repeat it and give redaction more to cover.
  - What is lost today: when a tool call started, and which session continued this one.
- **Needs**:
  - Somebody reviews what both types hold, then adds them to the filter. A suggestion: keep the type and the time through `CLAUDE_METADATA`, and never `input`. Keeping `toolUseId`, `name` or `continuedInSessionId` as well needs a rule of its own and a reader that uses it.
  - A good moment to land it. Any change to `trace_cut.py` changes the version its results are filed under (`NORMALIZER` in [`capture_store.py`](../llm-dlc/tools/capture_store.py)), so every session's log is processed from the start once. Not while briefs run, and best together with other changes to the redaction of session logs.
- **Closes when**: a test with made-up entries of both types shows what is kept and that `input` is not, and a commit no longer prints the warning for them.

### VF-061: OpenAI's filter stops clustered on raw-bytecode Lean work; precautions for more Lean work

- **Status**: decided 2026-12-24 by the user: they choose the client of each brief in advance, and a stopped case stays set aside. Only they make exceptions, as on the same day in [VF-153](#vf-153-openais-filter-stopped-a-reviewer-of-our-own-storage-code-and-nobody-noticed-for-eight-hours). The policy and the precautions below stay in force. The whole log up to 2026-12-15, stop by stop, is in [`vf-061/`](vf-061/log-2026-11-24-to-2026-12-15.md).
- **Raised**: 2026-11-24 by the watcher, after the brief trusted-kernel-and-receiver-recovery.
- **Found**: OpenAI's cybersecurity filter ended 24 turns of Codex agents between 2026-11-19 and 2026-12-15. Why is not known. Two readings fit the record: the content (raw class files and bytecode, exploit wording, words about concurrency defects) and the session (a stop or a long history behind it). The user's own reading adds the project: system-level ones such as Kafka, Flink or gRPC carry a risk of their own.
- **The policy** (the user, 2026-11-27):
  - A stopped case is recorded and held (`hold NAME --policy provider-filter-stop`), and the queue goes on. It is not retried and not given to another model or client. Only the user makes an exception, as on 2026-12-06 and 2026-12-13, when they gave named cases to Claude.
  - **Exception of 2026-12-25** (the user, for `proof-01-arithmetic` only): its Codex review was stopped in round 2 of 3, and ends there. Round 1 is committed. Rounds 2 and 3 are neither repeated nor given to anybody. An independent review of the checker and the review of the merge with `proof-03-stateful-io` stand in for them. The user does it with `brief_queue.py release NAME --end-review`, which only a person can run. The entry keeps the stop and who ended the review, and neither the stopped session nor another review of that work can start. A new stop is not covered.
  - A flagged session is never continued or forked. The next brief starts a fresh one and leaves the stopped case out.
- **Precautions** for proofs on bytecode and for concurrency cases. None is shown to work, and all are cheap:
  - Name claims, files and theorems after the property they prove, not after the method or the defect.
  - Keep raw listings in files, and name them by path and SHA-256 (`case_material.py keep`). Check a brief or a hint with `case_material.py check`.
  - They don't apply to researching and writing briefs (the user, 2026-11-25).
- **Routing**: briefs on system-level projects are no exception. The user chooses the client before such a brief starts, as they have for every brief since 2026-12-15. Kafka stays parked.
- **Tracked in**: [`vf-061/`](vf-061/README.md), with the retry record of two cases, and [the operating notes](../llm-dlc/operating-notes.md).

### VF-118: strict cold execution stops at the safe XXH factory's class lookup

- **Status**: decided 2026-12-24 by the user: the result under the six stated premises is final, for both releases. No proof brief is needed for a model of `java.util.Random`. For the record: the class lookup in the title is solved since 2026-12-22 (`d1717f9152`, `d089aa3292`), and the strict check stops at `java.util.Random.<init>()` in `XXHashFactory.<init>`, line 184 on 1.7.1 and line 186 on 1.8.0 (job `20261222-153000-registered-schedule-cold-factory-after-56f5a03c`). A factory with a broken self-check is rejected on both releases.

The original public `XXHashFactory.safeInstance()` reaches `XXHashFactory.classInstance` at line 164 on lz4-java 1.7.1 and line 166 on 1.8.0. It calls `ClassLoader.loadClass(String)`. The matched strict checker refused that operation on both released archives. The pinned JVM selected the generated JavaSafe receiver and completed all 262,144 registered partition histories on each side. The finite readings leave the cold factory's implementation selection, randomized 32- and 64-bit self-checks, and possible throws open. Closing this needs checked per-release resolution and self-test outcomes, including rejection of an altered factory whose self-check fails. [First 1.7.1 attempt](experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-monolith-history-1-7-436a0eec/result.json) · [First 1.8.0 attempt](experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-monolith-history-1-8-31318cd4/result.json)

**Update 2026-12-14 (run `proof-follow-ups-3`, [results](../llm-dlc/loops/proof-follow-ups-3-results.md#the-warm-premise-and-the-cold-and-post-allocation-rows-beside-it)).** Still open as a strict result: the pinned baseline checker refused `ClassLoader.loadClass(String)` again on both releases (`classInstance:164` and `:166`, jobs `20261214-090000-proof-follow-ups-3-s-monolith-lz4-1-7-1-af98ad67` and `...-lz4-1-8-0-46f71fe5`). What was asked for is now checked under six stated statements about the loader and reflection: the transition checker ran the factory's first call on its bytecode on each release, resolved the four JavaSafe classes from the release archive, and found both randomized self-checks equal by term identity with the random bytes and seed unknown, so the one path returns. From there, and also with the caller's own lookup as the first call, all 262,144 selectors return 1. A copy whose 32-bit self-check is reversed leaves no returning path, and the JVM launch of that copy throws `AssertionError`. The original JVM after a first call holds the classes the derivation names. What still closes it strictly: a model of `ClassLoader.loadClass` and of a reflective static field read in the strict checker, or the user's word that those two statements may stand as a named assumption of its verdict.

### VF-130: a failed job that wrote none of its declared outputs is counted as a job-outputs original with custody `missing_input`

- **Status**: closed 2026-12-24, at the user's word. The count of a promotion now says `not_produced` for an output that a job failed to write, and `missing_input` only for one that should be there. `test_a_source_only_job_needs_verified_evidence_of_the_same_empty_failure` holds both. The archive's own state stays `missing_input` in both cases, because the archive doesn't know a job's result.
- **Raised**: 2026-12-11 on `claude-vm`, by the queue's watcher. It comes from the dry run of the promotion of `develop` commit `76d884bd4061` (`sync.py release --rev 76d884bd406166511ed44d3416df8898fc43b37b --dry-run`).
- **Found**:
  - The dry run reported 0 blockers. Its evidence line counted `job-outputs 14 missing_input, 236 remote_verified`.
  - The inventory (`sync.py release inventory --rev 76d884bd… --json`) lists the 14 as originals of kind `job-outputs`, each with `custody: missing_input` and `bytes: recorded-absent`.
  - Every one belongs to a job whose result is `failed` (13) or `out-of-memory` (1). Each job declared between one and four outputs, and its result records none:
    - `20261205-134737-concurrency-library-344-1170d141`
    - `20261207-224406-pr-junit-framework-6-review-8a25fe46`
    - `20261209-093303-recover-the-original-spring-t05-4-key-on-5503bf64938f`
    - `20261209-094005-hold-and-resume-the-ordinary-queue-for-e-0f9313ddbf2a`
    - `20261209-094732-verify-mounted-pilot-timers-and-rehearse-08f572797d17`
    - `20261209-100255-check-the-actual-fstab-guard-without-exp-cd171d4cddef`
    - `20261209-100520-check-the-actual-fstab-guard-without-exp`
    - the three `20261209-13….-verify-the-runner-search-tool-in-isolate…` jobs
    - `20261209-172537-exercise-integrated-writer-recovery-and-6addaf6a9081` (out of memory)
    - the two `20261210-0…-publish-the-twelve-first-evidence-review…` jobs
    - `20261210-161907-recover-a-pending-codec-review-and-reope-a5b695127222`
  - Nothing was lost: no outputs folder existed for the capture to seal (`artifacts.py` records `status: missing` as `missing_input`).
  - The trouble is the wording. The promotion's evidence and `artifacts.py status` show an absence that was expected in the same terms as an input that went missing. That is a custody gap a reader has to chase, and it will grow with every failed job.
  - This is related to VF-097 item 2: `pipeline.py prune` cannot release a failed job whose outputs were never captured.
- **Needs**: when a job ended without writing its declared outputs, `artifacts.py`'s capture of `job-outputs` and the promotion inventory should say so in a state of its own, for example `not_produced`, keyed to the job's result status. `missing_input` would then stay for an outputs folder that should exist and does not. The fix comes with a test: a failed job that wrote nothing counts as not produced, and a passed job whose outputs folder is gone still counts as `missing_input`. Owner: a later ops brief.
- **Closes when**: a promotion dry run over a range with failed jobs counts their absent outputs as not produced, and `missing_input` counts only real losses.

### VF-078: a run's reported spend leaves out its last turns, and a run in a workspace of its own is in no published record

- **Status**: closed 2026-12-24. The user decided that the records of single runs stay private, so the command that would have copied them for publication is gone ([why](../llm-dlc/retired.md#copying-run-records)), and `sync.py` publishes no such record even if a run works in the default workspace. The spend is right since 2026-12-04 (`39e8d18cc7`): every turn is recorded, and for 90 of 90 runs that began their session it adds up to the session's total.
- **Raised**: 2026-11-27 by the session that did the convergence on `/orchestrate-run` (`43b290ac…`), from the tools' code and from a rehearsal of them: one run on Claude Opus 5.5 at low effort, two cycles, in a throwaway copy of the repository. The copy and the run's transcript were deleted afterwards, as the user wished, so the rehearsal has no record here beyond this entry.
- **Found**:
  - **The spend a run reports is short.** `single_run.py` notes what a cycle cost when it puts that cycle's question to the watcher (`assessment`). A cycle that ends the run with no question, the last of its count or one ended by a stop, is never noted, and neither are the compact and the summary that close a run. The rehearsal's status said `spent: 0.19`, for its first cycle; the client's running total for the session stood at $0.63 after the summary. A long run that the watcher ends by an answer misses its last compact and its summary. One that ends by its count misses its last cycle too.
  - **A run in a workspace of its own is in no published record.** `sync.py` publishes the run records of the default workspace only (`llm-dlc/loop-summaries/`, redacted, under each session's `runs/`). `run_records.py collect` copies a workspace's records there, and nothing has called it since the streams workflow went ([`llm-dlc/retired.md`](../llm-dlc/retired.md#multi-agent-brief)). The queue's runs work in a workspace: on 2026-11-27 that workspace held 91 records of single runs, the default checkout held none, and `llm-dlc/traces/loops.md` counted no single run. The runs' sessions, commits and decisions are published as always; what is missing is the run as a unit: its cycles, how it ended, and its place in the loop statistics.
- **Needs**: product work, small, for whoever next works on run records (the architecture work that follows the convergence names "a run record with its measured cost" as the intent):
  1. Note the cost of every turn of a run, the last cycle, the compacts and the summary included, where the loop ends a turn and not where the watcher is asked.
  2. Have `single_run.py land` copy the run's records into the default workspace before its commit (`run_records.collect` does the copying), and decide whether the records already in a workspace are brought in once.
- **Tracked in**: this entry.
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): not addressed by the jobs pipeline, and said where it shows: a result's `timing` reports queue wait, elapsed time, preparation and the requested steps with a state each (`measured`, `derived`, `partial`, `not-run`, `unknown`), and model spend is not in it: it belongs to the run's record, with its existing owner.
- **Update 2026-12-23**: the loop statistics are no longer computed ([why](../llm-dlc/retired.md#loop-statistics)), so a run's place in them is no longer part of this. The reported spend and the missing record remain.
- **Closes when**: a run's reported spend equals the client's total for its session, and the record of a run that worked in a workspace of its own is published after it lands.

### VF-085: two JBMC stand-in tests are flaky in the default run while a run works beside it

- **Status**: closed 2026-12-24: the fix is on the line since `9f631615978a` (`0ccf534e107d`). The cause was found on 2026-12-23. The clean-up of that day had first closed this entry with "nothing failed since 8 December", which was wrong: the test records hold two more failures of the same kind, on 10 December 01:49 UTC and 14 December 18:12 UTC, each passed on its retry.
- **Seen**: Each failed once and passed on its retry. The default run counts them as flaky, and both runs still passed.
- **Raised**: 2026-11-29 by the watcher (session `6c5c7798…`), from the two default runs after the setup-as-a-tool and door-online landings.
- **Found**:
  - **00:55 UTC**, tree `78715909a8cd`: `jbmc::tests::a_run_is_limited_and_goes_first_when_memory_runs_out` failed, then passed.
  - **02:20 UTC**, tree `b14dd020da6b`: `jbmc::tests::a_run_that_dies_gives_no_verdict_whatever_it_printed` failed, then passed.
  - **What they share:** both run a JBMC stand-in script through `stand_in` (`lib/src/jbmc.rs`, near lines 1348 and 1372). Both runs were made while an agent's run worked in another workspace and the runner had jobs, so the machine was loaded.
  - **What isn't known:** neither failure's message was kept, only the retry's pass. So it's not known whether the cause is timing (a stand-in killed or slow under load), the memory limit the test reads (`ulimit -v`, `oom_score_adj`), or two tests sharing something in one temp folder.
- **2026-12-08 controlled repair**: Both original tests failed with the same inherited 1 MiB setting. The repaired fixtures specify their child configuration and retain the real killed-child and Linux resource checks. Both passed the identical input, in isolation and during a live JBMC array regression. The first-attempt journal retains the failures, subsequent results, and original diagnostics. This demonstrates an ambient-configuration defect. The two November failures remain unattributed and the historical finding stays open under its closure rule. [Measurements](../lib/tests/feedback-study.md)
- **2026-12-26, a failing attempt's output**: the first of the two tests failed again in a quick run, on a loaded machine. I repeated the 16 tests of `jbmc::tests` with 16 threads. Four of 25 runs failed, each in one test: both of these and `without_a_proof_from_the_lemmas_the_run_goes_on_from_where_it_was`. Where a test kept the result, its problem was "jbmc is not installed (… not found)", and no log was written. So the stand-in could not be started at all, right after the test had written it. That fits a script that a process started by another thread still holds open for writing (`ETXTBSY`). I haven't proved this.
- **Needs**:
  - The next default run that flakes on either test: keep the failing attempt's output, as `default_run.py` keeps a failure's.
  - Then decide whether the test needs a wider margin, its own temp folder, or to run alone.
  - A third flaky test of `stand_in`, or one that fails twice, makes this a fix before new work.
- **The cause** (2026-12-23, found by the session that works on brief setup): both later failures say "jbmc is not installed (… not found)" about a stand-in script the test has just written. The test starts it at once. When another test thread starts a process in that moment, its child briefly holds the file open for writing, and the start fails with "Text file busy". A small program reproduced it in 251 of 3,000 starts, and in none of 3,000 when another process writes the file. The two failures of November kept no message, so for them it is likely and not shown.
- **The fix**: the tests let another process write the stand-in (`test_tier::program` in `lib/src/test_tier.rs`), as `engine/cli/tests/adoption.rs` already does.

### VF-142: copying the commit ledger inside the maintenance service can destroy it

- **Status**: closed 2026-12-24 by the check this entry asked for.
- **Raised**: 2026-12-23 on `claude-vm`, from the damage to the live ledger on 21 December (22:52 to 22:55Z) and 22 December (16:04Z).
- **Found**:
  - Since 21 December the service has copied `events.sqlite` for ITL, at most every 30 seconds (`snapshot` in [`writer_ledger.py`](../llm-dlc/tools/writer_ledger.py)). It opened and closed the file itself, in the process that also had the ledger open through SQLite. When a process closes any descriptor of a file, Linux drops all its POSIX locks on that file ([SQLite's own warning](https://sqlite.org/howtocorrupt.html)). The next command to close the ledger then takes itself for the last user and deletes the write-ahead log that the service is still writing to.
  - Reproduced with the real code on made-up ledgers, 25 seconds each. With the copy, 16 of 1,981 commits were lost and "database disk image is malformed" appeared, the message of both days. Without the copy, or with another process making it, none of 2,694 and 2,706 were lost.
  - This probably caused both live cases: the first came on the day the copying began, and the message and the missing log match. It can't be proven afterwards.
  - The first suspect was SQLite's WAL-reset bug. The installed 3.46.1-9ubuntu0.3 does have it. Ubuntu fixed it in 3.46.1-9ubuntu0.4.
- **Fixed by**: a separate process makes the copy. [`test_a_copy_of_the_ledger_leaves_it_in_use_here`](../llm-dlc/tools/test_commit_writer.py) fails on the old code. Under the same stress, 4,699 commits lost nothing.
- **Checked 2026-12-24 01:47Z**: the service has run the fix since 2026-12-23 01:34Z. It was restarted many times in that day, for landings and once after the machine ran out of memory. The live ledger passes `PRAGMA integrity_check` with 14,920 events and no gap in their numbers. "database disk image is malformed" is in the service's log twice, both times before the fix (21 December 22:52Z, 22 December 16:01Z). Ubuntu's SQLite update has been installed since 2026-12-23 01:39Z too.

### VF-081: the two routes a new reader takes from a fresh checkout have not been walked

- **Status**: closed 2026-12-23. Two fresh agents without context walked both routes on 2026-12-23, starting from `README.md`, and neither had to leave the path. The first reached example 338's claim, its controls and both receipts through the Java proof guide. The second took a job that had been blocked since 14 December (`20261214-210208-spring-04-batch-j09-landed-tests-93a445ee`) and reached its row, the readiness it waits for, and the receipt with the build command that ran and its 0 tests. Ten places where they had to guess got a sentence: in `README.md`, the Java proof guide, example 338's page, `jobs/README.md` and `verification/README.md`.
- **Raised**: 2026-11-28 by the advisor session (`e61d882b…`), at the user's request, from the last item of the user's routing notes for the new `ARCHITECTURE.md` (workspace `project-structure`, on `3556fdc29e72`).
- **Found**: the routing pass rewrote the front pages and the child pages a reader moves through:
  - `ARCHITECTURE.md` and `README.md`;
  - `examples/README.md`'s *Follow the evidence*;
  - a new `examples/tools/targets/README.md`;
  - `jobs/README.md`, `verification/README.md` and `lib/README.md`.

  `test_architecture.py` shows that their links lead somewhere. It doesn't show that a reader, or an agent, can follow them to an answer. The notes ask for two walks, which exercise the two handoffs most likely to drift as the product grows:
  1. **From Commons IO.** Starting from the README, a reader should reach example 338's registered claim (`claims/bytes.json`), its independent controls, and both opposing receipts: `bytes-parent` refuted and `bytes-fix` established.
  2. **From a blocked build.** Starting from a job that can't start for want of inputs, a reader should reach its lifecycle row (`jobs/pipeline.py view`), the readiness operation it waits on, and the evidence of which task actually ran (the readiness receipt, and for `tests-run`, the tests that ran).
- **Needs**: a fresh agent, or a person, in a fresh checkout, with no context from the routing pass, starting only from `README.md`. Record each walk:
  - the pages and files it passed through;
  - where it stalled, guessed or needed a command not on the page;
  - whether it reached each record named above.

  Fix what it finds in the page that owns it, in the same change.
- **Tracked in**: this entry.
- **Closes when**: both walks reach every record named above from the front page alone, and any page they found wanting is fixed, with the walks' record attached here.

### VF-084: a commit's trace line can't say which session's command made it

- **Status**: closed 2026-12-23. `sync.py trace REV` names the session whose command made the commit, from the record the writer keeps on the machine that made it, beside the sessions its trace lines name. A test holds this with two sessions at work. The user decided that no commit carries the maker. `itl why REV` lists the sessions a commit's message names and can't tell which of them made it. The [specification](../llm-dlc/specification.md#identifiers) says so.
- **Raised**: 2026-11-28 by the advisor session (`e61d882b…`), from the user's decision on VF-079.
- **Found**: under the rule VF-079 kept, a session's `LLM-Trace` line goes on every mutable commit made while it ran ([`llm-dlc/specification.md`](../llm-dlc/specification.md#identifiers), *What a trace line means*). That's the attribution readers get today. On 2026-11-27, three unpublished commits of other sessions took the line of the session that committed above them (VF-079). A commit with several lines doesn't say which one made it, and the readme and the specification now say so. What the line can't give is the session whose own command made the commit.
- **Needs**: product work in `sync.py`, for whoever next changes it:
  - **What gets recorded:** when `sync.py commit` (or the commit hook, for a plain `jj commit`) makes a change, record the session that ran it. That's `CLAUDE_CODE_SESSION_ID` for Claude Code, and the equivalent for Codex.
  - **Where:** in the commit's own trailer, for example a separate `LLM-Committed-By: <session-id>`. Or else mark one of its `LLM-Trace` lines as the committer's.
  - **What doesn't change:** the date window stays, for a commit made with no line at all, and for the sessions that were at work beside the committer. Trace lines already pushed are never edited.
  - **Also update:** the readers (`sync.py trace REV`, the session summaries, the loop statistics' attribution, VF-078's run records), and the specification.
- **Example, 2026-11-29** (the VF-088 checkpoint, `develop` moved from `84e1a5a2` to `40e5b877c870`): one `sync.py commit` by the user at 19:52 UTC ("Record the four reviewed VF-088 checkpoint fixtures") re-described five earlier unpushed commits at 19:53. It added the advisor session `e61d882b…` to `kqqklmoy`, `lwommook`, `xqmosnpw`, `nnwnlslq` and `puwxlvskvlkz`. That session wrote none of them; it had been idle, and became active again just before 19:49, which moved its `ended` past all five author dates (17:23 to 19:21). The same pass added the Codex custody session `01a222d3…` (window to 19:36) to `puwxlvskvlkz`, the watcher's checkpoint-review change, which carries three trace lines though only the watcher's `6c5c7798…` wrote it. `01a222d3…` did write `kqqklmoy` and `lwommook`. The watcher's own line on `kqqklmoy`, `lwommook`, `xqmosnpw` and `nnwnlslq` is a window match too. The user accepted the window semantics for that checkpoint and left the trailers as they are; the commits are now on `develop` and are not edited.
- **Tracked in**: this entry; VF-079 for the decision and its history.
- **Closes when**: a commit made by one session's `sync.py commit`, on a line where another session is live, names that session as its maker. `sync.py trace REV` reports it. A test with two made-up live sessions shows it.

### VF-047: a single-agent run that a client's 5xx error stopped waits for the user, though the user lets the watcher restart it

- **Retired (2026-11-27, change `sylnnqzv`):** this entry names `single-agent-run`, which is no longer in the repository. See [`llm-dlc/retired.md#single-agent-run`](../llm-dlc/retired.md#single-agent-run) for what replaced it and the last commit that has it.
- **Status**: closed 2026-12-23. The run skill now says that a watcher restarts a run itself after a server error of the client, every 5 to 10 minutes, as the user allowed on 2026-11-20. Every other cause of status 1 stays theirs.
- **Raised**: 2026-11-20 by the watcher of the single-agent run `next-proof-campaign` (Codex, `gpt-6.2-astra` at max
  effort, session `0cea9d0e-0fe8-427e-8e71-96614b084e11`). The loop's record:
  `llm-dlc/loop-summaries/2026-11-20-175356-single-next-proof-campaign.md`.
- **Found**: at 20:10:33 UTC cycle 1's turn ended with `error_during_execution`: "unexpected status 503 Service
  Unavailable: no healthy upstream" from the Codex backend, after the commit `zsxmmtkw`. The loop ended with status 1.
  The `single-agent-run` skill says a status-1 run continues (`single_run.py start NAME`) only at the user's word, so
  the run sat idle until the user came back. The user then said that a watcher may restart a run stopped by a 5xx
  error itself, every 5 to 10 minutes. That rule lives only in the Claude Code watcher's memory. A Codex watcher
  (Sol 6.2), or a new Claude Code session on another machine, doesn't have it and would still wait.
- **Needs**: the user to decide whether the exception goes into `.claude/skills/single-agent-run/SKILL.md` (stage 3,
  "Status 1 is not an end of the work"), and maybe into `single_run.py`. One option is a `retry` hint on an `ended`
  event whose note names a 5xx. Other status-1 causes (a quota, a cycle with no commit and no verdict, a start
  refusal) stay the user's either way.
- **Tracked in**: the Claude Code watcher's memory (`resume-on-5xx`).
- **Closes when**: the skill states the 5xx exception, or the user decides it stays a per-watcher convenience.

### VF-044: what the domain-advances run left when the user stopped it, for a stronger agent to take on

- **Status**: closed 2026-12-23. The follow-up pass ran on 2026-11-19: the shared-call rule was challenged with countermodels and no wrong proof was found, `check.py --rule-landed` is up to date, and the frozen-bound jobs of 287, 289, 290 and 307 passed on the checker of that day. Their five records now name those jobs, and `accept.py` accepts all of them. I026 is settled as a stated limit: 289's notes say which wrong matchers its probes can't tell apart, and new probes would need the replays again.
- **Raised**: 2026-11-18 03:22 UTC on `vm-1`, by the watcher of the domain-advances run (session 6c5c7798). The
  preservation stream stopped at a boundary at `nwylyxlo` with its status still `working`, merged at `qtsxxpmp`.
  The brief's status reads `blocked: stream preservation: working`. Evidence, state and challenge ended `done` and
  are merged. Default line commits: challenge `rwptzvnl`, state `zlvumvvr`, preservation `qtsxxpmp`.
- **Found**, by area:
  - **The one-function rule's last fixes have not been challenged.** Preservation closed I028 (a call's record keeps
    an array result's cells as returned; a merge chooses a String result by its guard; outcome bits are named by the
    call's inputs) and I029 (the rule refuses arrays of references, application objects and grown Strings) in
    `lib/src/bmc/ties.rs`, `bmc/mod.rs` and `shared::one_function`. The challenge stream ended before they landed,
    so no adversarial pass has looked for a pair the fixed rule still proves where a JVM tells them apart.
    - Preservation found no countermodel for a misnumbered record in `absorb` after two shapes. It needs two opaque
      Strings merged object by object past the heap-merge threshold. The limit is stated in `lib/README.md`, not
      tested. An outside review suggested a focused absorb test with two predecessor records: each branch keeps the
      correct result, or an ambiguous record is dropped.
    - The challenge stream's hand script `callee-countermodels/check.py --rule-landed` still expects `same`,
      `copied` and `parsed` verified. The rule now refuses them (`new Hash()`, `StringBuilder` appends), so they run
      as written: a loss of precision, not soundness. The script is out of date.
  - **The accepted answers rest on jobs that ran on the earlier checker.** 287's and 307's preservation jobs, and
    289's and 290's (job 20261117-213024), ran before I023, I028 and I029. Capped probes on the final checker give
    the same verdicts and counts: 287 verified in 104 s (53 paths, 52 calls taken, 48 related), 307 in 80 s (55,
    48, 44), 307's mutant refuted at a non-ASCII password, 289 and 290 verified (1373 and 573 paths). No
    frozen-bound job has run on the final checker.
  - **288 was not closed out.** Its profile and the decision to stop are in preservation's Progress (step 7). D037 asked
    for the VF-031 closeout in the last cycle, but the cycle ended first. 288's preservation claim stays open (VF-031),
    and so does the next approach, the per-release locale lemma, recorded as a proposed proof component in VF-043.
    The status of 288's preservation work was never set to done.
  - **Preservation's open inbox items.**
    - I026: decide whether 289's packet tells its two established claims from two wrong 5.6.4 matchers (the patches
      are under 289's `controls/`): decide the probe `dot-inside-pattern`, or add a probe whose pattern reads the
      query. Any new claim file goes to the user.
    - I030: the 288 closeout above, with a cross-link from VF-031 to VF-043.
  - **The machine.** `/tmp`'s tmpfs reached this user's quota during preservation's probes: 42 of 53 GB used, most
    of it not that cycle's (see VF-036). With `TMPDIR` inside the checkout, `test_claude_setup.py` and
    `test_performance.py` fail, because their temporary folders sit below the repository's `CLAUDE.md`. They pass
    with `TMPDIR` outside it.
- **Needs**: a stronger agent, in this order (D038):
  1. An adversarial pass on I028 and I029, run like the challenge stream: countermodels a JVM tells apart, each with
     a checker-side test. Test the unresolved two-branch String merge in `absorb` directly (the absorb test above),
     challenge the allocation rule, and bring `check.py --rule-landed` up to date.
  2. Fresh frozen-bound jobs on the checker that results, for 287, 307 (both tasks), 289 and 290. Then point each
     task record at its new job and run `accept.py` again.
  3. VF-042's demonstrated false proofs, state's I018 (exception messages) and evidence's I014 (initializer
     settings), before those features are relied on in a new example.
  4. I026, delegated as its two concrete coverage probes. It comes back to the user only if the results warrant
     expanding 289's frozen claim.
  5. VF-041's `restsOn` reporting fix, delegated, so that 287 visibly says "agreement on terminating runs".
  
  288's closeout is done: it was recorded administratively under D037 after the run (VF-031's entry and its
  cross-link to VF-043, and the preservation brief's status). Its preservation claim stays open, and proof work
  reopens only after a measured improvement at the bound-8 comparison. The companion claims are ordered by D039
  (VF-040, VF-043, VF-038, VF-039).
  
  The claim questions the user deferred stay theirs: D023, D028, D029, D032 and D034, with VF-038, VF-039 and VF-040.
- **Tracked in**: the domain-advances brief (`llm-dlc/loops/domain-advances.md`) and its preservation and challenge
  briefs' Progress; run-streams-domain-advances-D035, D036 and D037; VF-031, VF-036, VF-042, VF-043.
- **Closes when**: the fixed rule has had an adversarial pass with its countermodels tested; 287, 289, 290 and 307
  are accepted on frozen-bound jobs that ran on the final checker; I026 is decided; and 288's closeout is recorded.

**Foundation pass, 2026-11-19.** The two-predecessor unit test
`absorb_preserves_each_predecessors_opaque_string_result` collects both heaps, swaps the numbering of two live
String results on one branch and checks both guards after the actual merge. A call seen on only one path is dropped.
The public native checker refuted `stale` at 0, `swapped` at 1 and `branchText` at 1. The independent JVM test in
`lib/tests/record_countermodels.rs` distinguished each pair at those inputs. For `kept` the checker reported
incomplete unwinding and for `around` it reached its call-depth limit. The two JVM controls in
`lib/tests/allocation_countermodels.rs` distinguished both outcomes. The admitted scalar control in
`callee-countermodels/check.py` verified with 88 related calls. The full comparison is queued in job
`20261119-154132-challenge-i028-and-i029-on-the-shared-ca`.

### VF-041: 287's preservation is proved for terminating runs only, and changes.py drops the checker's assumptions from what it reports

- **Reporting fix, 2026-11-19.** Both the JSON and text forms of `changes.py 287` now carry the accepted
  preservation evidence's termination assumption. The text report prints each assumption and each evidence limit
  for its own task. The example's notes already identify the result as agreement on terminating runs.
- **Status**: closed 2026-12-23. `changes.py` reports the assumptions with each accepted answer, and example 287 now says in its verdict that preservation holds on runs that end. The same stale wording is corrected in examples 288 and 307.
- **Raised**: 2026-11-18 by an outside review the user asked for, of the domain-advances run's acceptance state.
- **Found**: 287's preservation reached the frozen bound 80 in about 110 s through the call-level rule, and its saved
  outcome assumes each shared `crypt_raw` call ends. The frozen claim
  (`examples/287-spring-security-cve-2025-22228-bcrypt-ignores-bytes-past-72/claims/in-range-matching-preserved.json`)
  admits a case its own notes say diverges on both releases (cost 31): matching divergence is consistent with
  preservation, but this proof does not establish it. So 287 is agreement on terminating runs. `accept.py` reports
  what an outcome rests on (`restsOn`), but `llm-dlc/tools/changes.py`'s projection (around line 69) keeps the evidence
  limits and drops the checker's assumptions, so the milestone report would not say it.
- **Needs**: `changes.py` and the milestone report carry `restsOn` whole; 287's notes say "agreement on terminating
  runs"; a later proof of equal divergence, or a claim restricted to costs that terminate, if wanted. The reporting
  fix is delegated to VF-044's pass (D038).
- **Tracked in**: run-streams-domain-advances-D036; preservation's item I027.
- **Closes when**: the report shows each accepted answer's assumptions, and 287's statement says what was proved.

### VF-077: the redaction review can't see what is already published, and values leave through encodings, wrapped lines and a person's pane

- **Status**: closed 2026-12-23. All seven gaps are settled. 1: `allow approve` and `review accept` mask values unless `--show-values` is given, and the [operating notes](../llm-dlc/operating-notes.md) say which terminal agents may read. 2 and 6 went with policy 10, which redacts such values before anybody has to judge them. 3 was measured: no wrapped credential in the newest logs of 997 sessions, so no rule is built. 4 no longer matters, since home paths may be written as they are. 5: a Codex session is named by 13 characters, which hold its whole start time. 7 was fixed the same day (`d58f7d1907`). The open findings of November had been settled before, and all 66 proposals were decided on 2026-11-27.
- **Raised**: 2026-11-27, by the user, from a review by an agent outside this checkout. Its session isn't under this repository's project folder, so it isn't published. It went through all 214 open findings:
  - it looked up each one's real value in the local finding-values file under `~/.local/state/llm-traces/`;
  - it read the redacted context, and decoded the encoded values;
  - it searched the 418 published logs.

  It wrote nothing into the repository. The advisor wrote this entry from its report, with the queue's watcher's own account of gaps 1, 6 and 7.
- **Found**:
  - **No credential or secret among the 214.**
    - **The 66 proposals:** every one was checked against its real value, and all are false positives. `fde27a45`, for one, is Spring test code that builds a cookie, not a cookie header.
    - **The other flagged values:** there was a list of open IDs to check one by one, with their masked output, taking an estimated 40 minutes. All of them are test or build output:
      - `f765fecb` is base64 JSON from a threetenbp test trace, not a JWT;
      - `ea0a3087` is UTF-16 base64 of test timestamps;
      - `fc1ee9fa`, `f15ea246` and `7ce5842e` are base64 of JavaParser file paths;
      - `a12825d0` and `97093444` are Gradle warnings with temporary-folder paths;
      - `57e1c50a`, `be7b7889` and `9f0e6b04` are Base58 test values and the Base58 alphabet;
      - `1ed07dd0` is a Debian source path;
      - 13 long strings in session `6c5c7798` are fragments of two encrypted Codex reasoning blobs;
      - the 20 "public IPs" are version numbers and RFC or JVM-spec section numbers, plus `192.0.2.1`, the reserved documentation address a sandbox check uses.
    - **The groups not yet proposed are harmless too:**
      - apt package-list cache names;
      - build-cache and branch names (`L05-…`, `P01-fix-<sha>`, `gradle-full-L15-<sha>`), some with a leading `n` left from an escaped `\n`;
      - Codex rollout file names, test and class names, temporary paths, decision ids and job names.
  - **One real redaction miss: `56b88bc7`, low risk.**
    - **What leaked:** a 160-character base64 string that decodes to a `file:` URL under the user's home folder. It's a threetenbp test artifact, printed by a test run in Codex session `01a20c2d-af08`.
    - **Why it slipped through:** the rule that turns the home folder into `~` reads only plain text, and this was encoded.
    - **Where it is:** 110 times in 56 published logs of `01a20c2d-af08`, and twice in `01a20dfe-f82d`. `review` doesn't list the second session at all (gap 2 below).
    - **The exposure:** only the account name, which is already public as the author of every commit and appears throughout `llm-dlc/allowlist.json` and `llm-dlc/index.json`.
    - **No other copy:** a search of the published logs for the home path, base64-encoded at every byte offset, found this value only.
  - **The process gaps, which matter more than any one value:**
    1. **A person's pane, captured into a published log.**
       - **What happened:** on 2026-11-23, session `6c5c7798` (the queue's watcher) read pane `main:1` with `tmux capture-pane` while the user was running `sync.py allow`. That command prints values unmasked, and `allow approve` prints every proposed value in full. The output is now in that session's published logs.
       - **The exposure so far:** wrapped at the pane's width, the capture became 14 new long-token findings, each appearing 586 times. They are fragments of two encrypted Codex reasoning blobs, so harmless, and `main:1` holds no unmasked value today.
       - **It happened again on 2026-11-27,** at a smaller scale. Tracing one of those findings, a masking step of the watcher's printed an unmasked 29-character fragment into its log. That is under the 40-character threshold, so no rule flagged it.
    2. **Nothing reviews what is already published.**
       - `check` fails only on errors, and it skips logs already uploaded, so a warning never blocks a push.
       - A finding that exists only in published logs never appears in `review`, so no person decides it.
    3. **The redactor reads line by line.** A value wrapped across lines, as a terminal capture wraps it, is caught on its first line only: the encrypted-blob rule caught the first line of each wrapped blob. The rest is flagged only as a long-string warning, and a wrapped API key would leak the same way.
    4. **Encoded forms of personal values are not matched.** The home-folder rule misses base64, and other encodings, of the home path.
    5. **Short session ids in `review` are ambiguous.**
       - The eight-character ids name several sessions each: `01a20c2d` matches 2 Codex sessions, `01a2134f` matches 7 and `01a212fe` matches 6.
       - The consequence: an agent that checks "one member of each family" can look in the wrong session.
    6. **`review show` is too slow, and shows too little, for triage.**
       - **Speed:** it takes about 4 minutes a finding (VF-070 item 6).
       - **Context:** for several families (`nL1…`, `M19…`) it printed no surrounding context at all, so a masked check couldn't classify them.
       - **The result:** on 2026-11-27, 214 open warnings stood before a promotion, about 150 of them unproposed. Settling them took an outside pass over the real values, because the masked path made judging each family impractical.
    7. **No read-only way for an agent to see `allow`'s usage.** The classifier rightly denied `sync.py allow approve --help` from the watcher's session, because `sync.py push` ignores `--help`. That leaves reading the source as the only way.
- **Needs**:
  - **The user's decisions** (only a person approves or accepts):
    - approve the 66 proposals, which the reviewer found all harmless;
    - accept `56b88bc7`. The reviewer recommends accepting it. Removing it would mean adding the encoded strings to `~/.config/llm-traces/redact.txt` and running `sync.py unpublish` on 56 or more logs, for no real gain;
    - say whether the masked checks of the list above should be dropped. Every value on it is resolved here.
  - **Fixes, one per gap:**
    1. **Keep sensitive output in a terminal agents don't read, and make commands less sensitive where possible** (the user's direction, 2026-11-27):
       - **Two places to work.** The user runs sensitive commands in a separate tmux session that agents never read. They run everything else in their usual session, where agents may read the panes, so that they can help and can see when work is done. An operating rule says so: agents read the user's usual session freely, and never read the sensitive one.
       - **Less sensitive by design.** A command that can be made less sensitive without losing what it is for is made so. For example, `sync.py allow` and `allow approve` print masked values by default; unmasking takes an explicit flag, and only the unmasked output belongs in the sensitive session.
       - **Commands that say what they are.** A command whose output may hold a real value is designated sensitive, for instance in its usage text. When it runs outside a terminal of its own, it says so before it prints. That way the user and agents know which session it belongs in. Most commands stay ordinary, and run where agents can watch.
    2. **Show published-only findings in `review`,** marked as already public, so that a person decides them like any other.
    3. **Match values across a wrap.** When a rule matches a value at the end of a line, check the next line for its continuation, as a terminal wraps a long token.
    4. **Match encoded personal values.** Add rules for the home path base64-encoded at each of its three byte offsets, plus any other encoding a run is seen to print. Then rescan, with `sync.py stamp`.
    5. **Make the ids `review` prints unique,** and accept any unique prefix.
    6. **Make triage practical:**
       - `review show` gives the context of every occurrence in seconds, not minutes (with VF-070 item 6);
       - `review` groups a family of findings by its pattern, so that one decision with a reason covers the family.
    7. **Make every `sync.py` subcommand honour `--help`** and print its usage without acting (the hazard in the `sync-push-ignores-help` note).
- **Tracked in**: this entry. Gap 4 is related to VF-070 item 5, which aims to treat run-made names as non-secret.
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): one item of it is built: a new job carries the run its submitter works in (`submitted.run`, read from the loop's systemd scope, apart from the source revision and from who collects), and the lifecycle view gives the ids of the occurrences sealed in the private archive and nothing of their content. The redaction review itself is as it was.
- **Closes when**:
  - the user has decided `56b88bc7` and the 66 proposals;
  - each of gaps 1 to 7 has a fix, with a test, or is dismissed by the user.

### VF-148: two restored job folders keep their repository copy for good

- **Status**: decided by the user, 2026-12-23. Both folders stay as they are. They cost 6.4 GB of 2.6 TB free. The review of the proof data decides about them later, and they have to be settled before the tool is deleted.
- **Until then**: open, not urgent. It costs 6.4 GB of the proof drive.
- **Raised**: 2026-12-23 on `claude-vm` by the queue advisor (session `e61d882b…`), at the user's request.
- **Found**: [`job_copies_until_itl.py`](../jobs/job_copies_until_itl.py) removes the repository copy from finished job folders and can put it back. On purpose, a folder that was restored is left whole by every later `trim`, and the tool has no option to trim it again. Two folders were restored on 2026-12-23 only to check that this works, so nobody needs their copy:

  | Job | Copy | Restored as a check of |
  |---|---|---|
  | `20261212-234248-qualify-whole-brief-handoffs-with-the-pi-2ddf4a5b1c35` | 93,232 files, 3.2 GB | the trial on three folders (its note has the older format, `repository-copy/v1`) |
  | `20261213-084607-jvmcontract-18-after-310-d41f15b2` | 93,965 files, 3.2 GB | the first 50 folders (`repository-copy/v2`) |

- **To list them later**: these are the folders under `/srv/in-the-loop/proof-data/work/` whose `repository-copy.json` says `"state": "restored"`. A folder that somebody restored to work with it looks the same, so check why before trimming one.
- **Take care**: don't delete the files by hand, and don't edit or remove `repository-copy.json` to get around the rule. The tool is what checks that Git holds each file byte for byte and keeps what the job made or changed. The user decided on 2026-12-22 that no proof data is deleted before it has been reviewed for product insight.
- **Needs**: one of these, whichever comes first.
  - An explicit way to trim a named job again after a restore, with all the checks of a first trim. It also has to accept the older note of the first folder.
  - The review of the proof data. If it releases these two jobs, their whole folders go through `storage release` ([guide](../jobs/storage.md)).
- **Before the tool itself is deleted** (it is temporary, until itl changes how jobs get their files): settle these two folders first.
- **Closes when**: neither folder holds a repository copy any more, or the user decides to keep them.

### VF-138: a new plan-attempts test fails under Python 3.14 when the terminal allows colour, and a stale `jvmcontract` fails a proof-output test in the default checkout

- **Status**: closed 2026-12-23. Both tests pass in the default checkout (run on 2026-12-23 in a colour terminal, Python 3.14.4). `jvmcontract` was rebuilt there that day at 14:35Z. Nothing refused an older build until 2026-12-26, and by then a stale one had come back.
- **Until then**: open. Neither failure comes from the merge it was found on.
- **Raised**: 2026-12-21 by the watcher (session `6c5c7798…`). After landing main:2's docs foundation as the merge `506b90e9` (main:9's evidence-coverage stack `49e65592` × docs-foundation `106cd283`), `test_costs.py run --changed --from 49e65592` ran in the default checkout: 263 of 267 suites passed. The other two failures are VF-136.
- **Found**:
  - **`test_plan_attempts.PlanAttempts.test_closed_output_after_a_check_is_a_failure_even_with_a_denied_receipt`** (added by `49e65592`) raises `io.UnsupportedOperation: fileno`.
    - Python 3.14's `argparse.ArgumentParser.__init__` calls `_colorize.can_colorize`, which calls `fileno()` on the test's replaced output stream.
    - The test fails at `49e65592` alone and passes with `NO_COLOR=1` or `TERM=dumb`. It fails here under `TERM=tmux-256color`.
    - The author's 174 focused passes most likely ran in a shell without colour.
  - **`targets.test_proof_output.BatchEnvelopeAndBooleanPredicates.test_sparse_guard_negative_selectors_interface_specialization_and_live_replay`** raises `ValueError: the batch verifier failed with exit code 2`.
    - It runs only where `lib/target/release/jvmcontract` is built, and skips elsewhere. The default checkout's binary was built on 2026-11-24, while `lib/src` last changed on 2026-12-21 (`3b0baae6`).
    - Neither side of the merge touched `lib/`, `native_selectors.py` or the test. The stale build is the likely cause.
- **Needs**:
  - The test, or `project_plan.main`, should not depend on whether the terminal allows colour: build the parser before the stream is replaced, or give the test a stream with a `fileno`.
  - The default checkout's `jvmcontract` should be rebuilt, or the test should refuse a binary older than its sources, before a default run here is trusted.
- **Update 2026-12-21**: the plan-attempts test now sets `NO_COLOR` and passes in a colour terminal. The stale `jvmcontract` in the default checkout is what is left.
- **Update 2026-12-26**: the plan-attempts test now covers a terminal with and without colour. Tests that ask the local `jvmcontract` skip a build older than its sources and say so ([round lab-11](../llm-dlc/loops/test-selection-lab-11-results.md#an-old-local-checker)).
- **Closes when**: the plan-attempts test passes under a colour terminal, and `test_proof_output.py` passes in the default checkout.

### VF-137: a started Brief Workflow brief cannot take a review (or any setting) before it lands

- **Status**: closed 2026-12-23. Used live on Boot u11 on 2026-12-21: the review and `holdAfter` were added after the domain had stopped (`ed6312b6aa`), the review ran, the brief landed (`422d9b6aeb`) and the queue held. Settings during a running domain are [VF-139](#vf-139-no-single-command-says-hold-the-queue-once-this-running-brief-is-done-and-each-route-to-it-has-a-trap).
- **Until then**: implemented for a stopped, unlanded domain. Focused tests cover preview, confirmation, interrupted publication, queue hold and review launch. Awaiting watcher confirmation on a real handover. [Procedure](../llm-dlc/durable-briefs.md#adding-a-review-after-the-domain-stops) For the owner of the brief queue (`brief_queue.py`, `brief_intake.py`). The user asked for a review leg on Boot u06 after its domain had started. No supported path could add it, so u06 landed without one at the user's word.
- **Raised**: 2026-12-21 by the watcher (session `6c5c7798…`), on `boot-u06-u10-json-conversion`.
  - Its domain run had stopped at 13:01Z after one cycle; review was `none` from admission.
  - It landed with `brief_queue.py next --finished` under a queue hold (`develop` `4fe587d3`).
- **Found**:
  - **`intake update` refuses.** `brief_intake.prepare` calls `movable()` for every update, a settings-only one included. That function refuses a started Brief Workflow entry: "cannot move: it has started (domain) and is a brief of the Brief Workflow … so its order is kept". While the run was going, it refused with "its run … is under way".
  - **`set` refuses.** `brief_queue.py set NAME review=…` (and `holdAfter=…`) refuses an entry with an intake record: "use intake update and confirm its preview for a reviewed brief".
  - **`brief amend` does not reach the queue.** It rewrites the durable brief file only. The live entry's settings stay as admitted, and a changed `definitionSha256` under a started entry risks the review handover's definition checks.
  - **The queue itself would accept it.** `steps_of` derives the phases from the current settings at each handover, so `review-start` would follow the domain if `review` were set. Only the update paths stand in the way.
  - **`holdAfter` is caught too.** It cannot be armed on a running brief. The watcher used a plain queue hold instead: a running loop does not check the hold, and `next --finished` lands the brief and starts nothing.
- **Needs**: a settings-only amendment for a started entry with no phase running. Position stays fixed. It should allow at least `review*` and `holdAfter` (with a preview and `--confirm`, as for intake). The order guard in `movable()` should apply only when a placement is asked for.
- **Closes when**: `intake update NAME --set review=auto --set holdAfter=yes` previews and confirms on a started Brief Workflow entry whose domain has stopped, and the next `next --finished` starts the review.

### VF-136: the runner's pinned clock contract no longer matches jobs/pipeline.py, so test_loop_inventory fails

- **Retired (2026-12-23, change `plmltwnq`):** this entry names `loop_review`, which is no longer in the repository. See [`llm-dlc/retired.md#factory-review`](../llm-dlc/retired.md#factory-review) for what replaced it and the last commit that has it.
- **Status**: closed 2026-12-23. The test and `loop_review` were removed on 2026-12-23 (`54ac94d65f`), and no other code pins the clock contract.
- **Until then**: open pending a default run of the corrected inventory. The focused clock and reservation controls pass.
- **Raised**: 2026-12-21 by the watcher (session `6c5c7798…`). The `--changed` selection for `600acb41` (208 of 210 files passed) showed it, and it fails at the base commit `10fe2414` too.
- **Found**:
  - `test_loop_inventory.RunnerInventory.test_clock_and_reservation_contracts_share_scope_and_keep_exact_identities` raises `KeyError: 'contractSha256'`.
    - `loop_review/audit_capture.runner_versions` records a version's `contractSha256` only when the scoped admission program read from `jobs/pipeline.py` hashes to the pinned `loop_review/rules.CLOCK_CONTRACT` (`c94cfc40…`).
    - The current `jobs/pipeline.py` no longer hashes to it, so the current runner is not recognised as holding the clock contract.
  - **Candidates.** `rules.py` last changed on 2026-12-17. The `jobs/pipeline.py` commits since then:
    - `20ccd315` (12-20);
    - `c0f0311c`, `5efa3d78`, `6ce33ef0` (12-20 and 12-21);
    - `64dbcf61`, `b19dc7f7`, `3709590a`, `78e64647` (the 12-21 ITL evidence-coverage line).
  - **The neighbouring failure.** `test_writer_upcoming` failed in the same selection because `78e64647` removed `queue_keeping.COLLECTION_WINDOW`. That one is fixed by `1849c681`, which re-exports the batch's value.
- **Correction**: `6ce33ef0` was recognized. `64dbcf61` introduced the first unrecognized scope. Commit `74a0fff12a` registers the exact reviewed scopes for submission observation, post-release recording, collection waits and keeper inventory. Commit `b66b24fc70` adds the scope that reports admission refusals. They retain the same clock contract. The actual runner digests remain distinct.
- **Checked**: all 14 loop inventory tests passed, including rejection of altered timeout and submission code. The adjacent script inventory projection landed in `7835be4ea0`.
- **Recurred** (2026-12-21 17:10Z, the watcher):
  - The same test raises `KeyError: 'contractSha256'` again. It fails at `49e65592`, the tip of the main:9 evidence-coverage stack landed at 16:14Z, and at the merge `506b90e9`.
  - It passes at `106cd283`, the docs-foundation tip built on `6732ce79`.
  - In that stack, `4441df49` ("Clarify handover, CPU quota and comparison evidence checks") is the one commit that changes `jobs/pipeline.py`. It probably adds a scope the inventory has not registered.
  - This showed up in `test_costs.py run --changed --from 49e65592` on the merged tree.
- **Needs**: register the scope `4441df49` changed, as `74a0fff12a` did. Then confirm in the next default run before closing.
- **Update 2026-12-21**: `49afb17a` registered that scope, whose only change is the wording of a warning, and all 14 inventory tests passed. The default run is what is left.
- **Closes when**: `test_loop_inventory.py` passes in the default run.

### VF-132: two qualified release reviews wait for a landing to be published, and a run on the writer line cannot publish or reuse one itself

- **Brief 21, private verification of items 1–4.** [Staging tests](../llm-dlc/tools/test_writer_staging.py)
  publish two synthetic cases through maintenance after a private model reuse, and reconstruct five
  conflicting outputs without replacing local edits. [Private checks](../llm-dlc/tools/test_writer_private.py)
  cover custody, projection lag and collection timing. A delayed-setup test also exposed a
  runner releasing a claim during the view. The [reader](../jobs/pipeline.py) now continues
  to the completed-result spool when that individual claim disappears. The original cases still require watcher readback.
- **Brief 21, private verification of item 2.** Maintenance parks intake until registration lands.
  [Review tests](../llm-dlc/tools/test_writer_review.py) check reawakening and publication.

- **Status**: closed 2026-12-23. All three reviews are published: `jobs/lean.py show` reads 61/61 checked with both sides qualified for the two Brief 12c cases, and gRPC #13083's review is `reported` with the outcome `covered`. Maintenance publishes reviews by itself, and a run reused a published model on 2026-12-22 with no kernel run (lz4-java #181).
- **Until then**: open. For the watcher after landing brief 12c's line, then for main:2 or the user on the items under *Found*.
- **Update 2026-12-14 02:46 UTC, item 1 done** (the watcher):
  - **Landed.** 12c was landed with its pre-landing review (agy, `029b5685`), at `b5e1aa44`.
  - **Published.** Both reviews were published from the integration checkout (`896cc6bb` Codec, `c26a5908` lz4-java).
  - **Checked.** `jobs/lean.py show` reads, for each: model `xxh32-stripe-stream/v1`, 61/61 checked, both sides qualified, and no unmet premise in the registered domain.
  - **Open.** Items 2 to 5 remain for main:2 or the user.
- **Update 2026-12-14 03:53 UTC, gRPC Java #13083 published too** (the watcher):
  - **Landed.** 13c was landed with its pre-landing review (agy), at `0807005d`.
  - **Published.** `brief_queue.py project-publish https://github.com/grpc/grpc-java/pull/13083 --revision b73115867acdc501984e037440702a01498cffaa --assessment channel-termination-1` gave `reported` (`70d6abfa`): six original-JVM side conclusions, no open formal side, no maintainer question.
  - **Not shown by `report`.** `brief_queue.py report` lists queue entries, not project assessments, so it does not print this review. The *Closes when* line should name another reader for it.
- **Update 2026-12-14, item 5 fixed and items 2–4 scoped to Brief 21** (workspace `writer-unblock`):
  - **Item 5 closed:** `test_review_phase.py` was fixed on `develop` in `8ae43b09` (Brief 20), which mocks `brief_queue.run_common.enclosing_loop` to `None`.
  - **Items 2–4 tracked in:** [`llm-dlc/loops/21-writer-hardening.md`](../llm-dlc/loops/21-writer-hardening.md) (Workstreams 2 and 4).
- **Raised**: 2026-12-14 on vm-1 by the run `proof-follow-ups-3` ([brief](../llm-dlc/loops/12c-proof-follow-ups-3.md), [results](../llm-dlc/loops/proof-follow-ups-3-results.md)). Kernel jobs `20261214-013000-stripe-boundary-code-first-9fea6a9f` and `20261214-014000-stripe-boundary-lz4-first-27454a7b`.
- **Found**:
  1. **Both kernel jobs passed and both sides of both comparisons are qualified in the collected application receipts, and neither review is published.** `brief_queue.py project-publish` from the run's workspace answers "awaiting canonical case ... at TIP": on the writer line a review is prepared from the canonical line, and the run's commits, which hold the two cases, are prepared and not admitted. That is as the brief asks (the run lands nothing), so the publication is a step after landing.
  2. **Nothing publishes them by itself.** The collector's `ReviewEvidenceAvailable` events for the two jobs joined the `review-intake` deliveries that no operator drains ([VF-131](#vf-131-the-local-commit-writers-first-live-use-every-commits-metrics-delivery-fails-and-admission-deliveries-and-a-sessions-first-capture-need-attention), item 9), and they were raised before the cases were on the line.
  3. **A plan written inside a run cannot take a validated model from a review of the same run.** `route.lean.reuseModel` names a published review by its digest. The lz4-java plan was meant to bind the model the Codec review validated, with no second kernel run; it runs the kernel itself instead (13 s of CPU, the same model identity).
  4. **Collected results reach a run only by a merge.** The 14 arm jobs were recorded on the canonical line, which did not hold the commit that announced them. The run merged the line into its own (`jj rebase -r @ -d @- -d TIP`, no conflict) to have the records in the tree its kernel jobs read, and will have merged it a second time for the kernel jobs' outputs. `jobs/README.md` says "merge that commit" for `recorded-elsewhere` and does not say who does it on a writer line.
  5. **`llm-dlc/tools/test_review_phase.py` fails inside a run's loop.** `test_dirty_zero_commit_workspace_midrun_review_none_and_waiver_while_held` calls `brief_queue.py`, which refuses a kind's settings "from inside the loop feature-loop-single-proof-follow-ups-3". It was chosen by `test_costs.py run --changed` after the merge and has nothing to do with the change.
- **Needs**:
  - The watcher, after the landing: from the integration checkout,
    `python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/apache/commons-codec/compare/beafa49f88be397f89b78d125d2c7c52b0114006...af7b94750e2178b8437d9812b28e36ac87a455f2 --assessment stripe-boundary-codec` and
    `python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/lz4/lz4-java/compare/45639f68a3c46df4ddb17ec28ce05738272e3349...78eae489e8163e4df56735a79dd8ef9c4f4ec056 --assessment stripe-boundary-lz4-warm`, then `python3 jobs/lean.py show CASE` for each. Each should read 61/61 checked and both applications qualified, as the run's own readback with the publisher's validator did.
  - The watcher, after landing brief 13c's line (added 2026-12-14 by the run `proof-backlog-sweep-3`, [results](../llm-dlc/loops/proof-backlog-sweep-3-results.md)): a third review waits the same way. gRPC Java #13083's `channel-termination-1` was registered in a prepared commit (`d38a45880881`), its job `20261214-025623-pr-grpc-java-13083-f-review-36330a8f` passed and was recorded on the canonical line (`3bd1f7b59b10`), and `project-publish` from the run's workspace answered "awaiting canonical case". From the integration checkout:
    `python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/grpc/grpc-java/pull/13083 --revision b73115867acdc501984e037440702a01498cffaa --assessment channel-termination-1`. It should read `reported`, primary outcome `covered`, with six finite original-JVM conclusions and no unexpected difference, as the publisher's own preparation did when the run ran it privately on the same registration and receipt. That run did not merge the canonical line into its own: it read the job's records from the commit that holds them.
  - main:2 or the user, for items 2 to 4: who drains review intake on the writer line, whether a run may be handed a published review mid-run, and who merges collected results into a run's line.
  - Item 5: the test should set the loop guard it needs, as the other tests of stand-in runs do, or be left out inside a loop.
- **Tracked in**: this entry and the run's results page.
- **Closes when**: `jobs/lean.py show` prints a covered review for both Brief 12c cases and `brief_queue.py report` prints a covered review for gRPC #13083 `channel-termination-1` from the landed line, and items 2 to 5 have an owner or a fix.

### VF-126: measure when a second domain model earns its handoff

- **Status**: decided by the user, 2026-12-23. Retired. In practice another model reviews each product brief before it lands, and five briefs ran side by side on 2026-12-23 without a conflict. Nobody plans a controlled comparison.
- **Until then**: open, deferred by the user while the proof product is evolving.
- **Raised**: 2026-12-07, reviewing Jackson Core #1825 in the concurrency proof library. Its sixth and seventh rounds each returned one assessment of the same PR. The first began at prepared exchange sites and the next began at public method entry. Both used the same domain model. [Round 6](../llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/6/declaration.json) · [Round 7](../llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library/7/declaration.json)
- **Found**: these runs show the cost of repeated handoffs and leave two distinct benefits unmeasured. A different model might catch a missed assumption or propose a better control. Once routine PR work stabilizes, simultaneous domain sessions on independent PRs might reduce elapsed time.
- **Needs**: when prioritized, compare each option separately against one continuing domain session with the same pins, obligations and budget. For a second perspective, record what evidence the reviewer saw and which new issues survive replay. For parallel routine proofs, measure end-to-end time, compute and model cost, stalled jobs, conflicting edits and integration rework. Keep brief generation and setup comparable across trials.
- **Closes when**: the trials support a decision about when to use each option, or the user decides to retire it. VF-122 through VF-124 track the earlier session mechanics.

### VF-124: a family's proving session can start as a compacted fork of its brief's own session; it is built on stand-ins and has not run live, and this is what its first live round is read for

- **Retired (2026-12-22, change `zqpnmsmw`):** this entry names `brief_queue.py families` and `fork_record.py`, which are no longer in the repository. See [`llm-dlc/retired.md#families-and-rounds`](../llm-dlc/retired.md#families-and-rounds) for what replaced them and the last commit that has them.
- **Status**: closed 2026-12-23. Forks and families were removed on 2026-12-22 and 23. Forks did run live before that; their records are in `llm-dlc/loops/forks/`.
- **Until then**: open (nothing of it has run live; forking is off for every family until the watcher sets it)
- **Raised**: 2026-12-06 on `claude-vm`, by the run of [`in-the-loop-forked-proving-sessions-brief.md`](../llm-dlc/loops/in-the-loop-forked-proving-sessions-brief.md). No verification job was submitted and no model was called. Results: [`its results page`](../llm-dlc/loops/in-the-loop-forked-proving-sessions-brief-results.md).
- **Found**: the brief's eight items are built and shown on stand-in `claude` and `codex` executables: the first case of a family whose settings say `members.domain.session=parent-fork` starts as a fork of the session its brief's last leg ran in, on the brief's client, compacted before its first text; the fork lives for a round or for the brief (`members.domain.forkLife`); a fork case works in the whole checkout under a view that asks to narrow, and its receipt says so; a committed record for each family (`llm-dlc/loops/forks/FAMILY.md`) carries what earlier forks did; a flagged session is never forked or asked; and a view narrows a checkout only when it says `narrow: true`. A read-only replay on the live queue's file says what each brief's first case would fork (the table in the results page; `brief_queue.py families forks` prints it). Three independent reviewers then read the change and found 30 defects and several tests that could not fail: a restart after a standing copy that never compacted it and never sent the first text, a Codex fork made under the machine's defaults instead of the run's model and effort, a provider flag's reason that would have reached the committed record, a question fork that could delete the asked session's own transcript and still report it unchanged, a flag check that passed when the queue's file could not be read, a fork over its compaction point that was replaced by a cold session, and others of their kind. All are fixed, and each fix has a test that fails when the fix is taken out (checked on a scratch copy, fix by fix).
- **Needs**:
  1. **The watcher, at the landing**: read `python3 llm-dlc/tools/brief_queue.py families forks` first, then set `members.domain.session=parent-fork` and `members.domain.forkLife=round` with `families set` for each family that delegates. The Astra parents (Codex `gpt-6.2-astra` at max, continuing `c3caedf3`) are the concurrency library, Lean hardening-5, proof-follow-ups and Kafka 30-PR; the Fable parents (continuing `2dca147d`) are pr-first-attempt-evidence and continuous at high and transfer-10 at xhigh. The brief listed proof-follow-ups among the Fable parents; the user confirmed on 2026-12-06 that the queue is right. Kafka's setting waits for the user's decision on its rounds 4 and 5.
  2. **The watcher, at the first live fork** (the concurrency library's next round), read for the following, and record here what differs:
     - the Codex fork of `c3caedf3`: the run's record says `fork.parentLog: unchanged` (the thread may predate Codex 0.174, and a fork of such a thread was not probed), the copy's first turn runs on the brief's model and effort, `exec resume` takes the thread the app server made and compacted, and what the compaction and the first cycle cost;
     - the parent after the fork: its binding and its thread log as they were, and its own next leg continuing where it stopped;
     - the first text as the fork reads it: whether it works only in its own checkout, and whether it reads the family's record before its first case;
     - a story in `fork-story.md` at the end of a case turn, taken into the record at the landing (`fork_record.py check KEY` says when one is missing), and the brief's curation when the round is back;
     - the record's refresh put off while the brief is at work (`fork-record-deferred` in the queue's log) and written at the next landing;
     - the fork closed at the round's seal, and the next round's first case forking the brief's session as it then is;
     - the first Claude Code fork (a Fable family): how large the compacted copy of a long session is, and what the fork makes of the turn text's words about a watcher;
     - the first `fork_record.py ask`, if a fork uses it: the asked session unchanged, the question session gone, the row in the entry and the cost in the asking case's run.
  3. **The user**: the decisions taken in the build, listed in the results page for them to confirm or overturn: a `blind` member keeps a session of its own under `parent-fork` (which leaves the Kafka brief's blind arms what they are); a session whose entry was held by policy before the queue kept a list of flagged sessions counts as flagged; a forked run of any kind owes its first text until a first cycle was answered, so a restart of a several-agents fork that ended before its first text now sends the first text and not the continue message.
  4. **The user**: what the Kafka 30-PR brief's rounds 4 and 5 become now that a view does not narrow unasked. Nothing of that brief was changed.
  5. **The user**: whether a fork's story and the brief's curation are to be enforced. Today a turn that lands without a story is said in the record and by `check`, and a brief that did not curate is told again at the next round; nothing waits for either.
  6. **A later brief** (the hardening brief): work messaged into a turn that is under way, and a session that chooses among the cases that wait. Also left: a hand-run `single_run.py start --fork` of a flagged session is not refused (the queue refuses a flagged parent, and `single_run.py` does not read the queue).
- **Answered** (the user, 2026-12-06, relayed by the advisor; applied by the watcher):
  - **1 (the watcher, at the landing)**: done at the landing (`0cd85ee80a45`). `members.domain.session=parent-fork` and `members.domain.forkLife=round` are set for the concurrency library, Lean hardening-5, proof-follow-ups, pr-first-attempt-evidence, continuous and transfer-10. proof-follow-ups stays an Astra parent (the user, who said the brief was wrong to list it among the Fable parents). Kafka 30-PR is not set: its forking stays off until item 4 is answered.
  - **3**: confirmed as built, every build decision the results page lists and the two review changes.
  - **4**: answered (the user, 2026-12-09 and 2026-12-12). Kafka 30-PR runs as 30 assisted-only first attempts (`pairedComparisons: 0`, no blind arms) in the whole checkout without `narrow: true`; member forking stays off for Kafka.
  - **5**: no hold for now. A missing story or curation stays a note. The advisor reads the library's first live forked round for whether stories and curation happen, and the hardening brief (item 6) decides with that evidence.
  - The run's side workspaces `fps-client`, `fps-views` and `fps-record` held nothing that was not on the line and are forgotten at the user's word.
- **Tracked in**: this entry and the results page. Related: VF-122 (what a proving session is: updated there), VF-123 (the first live use of a proving session at all, which this now precedes for the library), VF-046 (a flagged session is not continued, and now not forked), VF-061.
- **Closes when**: the watcher has seen each item of 2 run live once and recorded what differed (items 3, 4, and 5 are answered).

### VF-123: the fixes after the first live rounds are built and replayed, and none has run live; what the first live use is read for, and what is left

- **Retired (2026-12-22, change `zqpnmsmw`):** this entry names `brief_queue.py families`, which is no longer in the repository. See [`llm-dlc/retired.md#families-and-rounds`](../llm-dlc/retired.md#families-and-rounds) for what replaced it and the last commit that has it.
- **Status**: closed 2026-12-23. The live uses it waited for went with families and rounds on 2026-12-22. Its items 3, 4, 5 and 7 were answered or fixed.
- **Until then**: open (nothing of it has run live; the items below wait for the watcher, the user or a later brief)
- **Raised**: 2026-12-06 on `claude-vm`, by the run of [`in-the-loop-round-workflow-fixes-brief.md`](../llm-dlc/loops/in-the-loop-round-workflow-fixes-brief.md). No verification job was submitted. Results: [`its results page`](../llm-dlc/loops/in-the-loop-round-workflow-fixes-brief-results.md).
- **Found**: the twelve faults the first three live rounds showed (a setup landed before its record, plan pins that setup never read, a review that could not be found, a sealed round's member started by a landing, a hold that did not hold, a turn that went to the wrong family, phases left unlanded, home paths in the queue's records, filter stops read as blocked cases, a parent that could not choose its members' model, a fresh session for every case) are fixed and each is replayed read-only on this machine's records. Three independent reviewers then reproduced 34 defects in the change and named 13 more: rules that held in the tested path and not beside it, a watch that never sealed a round, proving sessions whose second case could not have started for real (the stand-in tests stood in for the check that refuses), and an edit to a helper that two questions register by digest. They are fixed, with what is left on purpose listed in the results page (*The review round*).
- **Needs**:
  1. **The watcher, at the landing**: `familyPassLimit` was raised to 100 by hand on 2026-12-06 and can go back to 3; transfer-10 and proof-follow-ups are held in the dead-letter list by a person's hold, which a park (`brief_queue.py families park KEY --until word`) now says without a dead letter. Releasing them stays the user's.
  2. **The watcher, at the first live use of each**, read for the following, and record here what differs:
     - a continued setup leg (`setup-continued` in the queue's log, at most twice a run) and a setup record written by the notes step (`recordWrittenBy`);
     - a member released on declared settings: `rounds` shows what each phase resolved to and where it came from, and no phase starts on anything else;
     - the first proving session (transfer-10's, with `families set KEY members.domain.session=family`): the second case's start in the session's workspace, the line taken in before its turn, and a landing from that workspace held to the case's own scope. None of these has run beyond the start's check of whose workspace it is;
     - a case of a proving session that is set aside with its turn not landed: the cases behind it wait until `release`, `remove` or `hold NAME --policy provider-filter-stop` says which it is. If that happens often, the cases behind it need a way on that does not wait for a word;
     - `brief_queue.py watch` beside a real run: one report for each thing that happened, and a round sealed without a `next` by hand;
     - a policy hold on a real entry, and its round's seal (`heldByPolicy` in the receipt).
  3. **The user**: the lines already published that name the home directory (109 lines in 43 files under `llm-dlc/loops/` and 72 in 56 setup-record files on `develop`; the table is in the results page): leave them, or have them rewritten.
  4. **The user**: `CLAUDE.md` is theirs. Two lines are proposed in the results page (*What waits*): paths in commit messages and records, and raw listings kept in files.
  5. **The user**: whether the home is to be matched only as a whole path component. Today `/home/annette` reads as the home of `ann`, in the redactor and so in the commit refusal; narrowing it is a change to `redaction_rules.py` with a stamp run.
  6. **A later brief**: what a proving session cannot do yet (take work while a turn is under way, choose among the cases that wait, decline one, be its parent's own session), under *Proving sessions* in [the planning handoff](../docs/planning-triage.md); `case_material.py check` counted at a generated brief's landing instead of being advice; a job that finished before its phase's leg ended and was collected after, for the generate and domain phases; the pipeline's own records, which name the home by design.
  7. **The storage tooling's owner**: `pipeline.py status` in a sandboxed session fails with "read-only database" (it opens the private archive's journal for writing). Reported by the first narrowed worker on 2026-12-06 and left to its owner, as the brief says.
- **Tracked in**: this entry and the results page. Related: VF-122 (proving sessions: built here, to be judged at their first live use), VF-061 (the policy for a filter stop: unchanged; the two readings of the 2026-12-06 stops stay open, since nothing may be tried on the stopped material), VF-120, VF-121.
- **Closes when**: the watcher has seen each item of 2 run live once and recorded what differed, and the user has answered 3 to 5.

### VF-122: proof work for a case starts in a fresh session, though most proof successes came from long-running sessions

- **Retired (2026-12-22, change `zqpnmsmw`):** this entry names `tools/rounds.py`, which is no longer in the repository. See [`llm-dlc/retired.md#families-and-rounds`](../llm-dlc/retired.md#families-and-rounds) for what replaced it and the last commit that has it.
- **Status**: closed 2026-12-23. One domain session proves all cases of a brief: the user's decision of 2026-12-09 (`a72ee1e8f1`), and `proofMode: single-parent` is the only mode since families were removed on 2026-12-22.
- **Until then**: open. The user deferred it on 2026-12-06, to revisit later. Nothing is changed meanwhile: concurrency transfer-10 keeps the settings the user gave it that day (Fable 5.2 at xhigh, `session=new`).
- **Built since** (2026-12-06, item 12 of `in-the-loop-round-workflow-fixes`, after the user wrote "That was my intention before" into its brief): option 2, as a setting and not as a default. A member's domain phase may say `session: family` (or name a kept session by its key), and the family's case proofs are then turns of one session for each client, one at a time, each case with its own run and record, labelled `assisted` ([`llm-dlc/specification.md`](../llm-dlc/specification.md#families-and-rounds), *Proving sessions*). Nothing uses it until a family's settings or a round's declaration say so, the pull-requests kind's defaults are unchanged, and no proving session has run: VF-123 says what its first live use is read for. Not built: a case messaged to a session whose turn is under way, a session that chooses among the cases that wait or declines one, and a member in its parent's own session.
- **Built since, second** (2026-12-06, `in-the-loop-forked-proving-sessions`, on the user's word that the pattern "has worked really well for us in the past and is much better than starting from a fresh context window"): option 1 joined to option 2, again as a setting. With `members.domain.session=parent-fork` a family's proving session starts as a fork of the parent brief's own session, compacted before its first case, on the parent's client; the parent's session is never written, and the fork is thrown away when its round is sealed (`forkLife=round`, the default) or when the brief ends (`brief`). A flagged session is not forked: the case then starts fresh and its receipt says why. A committed record for each family (`llm-dlc/loops/forks/FAMILY.md`) carries what earlier forks did to the next one. What a proving session is changed in one respect: it need not start knowing nothing, and a case of it is then labelled with what its session was forked from (`outcome.effective.fork`). `session=fresh` stays the default and nothing uses a fork until a family's settings say so. Nothing of it has run live ([`llm-dlc/specification.md`](../llm-dlc/specification.md#families-and-rounds), *A forked proving session*; the results page of the brief says what the first live round is read for). Still not built: a case messaged to a session whose turn is under way, and a session that chooses among the cases that wait or declines one.
- **Raised**: 2026-12-06 by the user, after the concurrency library's first three delegated rounds. Written up by the advisor session.
- **The user's observation**: "The vast majority of our successes have been using a long running session for proofs, as opposed to spinning up a new one." A case's proof work could instead run in a fork of another session, or one longer-running session could take several cases' Proof Workflows in turn.
- **Found**: how sessions are chosen today.
  - **A brief's own run** continues one session across briefs by default (`session=previous` in `llm-dlc/loops/brief-kinds.json` for both kinds). The concurrency library ran in such a session (Codex `c3caedf3`). During the rounds it extended the native checker to VarHandle array exchange, recovered its members' setup faults, and modelled the protocol (657 TLC records, 656 transitions checked by an independent reader). It met no filter stop.
  - **A round member's case phases** (generate, setup, domain) start fresh sessions. The dispatcher forces a fresh session for case phases, and a round's view declares `session: fresh` unless it is a `fork` view (`llm-dlc/tools/rounds.py`, `MODES`), which names the session it forks (`forkOf`) and must say why the inherited context is admissible.
  - **After a filter stop**, the next Astra run starts in a fresh session (VF-046, the rule since 2026-11-24).
- **What the fresh member sessions showed on 2026-12-05/06**:
  - **The rounds' results:** round 1 returned 0 reports of 3, and round 2 returned 1 of 2. The losses were mostly workflow faults (`in-the-loop-round-workflow-fixes`).
  - **Re-reading the basics:** each member's domain run spent its first minutes reading what a long session already knows (`llm-dlc/project-proof.md`, the operating notes, the README's procedure).
  - **Filter stops:** both of the night's provider filter stops were fresh member sessions, 2 to 6 minutes in (VF-061). A short, new session holds nothing but the case, which may make it read like vulnerability research. That is a hypothesis.
- **The options to weigh**:
  1. **Fork.** Fork a parent's or a proving session for each case: rounds already support it. A fork carries the parent's history, including any flag the provider put on it (VF-046: a flagged session's fork was refused too). It also carries the parent's knowledge of the repair, so a fork is assisted, not independent.
  2. **One long session.** One longer-running proof session takes several cases' Proof Workflows in turn, compacting between them, as a brief's run does across cycles. This keeps what the session has learned about the tools and methods. It loses the per-case independence that fresh sessions give. The user prefers advancing the product to evaluation rigour, so blinding and independent grading are not goals here.
  3. **Fresh where it pays.** Keep fresh sessions only where a round needs an independent reading, and use 1 or 2 otherwise.
  4. **Settings per case.** Whichever is chosen, a parent's member settings (`in-the-loop-round-workflow-fixes`, item 11) are the place to say it, per phase and per position.
- **Also to settle**: whether transfer-10's own run should continue an existing proving session instead of `session=new`, and which session should be kept for later proving. The user wanted the Fable session transfer-10 starts kept as an optional alternative.
- **Tracked in**: this entry. Related: VF-046, VF-061, VF-120, and the brief `in-the-loop-round-workflow-fixes`.
- **Closes when**: the user has decided how case phases choose their sessions, and the queue does it.

### VF-120: a product brief now delegates rounds of proofs and the queue works one family at a time; what was shown on stand-ins, what history showed, and what is left

- **Retired (2026-12-22, change `zqpnmsmw`):** this entry names `await-round`, `brief_queue.py delegate`, `brief_queue.py families`, `brief_queue.py rounds` and 4 more, which are no longer in the repository. See [`llm-dlc/retired.md#families-and-rounds`](../llm-dlc/retired.md#families-and-rounds) for what replaced them and the last commit that has them.
- **Status**: closed 2026-12-23. Rounds and views were removed on 2026-12-22. 21 rounds had come back sealed by then.
- **Until then**: open (the first live round has not run; five items below wait for the watcher, a person or a later brief)
- **Raised**: 2026-12-05 on `claude-vm`, by the run of [`in-the-loop-parent-child-assembly-operations-brief.md`](../llm-dlc/loops/in-the-loop-parent-child-assembly-operations-brief.md). No verification job was submitted. Results: [`its results page`](../llm-dlc/loops/in-the-loop-parent-child-assembly-operations-brief-results.md).
- **Found**: until now the cases a brief submitted waited behind the brief itself, and Kafka's 30-PR brief asked for five hand requeues. Built: families and the one-family selection (`llm-dlc/tools/families.py`), the runner's gate (`jobs/family_gate.py`), round declarations, membership records and results receipts with the `await-round` handoff (`rounds.py`, `round_handoff.py`), declared write scopes with a stale-base hold at the landing, and views (`worker_view.py`). On stand-ins, Kafka's plan as committed runs as five rounds of 6, 6, 6, 12 and 12 memberships (30 comparisons, 42 first attempts) with six evaluator phases and five handoffs, and the receipts, the family's total and the runs' records give the same cost. Read-only, the held batch `ad6115c7…` shows 12 positions (9 reported, 3 withdrawn) and $274.25 over 30 executions, unchanged. A worker under a declared view is confined in its own checkout and in what its submission is given; the repository's history, other checkouts, the web and other sessions' logs are detected from its log afterwards, not closed. Two independent reviewers then found 29 defects in the first two commits, with a probe each: a family that could not be brought back by the operator's word, two ways for a family to hold the queue for ever, round records left uncommitted by a cut-off seal, a blind worker's checkout that still held its sibling's job results and session summary, files a worker wrote outside its checkout that were in no commit, a landing that read its write scope from the worker's own checkout, and detection that marked clean members and missed common routes. All are fixed in the third commit, each with a test (the table is in the results page, *The review*). The same two reviewers then read the third commit and found 16 more, two of them regressions of its fixes and two that would have stopped a live round: with real session logs on the machine no view was ever enforced (the logs `adopt-logs` stores sat in the hidden trace folders, so the checkout was made whole again), and every `sync.py commit` in a narrowed checkout failed its check for want of the other sessions' manifests. Other sessions' trace folders are therefore left in a worker's checkout and watched, not hidden; the fourth commit fixes these with tests and says what it left (*The second round* in the results page). A third pass on that commit confirmed all 16 fixed and found 12 further things, most of them older: a release that failed half way had already started a case, one GitHub outage at release refused a member for good, and a wildcard read of the stored logs went unreported. Nine are fixed in the fifth commit and three left with reasons (*The third pass*).
- **Needs**:
  1. **The watcher**: the first live `await-round` on a small round, watched with `brief_queue.py rounds` and `families`. The procedure is in the [operating notes](../llm-dlc/operating-notes.md#a-briefs-rounds-and-the-one-family-queue-what-the-watcher-says-and-does).
  2. **The user**: their analysis copy of the Kafka brief (`~/code/scripts/analysis/apache-kafka-30-pr-project-affinity-brief.md`) is now behind the queued copy, which delegates.
  3. **The user**: `CLAUDE.md` is theirs. Proposed line, under *Runs*: "A product brief that needs proofs delegates them in rounds (`brief_queue.py delegate FILE`, then end the turn; the watcher's word is `await-round`) and is started again by the queue when the round is back; it never asks to be requeued. The queue works one family at a time (`brief_queue.py families`, `rounds`): [`llm-dlc/specification.md`](llm-dlc/specification.md#families-and-rounds)."
  4. **A later brief**: a boundary a worker's session cannot leave (file system and network), a member started as a fork, pinned tool revisions for a round's children, and cases at work beside their evaluating brief. All four are under *Rounds and isolation* in [the planning handoff](../docs/planning-triage.md), with what stays in every checkout (the generated indexes, the other sessions' trace folders, other cases' setup records) and what detection cannot see (a line under 60 characters, a paraphrase, a Codex subagent's thread). A narrowed checkout whose commit check needs no other session's folder would let the trace folders be hidden: it is a change to `sync.py`'s check, adopt-logs and rendering, and is not built.
  5. **The watcher, at the first live round under a view**: the checkout hides every record a run made since the view's snapshot that is not the worker's own, except the trace folders. No real setup or domain phase has run in such a checkout, and no real `sync.py commit` on this repository's own tree (the reviewers ran one in a stand-in repository). Read the first one's record for `enforced: false` and its reason, its log for a tool that misses a hidden file, and its commits for a check error or a `NOT in the commit` line; each is a change to `worker_view.hidden`, recorded here.
- **Tracked in**: the results page, and *Rounds and isolation* in [the planning handoff](../docs/planning-triage.md).
- **Closes when**: a live round has gone out and come back once with its receipt, and items 2 and 3 are decided.

### VF-119: byte-slice decoding blocks the independent second-EOF proof

- **Status**: closed 2026-12-23. The unchanged strict claim holds over all 5,578 inputs: job `20261215-093430-backlog-23-stage2-r05-89846966`. The constructor is modelled since `3c57169e2e` (2026-12-13).

The separate decoder in example 341 reaches `chunks.Decoder.decode:9`, the `String(byte[], int, int, Charset)` constructor, while its chunk cut is symbolic. Strict native execution refuses the constructor before reaching the EOF predicate. The original JVM repeated EOF on every one of the 5,578 histories, including all 5,448 with incorrect text. The independent reader control kept the text and reported a further character after EOF. Closing the original strict claim needs the constructor's used slice semantics and exceptions, or an original-entry partition proof covering the entire guard. [First full-domain checker attempt](experiments/formal-verification-opportunities/receipts/20261205-065203-formal-stream-baseli-monolith-eof-separat-7fcafcad/result.json)

### VF-117: a review's first lines now say what it found wrong, and every finding reaches one list; what the replays showed and what is left

- **Status**: decided by the user, 2026-12-23. Everything the brief asked for runs live. The eight pages of the held batch keep their old first lines. Sorting the candidates is [VF-113](#vf-113-remaining-defect-claims-in-published-reviews-are-not-triaged).
- **Until then**: open, for what is listed under *Left open*. Everything the brief asked is built, each part with a test that fails on the code before.
- **Raised**: 2026-12-04 by the run `in-the-loop-review-defect-register` on vm-1 ([brief](../llm-dlc/loops/in-the-loop-review-defect-register-brief.md), [results](../llm-dlc/loops/in-the-loop-review-defect-register-brief-results.md)), after [VF-113](#vf-113-remaining-defect-claims-in-published-reviews-are-not-triaged).
- **Found**: a review's first lines said "covered", "open" or "refuted", and what it had found beyond the pull request's own question was read only by whoever opened the claim that held it. Jackson Core #1818's page said nothing at its head of the two behaviours its merge changed. Commons Codec #455's and Commons Numbers #225's said "Primary intent — refuted" of a fix that held. Nothing carried a finding to the register (VF-065), which gained no entry in eight days while 49 reviews held 71 claims registered as remaining defects. Maintainer questions waited in their own pages.
- **Built**:
  1. **The first lines are generated from the claims and their observations** ([`review_findings.py`](../llm-dlc/tools/review_findings.py), `test_review_findings.py`): under *What this review found*, what the merge changed that the review registered as a defect, with what each revision was observed to do; then each claim the fix side did not bear out; then what the pull request left in place; then a registered defect seen on one revision only, one a revision did not bear out, and a prediction neither revision bore out. Then the pull request's own question as the comparison it is: "the bug reproduced on the parent, and the fix holds on the merge", never a bare "refuted" where the fix held. The words say what was registered and observed and conclude nothing more: a side that threw where a value was predicted is said as that, and a differing observation is "a candidate regression until someone has classified it". What a claim covers and what stays open are as they were, and `primaryOutcome` keeps its word for the tools that count it.
  2. **Every finding is a candidate by itself.** Publication writes them into `review.json` (`findings`), each with an id made from the pull request, the two revisions, the kind and the claim, so that publishing again and a later assessment that keeps the claim give the same id. [`review-candidates.md`](review-candidates.md) lists the candidates of every published review, read from each record's claims ([`review_candidates.py`](../llm-dlc/tools/review_candidates.py), `test_review_candidates.py`), and every landing renders it again and commits it alone when it changed (`landing.py`, `test_landing.py`). A finding of an earlier assessment that the newest review of its pair no longer shows stays listed and says so. The page is treated as generated wherever a landing looks: two lines that both rendered it merge, an uncommitted copy on the line is dropped, and one a workspace left uncommitted does not stop that workspace's landing.
  3. **A classification has a place**: `verification/review-candidates.json`, written by `review_candidates.py classify` and by no publication, with who decided, why, the evidence and the observations it was made for. A candidate whose observations changed since is asked again; an unclassified one stays on the page; a regression candidate on a merged revision is listed above the rest. A candidate the register holds is recognised, by `--entry N` or by an entry of VF-065 that cites its id, and listed with that entry.
  4. **The planner is asked, lightly**: the brief author's fourth rule and the Proof Workflow's own prompt now name a defect that is newly wrong where the parent was right, ask what each revision should do, and say to register none without a reason.
- **What the replays showed** (read-only, [`verification/experiments/review-defect-register/`](experiments/review-defect-register/replay.py)): the list reproduces VF-113's count from the records, 71 claims in 49 pull requests, 29 differing, 36 the same on both revisions, 6 unobserved. It also holds Maven #12744's and Commons Imaging #551's questions and Micronaut #14581's failure on its merged revision, and three things nobody had listed: Resilience4j #2507's question, JUnit #6281's `q1` and `q2` (the merge did not record what the plan predicted) and Commons CLI #443's `all-padding`. Entries 30–32 are recognised as registered (nine candidates). Jackson Core #1818's page heads with its two regressions and their values; Jackson Core #1693's, rendered into scratch only, heads with the lost recycler; both assessments of Commons Codec #455 and Commons Numbers #225's read "the bug reproduced on the parent, and the fix holds on the merge". Publishing every record again in a copy gives the same 80 candidates and the same bytes the second time, the findings stored in each record are the ones the list takes from its claims, and a classification made in between is kept.
- **Earlier reviews**: the 152 pages published before, outside the held batch, were given the first lines in place, and nothing else of them changed: `rerender` puts the lines into the published page, and for the 99 of them that today's renderer still reproduces the result is byte for byte what rendering again gives. The other 53 were published by an earlier renderer whose later lines (the wording of an observation, for one) are kept as they were. Five source-scope reviews have nothing to add. **The batch `ad6115c7…` was read and listed, never rewritten**: its 21 published review files have the bytes they had ([`held-batch.json`](experiments/review-defect-register/held-batch.json) records each digest and the replay holds them to it), their findings are on the list, and the new first lines of its eight claim-bearing pages exist in scratch only. `rerender` leaves a held batch's comparisons by itself, from the hold's own record, and refuses to rewrite any page while that record cannot be read.
- **Reviewed before it was committed**, by two readers who had seen none of the work, each with the brief and the diff, and probes on made-up checkouts. They reported 5 high, 10 medium and 16 low; no record was found corrupted, and the 152 pages were confirmed to differ from the line's only in their first lines. Fixed, each with a test: a run that classified in its own workspace could not land once the line had rendered the page again; `rerender --scratch` pointed at the checkout overwrote published pages; a held folder spelled with a trailing slash was not held, and a bare `rerender --write` rewrote the held batch; a registered defect the JVM did not bear out was headed as one that was observed; "the bug reproduced" and "the change does not fix it" were said of a fixture that threw; the harness sentence was said of a control failing on the merge alone; one record of an unexpected shape stopped the whole list and could make a landing raise; a page whose commit failed was never committed again. Fixed with no test of its own, since no test loads the experiment: the replay had two checks that could not fail. **A third reader then reran both sets of probes on the fixed code** and looked for what the fixes had broken: all five high defects fixed, no new high one, two new medium and seven low. The two medium are fixed with tests: a workspace that left only the generated page uncommitted was told it had nothing uncommitted and its landing was then refused; and a hold whose record could not be read (a conflict in the file, a missing queue log) held nothing, without a word, so that a bare `rerender --write` would have rewritten the held pages. So are the three record shapes that still ended `list` in a traceback, "committed" said where `sync.py` had made no commit, a second intent line beside a link to a previous assessment, and the wording edges that could be closed without touching a published page. Every mutant either reader wrote is now caught by a test. The fixes of this last round were tested and not reviewed again.
- **Left open**:
  1. **61 candidates are unclassified**, 25 of them regression candidates on a merged revision: VF-113's triage. This run recorded only what the records already decide: the nine of entries 30–32, by the register's own words, Micronaut #14581's three as an artefact, and Logback #1077 `q5` as left in place.
  2. **The held batch's eight pages get their first lines when the hold ends**: `python3 llm-dlc/tools/review_candidates.py rerender --write`, once `java-pr-proof-transfer-20` has frozen its ledger and the batch is released. A review published from now on has them from its publication. Spring #37003, the batch's one position with no `add` line in the queue's log, is held by `--except` alone; its source-scope page has nothing to add.
  3. **A review's page does not show a candidate's classification.** It links the candidate on the list, where the classification is. A review's bytes therefore never change because someone classified something, and a claim classified an artefact, or left in place as Logback #1077's `q5`, still heads its review as "changed by the merge" until the plan drops or reregisters it.
  4. **A differing observation is a whole string that differs.** One observed string can carry the defect and the fix, and the first lines cannot tell which part changed: they say "candidate regression", and the classification says which.
  5. **Not read as findings**: a linked caller's narrower questions, a bytecode inspection and a protocol model, which a reassessment attaches to a review with verdicts of their own; a claim that is open on the fix side for an operational failure. A parent that alone misses its prediction is deliberately none.
  6. **One candidate a claim**: Micronaut #14581's single failure is three candidates, classified with one command. Two claims of one review with the same id would be one candidate.
  7. **Publication has not run live.** It is tested with its collection stood in. The landing's rendering, its commit and the merge of two renderings are tested in a throwaway jj repository, with `sync.py` stood in. The first Proof Workflow landing after this lands is the first real one.
  8. **Two lines that classify at once meet in the decisions file as text**, and the file has no lock: two `classify` commands at the same moment in one checkout can lose one of the two records.
  9. **`rerender` gives a page its first lines once.** A page that already has first lines of an earlier wording is refused, and gets today's at its next publication.
  10. **The page a landing commits is rendered from the files on disk**, not from what landed: another session's uncommitted review or decision in the same checkout is rendered into it, and the page is right again once that session commits. A checkpoint in between would publish a page that names a record no commit holds.
  11. **Edges of the wording, on made-up records only** (no published record has them): a `Remaining defect` claim framed as a property, which the JVM refuted with a counterexample on both revisions, is headed "not observed as predicted" though its item shows the counterexample; a predicted regression that showed with another wrong value than the predicted one is listed to classify and not among the regression candidates; "the property holds" is said of a prediction that matched on its one registered input; an id that differs only by a variant spelling of the pull request's address is another candidate.
  12. **Small**: of two reviews of one pair with the same submission time, the one whose folder sorts later is taken as the newest; a classification follows the claim's id and its observations, so a plan that keeps an id for a different claim with the same observations keeps the classification; a candidate in the register whose observations changed says "classify it again" beside its entry and is on no open list.
- **Needs**: nothing from the user for what is built. VF-113's triage and filing from the register are as before.
- **Closes when**: a live publication and its landing have put a new review's findings on the list without anyone's hand, and item 2 is done.

### VF-116: what the proof-workflow-operations run built so that a wave runs unattended, what its replays showed, and what it left

- **Retired (2026-12-22, changes `lkvtvkxt` and `zqpnmsmw`):** this entry names `brief_queue.py assembly`, which is no longer in the repository. See [`llm-dlc/retired.md#assembly-line`](../llm-dlc/retired.md#assembly-line) for what replaced it and the last commit that has it.
- **Status**: closed 2026-12-23. Waves are gone and most items with them. Item 6 (an allow-list decision committed past the writer) moved to [VF-121](#vf-121-every-change-to-shared-state-should-be-queued-recorded-and-serialised-source-grants-person-commands-and-the-trace-trailer-still-are-not).
- **Until then**: open. Every item of the brief is built with a test that fails on the code before; what keeps the entry open is the list under *Left open*, most of it a person's decision or something only a live wave can show.
- **Raised**: 2026-12-04 by the run `in-the-loop-proof-workflow-operations` on vm-1 ([brief](../llm-dlc/loops/in-the-loop-proof-workflow-operations-brief.md), [results](../llm-dlc/loops/in-the-loop-proof-workflow-operations-brief-results.md)), from the first live parallel wave of the Proof Workflow (JUnit #6307's original and the twelve first attempts of `java-pr-proof-transfer-20`).
- **Found and fixed**, by the brief's sections:
  1. **A blocked entry held the whole queue.** An entry with a named blocker (a frozen routing that leaves the change open, a setup handoff the domain gate refuses, a brief or notes step that fails, a start that fails three times the same way, a refused landing) leaves the queue for a dead-letter list with its state, its blocker, its batch, its place and the line's commit; after each landing the queue makes (it counts them: its own commits of a log line are none) every entry of the list is asked again, and one the line has unblocked returns with the commit named; an entry whose routing or handoff refuses is set aside wherever it stands in the queue, also behind a brief (`dead_letter.py`, `test_wave_operations.BlocksAndRefusals`). `hold NAME`, `release`, `reopen NAME --generation G` (a person's; `--dry-run` anyone's), `blocked`, `unblocked BRIEF`, and `move` for a started entry with no phase running (`TheListsCommands`). The blocked entries of batch `ad6115c77bb8…` are held in the list by a committed file.
  2. **A refused landing kept its phase open** (VF-109). It now frees its slot in the same call, is closed at what its turns cost, and its entry is set aside awaiting the decision. It stays there until a person releases it, unless its refusal is one the queue can ask again without landing (`brief_queue.land_refusal`: uncommitted files in the run's workspace, a decision no person is recorded as having taken, a conflict with the line, a file the phase may not land), which is asked after each landing.
  3. **The queue's lock was held through a whole landing**: an `add` waited 7.5 minutes. `next` holds the handover's lock; the queue's own is held for its read, change and write alone, and what another command changed during a landing is brought together with what the handover did (`queue_lock.py`, `queue_merge.py`, `NoCommandWaitsBehindALanding`, `TwoChangesAtOnce`).
  4. **Three commits from the shared default checkout took what another session had left.** From the jj operation log: `llvrpwtu` kept its trace manifests alone because jsoup #2615's landing returned "another session's files" from `@-` 17 seconds after an advisor's `commit --only` had put its own commit there; an advisor's note in this page went into the queue keeper's commit of results, whose paths (`pipeline.py commit-paths`) named the whole folder; and `ttnzkrty`, a queue `add`, has two parents, because `--only` committed `@` itself while `@` was the watcher's merge in progress. `--only` now makes its commit on the line beside the working copy and never commits `@`, refuses nothing for another session's work, and says of each named path whether the commit holds it (`test_shared_working_copy.py`). A merge landing no longer waits for the working copy to be clear: another session's uncommitted files stay where they are, uncommitted, through the merge and through a merge that is taken back (`test_landing.py`).
  5. **Nobody could say where a landing spent its time.** Each attempt, a refused one too, leaves a line with the wait for the writer apart and each stage once (`landing_timing.py`, `test_landing_timing.py`). Read afterwards from the line's commits: on jsoup #2615's landing the inventory's commit came 175 s after the merge's, so at least 767 of the observed 942 s had gone before the merge was committed, and the render was probably not the slow part.
  6. **A finished run waited for `--finish`.** The dispatcher lands a phase that ended by itself with none of its jobs outstanding (`AnUnattendedWave`). Not a clean end, and the watcher's: a stop that was asked (recorded in the run's state by `single_run.py stop`), an error, a sign-in, a run whose jobs could not be read, and a run with a job of its own that never ran and will not start. **A phase waiting on its jobs counted as work in progress**: it now holds no running slot and no session, is continued when its jobs are back and its stage has a slot (a leg of the admitted phase: no start against `maxStarts`, no second reservation), and a cap on cases in flight (`inFlight`) bounds what is open (`PhasesThatWaitOnTheirJobs`). **The limits never reset** (VF-104, left open 2): they are held against a wave, a batch or a period, the lifetime totals are kept, and either may be `unlimited`.
  7. **A phase's outputs were declared in two places.** One declaration (`PHASE_FILES`, `PHASE_RULES` in `jobs/assembly_records.py`) is the landing's allow-list and the list in the prompts (`test_phase_outputs.py`).
  8. **A plan and its setup named tasks independently** (VF-108) **and located artifacts independently** (VF-110): see those entries. **A later phase may revise the plan** (`project_plan.py revise`): the frozen plan is kept, a revision is a successor beside it, and a prediction, control or question revised after its results is labelled (`test_project_plan.py`, `jobs/test_plan_tasks.py`).
  9. **A frozen routing never benefited from a better classifier.** `reassess NAME KEY` records today's decision beside the frozen one under a new key; the blocked entry says so as its next step (`AFrozenRoutingAndABetterClassifier`).
  10. **Finding numbers collided at landing.** An entry is written under a provisional id and numbered on the line (`finding_numbers.py`); this entry is the first. The numbering reads and rewrites only files with no uncommitted change, so its commit holds nothing of another session's; an id two entries share is left and said, and holds up no other. **An expired login read as an ordinary error**: the loop stops with status 4, asks the watcher nothing and tells a person directly (`test_sign_in.py`). **A failed `prove` left a half-submission**: Spring #37234's first submission (22:21Z on 2026-12-03) committed its comparison, routing and setup request and saved no entry; a submission whose commit fails now leaves nothing, and one whose commit was made keeps its entry (`ASubmissionThatFails`). **`move` committed nothing and refused every started entry.**
  11. **Settings were typed by hand for every product brief.** Each kind's settings are in `llm-dlc/loops/brief-kinds.json` beside its texts (`test_queue_kinds.py`). **Several agents of a kind** are built and switched off, with one record of which session worked which brief (`session_record.py`, `test_queue_agents.py`).
  12. **Repairs and tests redid work.** `run --changed` took a case's helper for a shared module, and every shared name for every file of that name: a name taken from a module (`from project_environment import qualify`) counted as an import of every `qualify.py`, a file was chosen for by a bare name every case has (`result.json`), and a module name that several files share (59 do) meant all of them, which joined the tests' imports into one group of 93. In the other direction, a file loaded by its path was never followed, so a change to `jobs/audit.py` chose 4 test files where 61 load it. A case's files now choose the tests of their case alone, a name means the neighbour or the named folder where one shows, and loads by path and scripts a test runs are followed (`lib/tools/test_changed_selection.py`). Against the 134 test files of that morning, jsoup #2615's adapter fix (`0d0e2cadc1f3`) chose 94 and its report change (`b5b56e460ac1`) 90; the adapter fix now chooses one, the test that reads every case's helpers, and the report change none, since no other test is the case's own and neither changed a shared module. A change to a shared tool chooses 16 at the median where it chose 94. Checked against what all 134 test files load at import (10 loaded a file the old selection never read, none now) and what the 56 quickest load through a whole run. A review job takes an earlier attempt's observations when a key over the plan, handoff, JDK, ordered class paths, caller, inputs, runtime, class origins and measuring code is the same (`project_reuse.py`); a case's helper is loaded by path. A job records when it was written, announced, seen and admitted (`jobs/job_times.py`): its old `queueWait` counted from the batch manifest's date, which is why jsoup #2615's review jobs read as 12 to 13 hour waits. A turn's time is split into tests, waits on jobs and the rest: jsoup #2615's 105-minute domain turn spent 31.8 minutes in four `test_costs.py run --changed` runs and 40.4 waiting on the queue. `status` flags a phase that cost more than twice its batch's median: on the real ledger, read-only, exactly that phase ($45.15, 3.1 times the $14.42 median of seven others).
- **Why jsoup #2615's first review job started 40 minutes after its submission**: about 15 minutes were the agent's tests and commit, then 25 with no runner at work. The nudge message named a verification loop that was retired (fixed); `pipeline.py view` read the whole queue again at each of 31 workspaces and took 87 s (now 9.5 s, every one of 2,995 rows the same); and the watcher's look started a runner only as its last step, which every earlier `return` skipped (it now starts one first).
- **Reviewed twice before it was committed**, by readers who had seen none of the work. The first round (three reviewers, by area, each with the brief and the diff) reported 54 defects, 11 of them high and most shown by a probe on a throwaway repository: a refused landing that came back and was refused again at every poll, because the queue's own commits counted as "the line moved"; a phase the watcher had stopped being landed, because the loop deletes its command file; a phase landed though its own proof job was blocked and never ran; the numbering of findings and the landing's take-back committing or removing other sessions' uncommitted files; a merge landing still refused while another session had a file open; and a plan revision that changed what was proved without a label. Each is fixed with a test, on the states the real writers leave, or is in *Left open* (the results page, *The reviews*, has the counts). The second round (two reviewers) reran the first round's probes against the fixes: 37 of the 54 fixed, 13 in part, 4 declined with a reason, and 29 new defects, most of them in the fixes, one high (the numbering's undo put files back over a commit that had been made). Those are fixed with tests or listed below; the fixes of the second round were tested and not reviewed again.
- **What the replays showed**: in the results page, *The replays*. In short: a stand-in wave of four generated, set up, proved and published on polls alone, twelve phases landed by the dispatcher, under limits scoped to the wave and again with both unlimited; a blocked entry was set aside, the brief behind it became first, and a landing that removed the blocker returned it with the commit named; on a copy of the real queue, JUnit #6307's original would be set aside at the first `next`, and reopening Spring #37234, jsoup #2595 or Resilience4j #2510 would return each to the list, held for its batch, with its landed setup kept.
- **Left open**:
  1. **`unlimited` is not yet the setting on this machine.** The queue's file is the watcher's and the default checkout's code does not read the word until this lands. After the landing: `python3 llm-dlc/tools/brief_queue.py assembly maxSpendCents=unlimited maxStarts=unlimited` (the user's, or the watcher's at their word).
  2. **Nothing here has run in a live wave.** The dispatcher's landing by itself, a waiting phase's continuation, the timing record, the sign-in stop, the reuse of observations, a fork of a session: each is shown on stand-ins. The first wave after the landing is their first proof, and `autoLand=0` brings back the wait for `--finish` if it should be needed.
  3. **For an entry added from now on, `kind=product` also means Claude Fable at high effort and no setup phase** (the entries already on the queue keep what they had). Six briefs of 2026-12-02 to 12-04 had the product texts, typed no client and ran on Codex Astra at max, the Kafka campaign among them: a new one of that sort must name its client, or use `kind=pull-requests prompt=aspirational-product`. A brief planned from a handoff is queued as `product` and moves to Claude Fable with no setup. For the user to confirm or change (`brief_queue.py defaults --kind`).
  4. **Several agents of a kind stay off** until a person raises a count. Before that: a trial of two real product briefs whose landings touch shared files, a fork taken while its parent is mid-turn, and clearing a further agent's workspace when its brief is done.
  5. **An announcement with no runner at work still starts none by itself**: a watcher's look starts one, now as its first step. A runner started by the submitting agent would change who runs the pipeline.
  6. **`sync.py allow propose|approve` still commits in a way that takes a merge in progress** (`commit_allowlist_file`): one line would route it through `--only`; it is the allow list's code and was left.
  7. **`commit-paths` names `verification/jobs` and `priorities.json` whole**, so a job another session wrote there and has not committed still goes into the keeper's commit; the rest of `verification/` is named by what a collect writes, and this page only when asked for.
  8. **The allow-list of a phase's outputs is the union over the three stages**, as before.
  9. **Two entries added at the same place of this page still conflict as text** when two lines merge; no number is involved any more.
  10. **`ITL_NOTIFY_COMMAND` is set nowhere**, so a sign-in stop reaches the user off this machine only if they set it; the tmux notification was never run.
  11. **The Proof Workflow's domain text does not name `project_plan.py revise`**, and an in-place edit of a plan that was never revised is not detected (the `freeze` event holds no plan digest; once a revision exists, the plan is checked against the kept frozen one). An attempt made under an earlier plan is graded against that plan for its finite observations only, without checking its binding to the setup again, and new `plan-revisions/` files land unread: every reader of the plan checks them.
  12. **A reuse of observations skips the measurements alone**: the build and the strict checker's attempt run in every job, and an attempt from before the rule is never taken.
  13. **The selection's 78 slower test files are checked at import only**, not through a whole run; a shared file is still chosen for by a bare name of ten characters or more; an example's folder is not treated as a case's.
  14. **No real landing has been timed.** The timing record's replay ran on a controlled clock; the figures for jsoup #2615's landing are lower bounds read from the line's commits.
  15. **A landing still waits in one case**: another session's uncommitted file that the incoming line also changed. The merge conflicts and is taken back with the file as it was; the entry is set aside as a refused landing, and `brief_queue.py release NAME` lands it once that session has committed (the queue's dry check merges commits and cannot see an uncommitted file). Between a merge's commit and the step that returns other sessions' files the merge's commit holds them, for a few seconds.
  16. **`prove` still commits its inputs inside the queue's lock**, so that an entry is in the queue only once its inputs are committed: a queue command behind a `prove` that waits on a landing's `sync.py` step may be told to try again after 60 s. The handover's own save waits until it has the lock.
  17. **Two person-only decisions live in committed files a landing can change**: `llm-dlc/loops/dead-letter-holds.json` (a batch's hold) and the `agents` count in `brief-kinds.json`. The commands refuse an agent's session; a run that edits either file and lands is not refused by the landing.
  18. **A phase the watcher continues by hand** (`single_run.py start RUN`, after `attention`) runs without a session reservation, so the sessions' limit can be passed by one for each such phase. `answer NAME stop`, the watcher's verdict that a run is done, is not a stop in this sense: the dispatcher lands that phase. A stop typed at the loop's own terminal is not recorded either. A person's `hold NAME` that arrives while the handover is starting a phase of that entry leaves the entry held with a phase running, which nothing lands until it is released.
  19. **The dead-letter list is not read by `report` and by the settling of reported reviews**, which look at the queue's entries alone.
  20. **After a fix that reached the line without a landing of the queue's**, nothing asks the list again: `brief_queue.py release NAME` does, for one entry.
  21. **Left from the second review of the landing and the plans**: a landing's merge commits another session's uncommitted hand edit of `llm-dlc/README.md` (the page it regenerates); between a merge's commit and the return of other sessions' files, for as long as the commit's check takes, a `commit --only` of such a file is told it has no change and exits 1; a merge whose commit was never made is now named and nothing lands on it, and taking it back is still by hand; the merge made from the working-copy change takes that change's time, and a description another session gave it is cleared; a revision of the environment (the JDK, the artifacts) or of the caller's asset after results is not a registration and is not labelled, which is the user's to say; a revision record's own time and list of evidence are trusted where it was not written by `revise`; a task row renamed by hand in `handoff.json` passes the gate without a mapping (its receipt is still held to the role); `commit-paths` also names `verification/readiness` and `batches` whole; from a subfolder, a plain path whose file there was deleted means the root's file.
  22. **Left from the reviews, small**: a reused attempt counts as agreeing with the one it copied; `verification-job-times.jsonl` is never pruned; the split reads `grep -rn pytest` as a test run and a bare sleep long after a look at the queue as a wait on jobs; `single_run.py land` by hand, refused before the landing begins, leaves no timing line.
- **Needs**: the user's word on items 1, 3 and 4; the first live wave for item 2.
- **Closes when**: a live wave has run on the landed code without a watcher's call for anything but what this entry leaves to judgment, and items 1, 3 and 4 are answered.

### VF-112: a task that allows the parent's test failures can never reach the tests-run level

- **Status** Closed 2026-12-13 in brief 19. Both sides still execute. With allowed parent failures, the fix alone must supply the evidence. The [offline fixture](../jobs/test_readiness.py) counts one passing fix test and leaves the failing parent on record. Requiring both reports withholds the same task. [Template coverage](../jobs/test_template.py) checks the generated promise.
- **Raised**: 2026-12-04 by the brief queue's watcher, from Resilience4j #2510's setup (`pr-resilience4j-2510-508c5babb80c-brief-setup`, commit `powpqzkq`).
- **Found**: the setup asked for `landed-tests` at `tests-run` with `parentFailures: allowed` (`jobs/template.py`), as the PR changes three config tests that fail on the parent by design. `jobs/case_task.py` lets the parent step pass with those failures, but the level check in `jobs/readiness.py` (`evidence.tests` over the task's outputs, then `Withheld("level", "tests-not-as-declared")`) counts every report, the parent's allowed failures included. Readiness `fedcce64f214` was withheld that way ("16 test(s) failed"; job `…-landed-tests-f260b023`). The setup got round it by skipping the three changed tests (its judgment J4; readiness `765c7612fc31` ready, job `…-landed-tests-457ebe56` passed). The two superseded jobs (`…-54dfa372`, `…-f260b023`) stay blocked in the queue, which has no command to cancel them.
- **Needs**: the level check to leave out the parent step's reports when the task allows the parent's failures (or count them apart), with a unit test of a task whose parent fails as allowed and whose fix passes.
- **Closes when**: a `tests-run` task with `parentFailures: allowed` and failing parent tests is ready, without skipping tests.

### VF-110: the shared project worker looks for a rebuilt JAR where a setup may not have staged it

- **Status**: closed 2026-12-23. Two real cases passed the shared worker without an adapter on 2026-12-11: Commons Text #770 (`20261211-074705-pr-commons-text-770-review-389e1cb0`) and #768 (`20261211-111155-pr-commons-text-768-review-9a231c50`).
- **Until then**: open, for after the first-attempt ledger of `java-pr-proof-transfer-20` closes: a shared-tool repair prompted by a cohort position waits until then (the advisor's rule for the wave).
- **Raised**: 2026-12-04 by the brief queue's watcher, from Commons Collections #742's review job `20261203-224057-pr-commons-collect-7-review-57e1b001` (failed, step 1 "Check registered project claims").
- **Found**: `llm-dlc/tools/project_worker.py` `rebuilt` read `jars/fix/commons-collections4-4.6.1-SNAPSHOT.jar` and stopped with `FileNotFoundError` at its first digest check, before any caller ran; the setup had staged the landed JAR under `jars/fix/main/`. The domain run got round it inside its case with a case adapter for the setup's staged layout, and its follow-up job `…-review-7e003de0` passed and established all four claims (review reported, `covered`). Another case whose setup stages its JARs in a subfolder meets the same stop.
- **More cases**: Commons Imaging #551's domain run (`pr-commons-imaging-551-f04bd1e4ad54-brief`) also recovered the staged JARs with a case adapter that reads the paths in the setup receipt, and Commons Imaging #558's first review job `20261203-224538-pr-commons-imaging-5-review-56f79a12` failed the same way on 2026-12-04 (`FileNotFoundError` for `jars/fix/commons-imaging-1.0.0-alpha7-SNAPSHOT.jar` in `rebuilt`, step 1 "Check registered project claims"; not out of time or memory, so not resubmitted). Its domain run was still under way and reads the result itself.
- **Needs**: the worker to find the rebuilt JAR where the setup record says it is staged (or the setup's layout to be the one the worker reads), with a unit test of a staged subfolder.
- **Fixed in the worker** (`in-the-loop-proof-workflow-operations`, 2026-12-04). `project_worker.rebuilt` finds each archive through the setup's record (`project_evidence.staged_path`): the place its inventory row gives (`staged`), the place the setup recorded for the task (`setup.py staged`, repeated in the setup record and the handoff), the side's own folder, and last the one file of that name below it; two files of one name are refused with both places. A stand-in setup that stages under `main/`, recorded or not, passes the shared worker with no adapter (`test_project_plan.py`, `StagedArtifacts`), and the same tests fail on the code before with this finding's `FileNotFoundError`. Commons Collections #742's and Commons Imaging #558's setup steps stage the main JAR once under `main/` and everything else under numbered names, so each would be found without a change to its record; neither was run again. A setup whose receipt records no inventory of what a side built, where the plan's role reads it, no longer lands as complete.
- **Closes when**: a case with a staged subfolder passes the shared worker without a case adapter. Shown on a stand-in so far; a real case after the landing closes it.

### VF-108: a setup may serve the plan's named task under another name, and the proof stage then refuses it

- **Retired (2026-12-22, changes `lkvtvkxt` and `zqpnmsmw`):** this entry names `brief_queue.py prove` and `brief_queue.py reopen`, which are no longer in the repository. See [`llm-dlc/retired.md#assembly-line`](../llm-dlc/retired.md#assembly-line) for what replaced them and the last commit that has them.
- **Status**: closed 2026-12-23. The first half holds since 2026-12-04 (`plan_coverage` in `jobs/setup.py`). The second can't happen any more: the command that reopened a case is gone, and the three withdrawn pull requests have a reported review each since 2026-12-10.
- **Until then**: open, and left as it is until the first-attempt ledger of `java-pr-proof-transfer-20` closes: Spring #37234 is position 1 of that brief, whose steps 1 and 6 run the cohort's first attempts before any shared tool is repaired and freeze every position's outcome, a blocked one included. Its blocker is its first attempt's row; the fix belongs to that brief's repair step or a fast follow (the advisor, 2026-12-04, for the user to overrule).
- **Raised**: 2026-12-04 by the brief queue's watcher, in the Proof Workflow wave: `pr-spring-framewo-37234-7a405fbcacf2-brief` (Spring Framework #37234) is blocked at its domain stage with "observation: the requested task has no passed readiness receipt", after its setup run (`pr-spring-framewo-37234-7a405fbcacf2-brief-setup`, Opus 5.5) reported setup complete.
- **Found**: the generate stage froze the case's `plan.json` with `environments.observation.task: caller-runtime` (and `route.setupTask: caller-runtime`). The setup agent recorded judgment J1: "The plan's observation task caller-runtime is served by the template task landed-tests with the spring-web runtime closure … no separate hand-written caller-runtime task was added", and its record has one task, `landed-tests`, ready at `tests-run` (receipt `01086f631956`). `project_environment.qualify` looks the role's task up by its exact name in the handoff (`t["task"] == required["task"]`), so the domain stage refuses. Jackson Core #1698's setup agent made the opposite call in the same wave (its J3: "added a separate `caller-runtime` task, because the plan looks that task up by name") and its domain stage started. The rule decides whether a case can proceed, yet nothing both agents read states it: one setup knew it and one did not.
- **Needs**: one of: the setup request expanded from the plan names the plan's `route.setupTask` / `environments.*.task` as tasks of their own (`setup.py expand`), or `/run-setup` says that the plan's task names must appear as tasks, or the gate honours a mapping the setup records. Meanwhile Spring #37234 needs a `caller-runtime` task with a passed receipt (a further setup cycle, or a person's decision), and the queue passes over it.
- **Second case**: on 2026-12-04 at 13:15 UTC, `pr-jsoup-2595-a2efbe9387fa-brief` (jsoup #2595, generation `f4b7b5e3445718c919481505ce8b69480436ddbe0f1cde97dc8665699587423d`, position 7 of `java-pr-proof-transfer-20`) was blocked the same way at its domain stage, after its setup landed complete. Its plan names `environments.observation.task: caller-runtime` (and `compile: package-compatibility`). The setup's judgment J2 reads "The plan's observation task caller-runtime is made ready as the task template's landed-tests with runtime: true", and the setup record has `landed-tests` ready at `tests-run` (receipt `80c9f8d29d36`) and `package-compatibility` ready at `builds` (receipt `a8fa991bf919`), with no task named `caller-runtime`. The watcher leaves it blocked, as this finding's status says. At the user's word, the advisor session withdrew the entry the same way as Spring's (`brief_queue.py remove … --generation …`, commit `rkvnmwso`, queue log at 13:08:54 UTC), so the queue can reach the briefs behind the wave. Its setup record and runs stay as they are, and `java-pr-proof-transfer-20` counts position 7 as blocked.
- **Withdrawn**: on 2026-12-04 at 12:42 UTC, at the user's word, the entry `pr-spring-framewo-37234-7a405fbcacf2-brief` (generation `be723e4fd16a35f5f4ab6229b24cf5f654e7047d50e9b8a174587b56078d98b8`) was withdrawn with `brief_queue.py remove … --generation …` (commit `4620e30dda80`). Its setup had run and landed before the block, and `move` takes no entry that has started. A blocked Proof Workflow entry at the head of the queue also stops every brief behind it, since `next` dispatches the project entries at the head and goes no further. Withdrawing it was the only way for the queue to reach the briefs behind the wave. Nothing of its first attempt is lost: this finding, its setup record and its runs stay as they are, and `java-pr-proof-transfer-20` counts position 1 as blocked. To reopen it, use `brief_queue.py reopen` once `in-the-loop-proof-workflow-operations` lands, which asks for that command, for a dead-letter list that takes started entries, and for `move` to take them. Until then, use a reassessment, `brief_queue.py prove https://github.com/spring-projects/spring-framework/pull/37234 --reassess KEY`, after the study has sealed its ledger. Reopening is the user's call.
- **Three of twelve**: Spring #37234, jsoup #2595 and Resilience4j #2510 are three of the twelve first attempts of `java-pr-proof-transfer-20`, so this is a gap in how plans and setups name tasks, not a one-off. All three were withdrawn at the user's word; Resilience4j #2510's on 2026-12-04 at 14:35 UTC (commit `526f9104191c`). Each can be reopened the same way, and reopening is the user's call. `in-the-loop-proof-workflow-operations` (section 3) asks for the fix at each step: the request names the plan's tasks, a setup can't land complete without them, the gate checks a recorded mapping against the role's level, the tooling accepts a recorded plan revision, and a reopened entry needs only a short setup cycle.
- **Third case**: on 2026-12-04 at about 14:10 UTC, `pr-resilience4j-2510-508c5babb80c-brief` (Resilience4j #2510, generation `3f3b620ab1d9dcb1695e63a50e47d83ec2d16565477e6b10932b182ec3b921cd`) was blocked at its domain stage with "compile: the requested task has no passed readiness receipt", after its setup landed complete. Its plan names `environments.compile.task` and `environments.observation.task` `micrometer-timer`; the setup record has `landed-tests` (`tests-run`, receipt `765c7612fc31`) and `micrometer-configurations` (`builds`, receipt `e8fb55f9…`) ready, and no task of the plan's name. Not withdrawn: the watcher put it to the user.
- **Fixed in the tools** (`in-the-loop-proof-workflow-operations`, 2026-12-04), at each step. The request: `setup.py expand` writes every task the plan names (`route.setupTask`, `environments.ROLE.task`) as a task of its own, and `/run-setup` and the setup template state the rule. The landing: one rule, `setup.plan_coverage`, is read by `setup.py record` (exit 1, the name under what was withheld at the stage `plan`), by the handoff a landing writes (`setup-stop.json` with both names in place of `handoff.json`) and by the gate. The mapping: `setup.py map` records which task serves a name, and it counts only where that task's own receipt meets the plan's role (level; tests executed; each side's inventory; a public caller's runtime closure). The plan: `project_plan.py revise --rename-task` is a second way through, held to the same check. Read-only replay of the recorded setups: Spring #37234, jsoup #2595 and Resilience4j #2510 are each refused at the setup's landing with both names, and each passes the landing and the gate (5 of 5, 13 of 13, 7 of 7 questions eligible) with the mapping its judgment call made in prose; Jackson Core #1698 passes as before. Of 142 recorded comparisons with a plan and a handoff the landing rule refuses those three and no other, and the gate's answer is byte for byte the same for 27 of 30 routed comparisons, the three differing only in the reason's words. Nothing was run for any of them and their records are as they were.
- **To reopen one**: `brief_queue.py reopen NAME --generation G` (a person's; `--dry-run` shows that each returns to the dead-letter list, held for its batch, with its landed setup kept). Then a short setup cycle (`setup.py map REQUEST --case C --plan-task caller-runtime --task landed-tests --by WHO --why TEXT`, then `setup.py record`), after which the handoff is written again from the record when the entry is asked again, and the domain stage starts. Still the user's call, after `java-pr-proof-transfer-20` has frozen its ledger: until then the batch's blocked entries are held in the list (`llm-dlc/loops/dead-letter-holds.json`).
- **Closes when**: a setup that serves a plan's task under another name is either prevented or accepted by the gate, and, if the user reopens Spring #37234 or jsoup #2595, its domain stage starts. The first half holds since 2026-12-04; the second waits for the user.

### VF-105: gRPC #13083's r8 files are taken by digests pinned on first receipt

- **Status**: closed 2026-12-13: the user accepted the pins as they are (see *Decided*). Was: open, for the user's review. The same question is item 4 under *Left open* in VF-104, the run's own entry; this one keeps the watcher's account and the options.
- **Raised**: 2026-12-03 by the brief queue's watcher, during `in-the-loop-proof-campaign-fast-follow` (vm-1): resolutions `20261203-231110-resolve-47858fbcef1b-grpc-java-13083-bui` and `20261203-232240-resolve-07dbce55df52-grpc-java-13083-bui` withheld (unverifiable), then `20261203-233346-resolve-82e04fb3505e-grpc-java-13083-bui` passed.
- **Found**: gRPC's `settings.gradle` puts `com.android.tools:r8:8.1.44` on the settings class path from `https://storage.googleapis.com/r8-releases/raw/`, which serves the POM and the 40,718,409-byte JAR with no `.sha1`, `.sha256` or `.sha512` beside them, so readiness withheld both as unverifiable (it should; guided-java-pr-calibration-10's J13 had removed the include instead). The domain agent then pinned both files in `jobs/profiles/grpc/grpc-java.json` (`pins`, sha256 `6410aa87…` for the POM, `88e704c9…` for the JAR) and in the request's `door.pins`, with the reason stated plainly: each digest is the file's as this machine first received it over https from that address, "nothing else stands behind it, and gRPC's own build checks no more than that". The pin mechanism is the designed path and the reason is recorded; what it adds is consistency from now on, not a vouch for the first download. The JAR runs in the build's settings class path inside an offline job step (no network, empty home). The source itself was still unanswered when this was raised; the user allowed `https://storage.googleapis.com/r8-releases/` on 2026-12-05 (`pipeline.py sources`), so by the decision below only the pins were open.
- **Needs**: the user's word on trust-on-first-use pins for a repository that publishes no checksums: accept them for r8 (and answer `https://storage.googleapis.com/r8-releases/` and `https://repo.gradle.org/gradle/`, both allowed by the user on 2026-12-05), or ask for an independent digest (for instance the same r8 version on Google's Maven repository, if it holds it with checksums) before the bundle is relied on, or have the include removed again as J13 did.
- **Closes when**: the user decides, and the profile's pins carry that decision.
- **Decided 2026-12-13 (the user, asked by the brief queue's watcher during proof-backlog-sweep):** accept both r8 8.1.44 pins as trust-on-first-use, without an independent check from a second origin or removing the include.
  - **Why it was acceptable.** The source (`https://storage.googleapis.com/r8-releases/`) was already allowed on 2026-12-05. The JAR runs only in an offline job step, with no network and an empty home directory.
  - **Where it is recorded.** Both pins' `judgment` in `jobs/profiles/grpc/grpc-java.json` now carries the acceptance.
  - **What it lifts.** gRPC #13083's hold, set by brief 13's setup (its J2). Brief 13's domain run had already set the case aside, so it is open to a later pass.

### VF-104: what the proof-campaign fast follow fixed, what its replays showed, and what it left

- **Retired (2026-12-22, changes `lkvtvkxt` and `zqpnmsmw`):** this entry names `brief_queue.py assembly`, which is no longer in the repository. See [`llm-dlc/retired.md#assembly-line`](../llm-dlc/retired.md#assembly-line) for what replaced it and the last commit that has it.
- **Status**: closed 2026-12-23. Every item is done or answered. The one thing not built, a cache that survives a token refresh, was tried on 2026-12-23 and withdrawn: it could have marked a log as clean although it shows the new token.
- **Until then**: open. Every item of the brief is built with a test that fails on the code before; what keeps the entry open is the list under *Left open*, most of it a person's decision.
- **Raised**: 2026-12-03 and 12-04 by the run `in-the-loop-proof-campaign-fast-follow` on vm-1 ([brief](../llm-dlc/loops/in-the-loop-proof-campaign-fast-follow-brief.md), [results](../llm-dlc/loops/in-the-loop-proof-campaign-fast-follow-brief-results.md)), from the three PR campaigns of 2026-12-03 and the fast follow between them.
- **Found and fixed**, item by item:
  1. **A campaign's landing conflicted on its own reviews.** Counted from the three landings: at 14:36Z twelve placeholder `review.md` files, at 21:16Z ten, and at 03:10Z twenty-nine files, of which three were placeholders and twenty-six were a `review.json` or `review.md` that `prove --reassess` had rendered in the default checkout. A submission now records what it wrote (`wrote`, each path with its digest, on the entry's row in `llm-dlc/loops/queue.jsonl`), and a landing takes the run's side where the default side is exactly the bytes the submission wrote; every other disagreement is refused as before (`test_landing.ASubmissionsOwnReviews`, `test_landing.WhatASubmissionWrote`, `test_brief_queue.AProveFromInsideARun`).
  2. **What a run costs was two things under one name.** A `turn done` line now carries the turn's own cost (`turnUsd`), the session's total beside it (`sessionUsd`) and how the first was got (`basis`), for Claude and for Codex alike; the session's ledger is `llm-dlc/loop-summaries/agent-sessions/costs/SESSION.jsonl` (`llm-dlc/tools/session_costs.py`, `test_session_costs.py`). The assembly ledger charges a phase its reservation while it runs (generate 1200, setup 1600, domain 7600 cents, from what phases cost on 2026-12-03) and what its turns reported from then on, and admission stops when the real total reaches the cap (`test_proof_line.Admission`, three tests; `test_brief_queue.WhatAPhaseCost`).
  3. **The door refused what builds verify.** It now stages a detached signature that has a signature's shape (at most 64 KiB) and the `.sha256` and `.sha512` sidecars, records their digests, and takes a file a `.sha256` or `.sha512` vouches for, or one whose digest the operation pins (`door.pins`, from a profile's `pins` or a prepared file's digest). It serves an Ivy-layout repository the operation names (`door.ivy`). A receipt withheld as unverifiable lists each file nothing vouched for with its size and digest (`unvouched`), which is what a pin is then made from (`jobs/test_door_vouching.py`, 13 tests).
  4. **A setup that turned verification off, or edited the build, said so only in its record.** The task now records both (`decisions.verificationOff`, `decisions.preparation`), the setup record's rows carry them as `conditions`, and the review that uses the setup prints them under **Setup conditions** (`llm-dlc/tools/test_setup_conditions.py`). Gradle's profile lost `dependency-verification-off` and gRPC's lost `drop-r8-settings-classpath`.
  5. **An input from a project's own unreleased build had no route.** A case names such inputs (`rebuild`: repository, branch, version, what it provides); the pin job chooses each revision by the stated rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version asked for) and the lock records the choice (`chosen`); the task `rebuilt-inputs` builds them behind the door and keeps the tree by digest; the case's other tasks read it at their door, where it answers alone for the folders it has. The setup record and the review say the input is a reconstruction (`jobs/rebuild.py`, `jobs/test_rebuild.py`, 9 tests).
  6. **A receipt too large to commit** (VF-103). An inventory of more than 2,000 entries is kept as a content-addressed record of its own (`entries/DIGEST.json.gz` in the store) and the receipt names it by count and digest; `readiness.py entries RECEIPT` reads either form and `readiness.py slim` brings an old receipt to the new one (`jobs/test_entry_lists.py`, 13 tests).
  7. **Slow commits.** The run's measurement corrects the brief's reading: the 803 s and 834 s commits of 2026-12-03 were caused mainly by a wrangler OAuth token refresh at 15:46:15 (another project's `wrangler pages deployment list`), which changed the set of literals every session's cache is filed under, so every session was read again. The tests had touched two sessions, tens of seconds. Both are handled as far as no redaction decision is involved: `sync.py` under test refuses to write this repository's traces (`ITL_UNDER_TEST`, `test_kept_from_tests.py`), stand-in clients on the test runs' `PATH` refuse a real one (`lib/tools/test_guards/`), `lib/tools/tests_leave_nothing.py` checks a run of the session tools' tests left nothing, and a commit says when a rotated literal is why it reads everything again (`test_literals_note.py`).
  8. **A `next` that landed new queue code ran the old code.** After a landing that changes the queue's own files (`pipeline.code_digest`), `next` hands over to the landed code and settles at once (`test_brief_queue.ANextThatLandsTheQueuesOwnCode`, `TheHandoverToTheLandedCode`).
  9. **`pipeline.py view` gave `reason: None` for a blocked job.** A row now carries the reason `status` names (`test_view.TheReasonUnderItsName`).
  10. **An exhausted unwinding hid where a proof stopped.** The checker names the loop and its trip count as the first stop and offers the bound that covers a constant trip count; the worker may retry once at an offered bound within its limits (`lib/tests/loops.rs`, `test_exhausted_unwinding.py`). In a probe of Commons Codec #455 at unwind 32 the reason begins with `QuotedPrintableCodec.<clinit> (line 103, pc 38), which goes round 65 times: --unwind 65 covers it`.
- **Found by the replays and fixed**:
  11. **A signature under `.asc` comes in three forms**, and the first rule knew one: Gradle #39630's first replay had 14 of its signatures turned away (12 armored as `PGP MESSAGE` with the signature inside a compressed-data packet, 2 with no armor). The rule now reads the packets: the first one, or the first inside one compressed-data packet, must be a signature packet.
  12. **A door asked every repository for every path.** One of Gradle's own repositories answers 403 for a file it lacks, the door read that as a repository that could not be asked, and Gradle ended its build. An operation now says what a repository holds, as the build's own content filter does, and which statuses mean *not here* (`door.content`, a profile's `content`).
  13. **A job on a ready bundle failed on a runner of the line before**, three times, each with a failure that said nothing of its case: the runner makes the view and the door with its own code, and reads a step's promise of tests with its own reader. The job format has a level 4 for the words of an operation that need the runner's code (`jobs/schema/job-format.json`, `operation`), a job that needs such a readiness is stamped with it, and an earlier runner holds it for the landed one.
  14. **A `--tests` promise knew no line of this repository's own test runner**, so a step that ran 880 tests was recorded as having run none. `jobs/evidence.py` reads them.
- **What the replays showed** ([results](../llm-dlc/loops/in-the-loop-proof-campaign-fast-follow-brief-results.md), *The replays*): the stand-in replays passed, eleven steps (`20261203-234007-proof-campaign-replays-on-stand-ins-land-88216930134f`); Codec #455 passed, 13 of 13 checks, verified at the offered bound 65 (`20261203-235342-proof-campaign-replay-commons-codec-455-a2b344eb7183`); gRPC #13083 is ready at `tests-run` from r8's own repository with `settings.gradle` untouched (readiness `82e04fb3505e`); Jackson Dataformats Binary #905 is ready at `tests-run` on five inputs rebuilt from their own repositories (readiness `50f09edc537b`, `49ab5418b7bd`); Gradle #39630, with its own dependency verification on in every request, stopped four times, each stop named and none the `.sha1` rule or the layout (an Ivy repository nobody named, a Maven repository nobody named, item 12, and last a Java 8 toolchain its gr8 plugin asks for, beyond the door), and its sixth request is asked (readiness `2f1731b20a44`). The test run that leaves nothing to sync did so twice and was recorded failed twice (item 14).
- **Left open**:
  1. **The landing that brings this change is made by the old code**, so the queue needs one more `next` after it; from then on a landing hands over. There is no setting that switches the handover off.
  2. **The assembly cap, for the user.** At about $80 a case the default cap of $500 stops a wave after about six cases; twelve first attempts need about $960. The ledger is never reset between waves: the cap and `maxStarts` (100) are lifetime totals. Raising either is a person's (`brief_queue.py assembly maxSpendCents=N`). *Built 2026-12-04 by `in-the-loop-proof-workflow-operations` (its own entry, item 6): the limits are held against a wave by default (`limitScope=wave|batch|period|lifetime`), the lifetime totals are still recorded, and either limit may be `unlimited`. Setting `unlimited` on this machine waits for the landing and is the first item that entry leaves open.*
  3. **Sources for the user to answer**, each a repository a pinned build names itself: `https://storage.googleapis.com/r8-releases/` (gRPC's settings), and of Gradle's build `https://services.gradle.org/distributions-snapshots/` (its nightly baseline), `https://ajax.googleapis.com/ajax/` (jquery), `https://dl.google.com/dl/` (`google()`), `https://releases.usethesource.io/maven/` (CHAMP) and `https://repo.gradle.org/gradle/` (waiting since the setup before). Each was used on the run's judgment, is warned about in its receipt and is proposed (`python3 jobs/pipeline.py sources`). *Answered: the user allowed `storage.googleapis.com/r8-releases/`, `dl.google.com/dl/`, `releases.usethesource.io/maven/` and `repo.gradle.org/gradle/` on 2026-12-05, and `services.gradle.org/distributions-snapshots/` (each nightly checked against the `.sha256` served beside it) and `ajax.googleapis.com/ajax/` (jQuery 3.7.1, matched against its published SRI digest) on 2026-12-13 (`python3 jobs/pipeline.py sources`).*
  4. **The two r8 pins are pins on first receipt.** r8's repository serves `r8-8.1.44.pom` and `r8-8.1.44.jar` with no checksum and no signature, so the digests in `jobs/profiles/grpc/grpc-java.json` say what this machine received on 2026-12-03 and nothing more. A person who can compare them with another source should. *Decided 2026-12-13: the user accepted both pins as trust-on-first-use (VF-105, closed).*
  5. **A cache that survives a token refresh is not built.** It would mean filing a session's cache under something other than the full set of literals, which is a redaction decision beside VF-100 and the user's.
  6. **Receipts**: `bundle.files` and `fetchRun` are still written whole, and a task's own `artifacts-*.json` still lists every entry; none is near the limit today. The limit that mattered was 100 MiB (`sync.py`'s `jj()` raises jj's 1 MiB), not 1 MiB.
  7. **The second route of section 4, a timestamped snapshot or nightly pinned by checksum**, is the door's ordinary pin (`door.pins`) on an address a profile names; no case of this run needed a Maven snapshot pinned that way, so it has a test and no replay.
  8. **Closed for Maven and Gradle on 2026-12-13.** Brief 19 adds Maven CI-friendly versions and Gradle publication to a task-local Maven repository, with a pinned wrapper, toolchains and selected revision. [Fixture coverage](../jobs/test_rebuild.py) checks the planning and inventory rules. Real Gradle publication and other build systems remain outside this verification.
  9. **Four jobs wait for the landing** and need nothing else: the task jobs of gRPC #13083, Jackson Dataformats Binary #905 and Gradle #39630 and the third leave-nothing replay, each of format level 4 (item 13). `python3 jobs/pipeline.py view` shows them `held` with both levels.
  10. **Gradle #39630 is not ready yet.** Where its sixth request ends is not on this line: `python3 jobs/setup.py record verification/setups/proof-campaign-replays/request.json` writes the setup record again from the receipts. *Since then: Gradle #39630 is ready at `builds` by receipt `2f1731b20a44` (proof-campaign-replays, dependency verification on), which brief 13 (`proof-backlog-sweep`) reused on 2026-12-13.*
- **Needs**: the user's answers on items 2 to 5 (items 3 and 4 answered 2026-12-13, see each; items 2 and 5 remain); the watcher's `python3 /home/filip/code/in-the-loop-foundation-domain-streams/jobs/readiness.py slim --root /home/filip/code/in-the-loop` (a dry run) and then `--apply` before the landing, which resolves VF-103's stray file; one more `next` after the landing.
- **Closes when**: the items under *Left open* are each answered or built.

### VF-103: a readiness receipt that lists a bundled jar's every entry is too large to commit

- **Status**: decided by the user, 2026-12-23. Three later receipts of real resolutions were written in the small form and committed (`cfe8f2b5fe3c`, `0d50af0c2848`, `ec3cd824651f`). They stand for the rerun of XTable's, which would show nothing new.
- **Until then**: open, fixed on the line of `in-the-loop-proof-campaign-fast-follow` (VF-104, item 6): the receipt is committed there in its new form (3,904,203 bytes, from 196,521,154), and both forms read 14 archives and 1,166,908 entries with the digest `1cc85664bdbfa9cb570dbffedf438aa0a73e8fd39acf4f20e7761f6fb4fac4c6`. It closes at that line's landing, once the watcher has run `python3 jobs/readiness.py slim --root /home/filip/code/in-the-loop --apply` from that line's checkout, which brings the stray file in the default checkout to the same form instead of deleting it. One correction to *Found*: the limit that refused the file was 100 MiB (`sync.py`'s `jj()` raises jj's 1 MiB for its own commands), not 1 MiB. Left: `bundle.files` and `fetchRun` are still written whole, and a task's own `artifacts-*.json` still lists every entry.
- **Raised**: 2026-12-03 by the brief queue's watcher, landing the guided Java PR calibration's setup on vm-1: XTable #906's resolution `20261203-173555-resolve-9620d4ce5e56-xtable-906-build-th` and its task `20261203-170600-guided-java-pr-calib-xtable-906-landed-te-de560ad0`, both passed.
- **Found**: the receipt `verification/readiness/receipts/9620d4ce5e56631fb28f2a6f07d326b98973b9b33c58e320bd4fe9e8dd8317ce.json` is 196,521,154 bytes. Almost all of it (176.6 MB) is `offline.outputs`: `artifacts-fix.json` and `artifacts-parent.json`, 88.3 MB each, because each of their seven archives is listed with every entry it holds, and the setup kept XTable's bundled `xtable-utilities` jar (about 1 GB a pin; judgment call J5, as the brief inspects that jar). jj refuses to snapshot a new file over 1 MiB, so the copy in the default checkout is left untracked (`Refused to snapshot some files`), and every jj command there warns about it; the machine's store holds the same bytes under `~/.cache/in-the-loop/readiness/receipts/`. The XTable task passed on the store's copy, so nothing ran wrong; what is missing is the committed receipt the setup record cites.
- **Needs**: the receipt to name a large output's entries by count and digest (as it already does in `entries.count` and `entries.sha256`) and to leave the listing in the output file or the private archive, so that a receipt stays committable whatever the case keeps; with a test on a jar of many entries. Until then the watcher leaves the file untracked and does not raise jj's limit.
- **Closes when**: XTable #906's resolution, run again, writes a receipt that commits.

### VF-101: what three independent reviews found beside the promotion writer and the run did not fix

- **Status**: decided by the user, 2026-12-23. Items 1 to 10 and 11c are fixed or are stated limits. The user confirmed that a promotion reads the decisions of the promoted commit, and that withdrawn logs stay in the private store. Items 11a, 11b, 11d and 11e are declined: one host promotes, it pushes with a key, and nobody keeps an archive elsewhere.
- **Until then**: open. Nothing here publishes or pushes by itself what it should not on the ordinary path; each item is a robustness gap, a wrong report or a design question, and says what would trigger it.
- **Raised**: 2026-12-02 by the third cycle of the promotion-design run ([results](../llm-dlc/loops/in-the-loop-promotion-design-proposal-results.md), *What three more reviews found*). Three reviewers with no part in the code read what the run had added beside the writer: the detection store; the checkpoint, sealing and adoption; the transfer budget and the rehearsal's isolation. They reported 40 defects, about a third of them older than the run. The run fixed 28 in full and 4 in part, with tests. These are the rest, and what is left of the four, with the reviewers' reproductions under `~/.cache/in-the-loop/promotion-design/review3-{a,b,c}/` on the machine that ran them.
- **Left open**:
  1. **Which commit's decisions a promotion reads.** *Fixed in the run's fourth cycle, by the run's own choice, which the user can reverse.* `sync.py release` read `llm-dlc/allowlist.json` and `llm-dlc/reviewed-findings.json` from the working copy of the checkout it was asked from, though it "reads no working copy" otherwise. It now reads them from the promoted commit (`sync.Redactor(at=COMMIT)`), as the earlier writer did from its candidate workspace: that is the reading nobody had changed on purpose, it makes the tag's commit hold the decisions its logs were published under, and it cannot waive more than the earlier writer did. The dry run says how the asking checkout's files differ. What it does not do is honour a decision taken back after the promoted commit: neither writer does, and a withdrawal is what keeps a log back. The other readings (`develop`'s tip, or both) remain open to the user; the choice is one argument in `promotion.publish_pending` and `receipt_problems`. Test: `test_promotion.py`, *the decisions in force are the promoted commit's*.
  2. **The spool's uploader under load.** *Fixed in the run's fourth cycle, each with a test in `test_artifacts.py`: the place is given back for each sleep and one process stays; a settling caller works its own occurrences alone and starts nothing after its deadline; the lease's clock starts when the put is admitted and a claim lost in the wait sends nothing; a read says its size and is large like a write.* As found: (a) `upload --drain --stay` sleeps up to 300 s while it holds the uploader's place, so a log sealed meanwhile, and a promotion's `settle`, wait for it. (b) `Archive.settle` checks its timeout only between passes and, when no uploader is at work, uploads the whole due backlog before it answers (reproduced: `timeout=2` returned after 13 s and 120 unrelated occurrences). (c) An object's lease starts before the budget admits it, so a wait longer than the lease has a sibling lane send it again. (d) Only a write can be "large": four reads over 1 MiB take every request slot, and a receipt waits behind them.
  3. **Cases `transfers.py attention` cannot see.** *Fixed in the fourth cycle (`test_transfers.py`): a receipt still failing an hour after its objects were verified is a case (`receipt`) and the staying uploader tries it again every five minutes; an attempt that ends in an error no store raised is recorded as failed, so it backs off and reaches the ceiling, and eight attempts that ended with their worker are a case too (`stuck`); a slot records who holds it and since when, and one held for an hour is a case (`slot`). An intent that keeps failing is still no case of its own: it fails with the objects of the same store.* As found: a receipt or an intent that keeps failing while its objects are verified; an exception other than a store's own that ends an upload pass and leaves its object `transferring`, taken again at each lease's end with attempts that never become a case; a holder of slots that is stopped and not dead. (A journal that cannot be opened, and a tool that cannot be asked, are cases since this run.)
  4. **Requests outside the budget.** *Fixed by the workflow-integrity run, 2026-12-03: every probe of the canary is admitted by the budget and measured under an endpoint of its own (`canary:r2:BUCKET`, `canary:worker`), its DELETE included, and so is a download by `tool_time.py --fetch` (`test_artifacts.py`, *the canary's probes are admitted by the budget and measured*, against a made-up store and Worker that note at each request whether a slot is held; `test_tool_time.py`, *a download is admitted by the transfer budget and measured*).* As found: the probes of `artifacts.py canary`, which `attention` names as the way to settle an authorization case, and `tool_time.py --fetch`. One at a time, and not measured.
  5. **The budget is of an environment, not of the host**: *the first half is fixed in the fourth cycle: the host's own budget is set in `budget.json` alone, and the two variables set only a budget that was named.* *The second half is fixed by the workflow-integrity run, 2026-12-03: the uploader of the machine's own archive is started with the host's environment (`artifacts.service_env`: where things are, and nothing of the starter's, so no `ITL_` variable and no session mark), as the default checkout's code, and the one that stays records its code and hands over to the landed code after a landing; `transfers.py attention` names one that runs other code (`test_artifacts.py`, class `Harness`). A test that named no budget takes no slot of the host's. What is left: a process that sets `XDG_STATE_HOME` for itself still has a state folder, and so a budget, of its own; the variable is the host's own setting on some machines, so it is kept.* As found: a process with `ITL_TRANSFER_REQUESTS` set, or with another `ITL_TRANSFERS_HOME` or state folder, has slots of its own, and the uploader keeps the environment of whoever started it.
  6. **The wrangler fallback writes over an object.** *Fixed by the workflow-integrity run, 2026-12-03: the fallback asks the bucket first and sends nothing unless the name is free; the same bytes there are a put already done, other bytes and no answer are refused (`test_performance.py`, *the fallback put never writes over an object*). The test that relied on the replacement now models the bucket and what the CDN serves of it apart: the object was whole all along, a stale edge served other bytes, and the next upload finds the log served and puts nothing (its fixture fails any put over an existing object). What is left: wrangler has no put that only creates, so two uploaders that both find a name free can both put; and what wrangler prints for a missing key is matched from its documentation, not from a run, since this machine has the token and no wrangler.* As found: with no R2 token on the machine, `put_log` uses `wrangler r2 object put`, which replaces what is under a log's name; the S3 path only creates. An existing test relies on the replacement to mend a put the CDN then served wrongly, so it was left.
  7. **What a rehearsal leaves when it is killed**: *fixed in the fourth cycle: a rehearsal records the process that runs it, and the next one removes what a dead one left unless it was kept (`test_rehearsal.py`).* As found: about 3 GB under `~/.cache/in-the-loop/rehearsals/` with copies of the journal, the decision records, the detection store and its key, which nothing sweeps. `--keep` leaves the same on purpose.
  8. **What a checkpoint still does not open.** *Fixed by the workflow-integrity run, 2026-12-03, each with a test. A checkpoint opens zip (every member, its name and the stored file), xz, zstd and bzip2, nested to four levels within the 512 MiB it opens, and reads UTF-16 and UTF-32 text; what it cannot open (an encrypted zip, one whose members cannot be listed, 7z, rar, lz4, lzip, compress) is refused, and no acceptance clears it (`test_checkpoint.py`, class `Containers`, with a credential built at run time from pieces). A summary is held to its size at every path its bytes are committed under. A replace ref or a graft in effect stops a checkpoint, and `review --checkpoint`, before anything is read. A log's name is worked out from its file a piece at a time in `stored_digest`, `_from_workspace` and `judge_sealed` (`test_workspaces.py`, *a log is named from its file a piece at a time*, which fails any whole decompression). The checkpoint's policy version is 6, so verdicts kept under 5 are read again. What is left: a log is still whole in memory while it is scanned, which is the scan's own cost; and a container format with no reader in the standard library is refused, not opened.* As found: zip, xz, zstd and bzip2 containers and UTF-16 text (gzip alone is opened); a publication summary's size limit follows the path `git rev-list` first names a blob by; a local replace ref or graft would have the scan read one object and the push send another; `stored_digest`, `_from_workspace` and `judge_sealed` decompress a whole log in memory.
  9. **The detection store's rows are not protected from this user's other processes.** *Fixed by the workflow-integrity run, 2026-12-03 as far as one user's files can be: each row carries an HMAC of its content under the key in the state folder, and a row whose check does not hold (edited, moved to other content, of another key, or from before the check) is content never scanned, read again and replaced (`test_detections.py`, three tests); a value of four characters or fewer shows none of them in its mask; the shortcut's key includes the file's change time, which no `touch` sets, so bytes rewritten in place under their old time are read again, and nothing is kept for a file that changed while it was read (`test_performance.py`, *bytes rewritten in place under their old time*). What is left, and stays: a process of the same user that reads the key can write a row that verifies. Every agent on the machine is that user, so the check stops an accident and a tool that does not know the key, not an agent that sets out to forge; `LLM_TRACES_FULL=1` reads nothing kept.* As found: no integrity check on a row, and a value of four characters or fewer is its own mask in it (the same as in `scan-cache.json` before it; the file is mode 0600). `CheckCache.snapshot`'s shortcut by a file's size, time and inode could give `check` a stale digest for bytes rewritten in place.
  10. **A log sealed in the ordinary class stays there.** *Fixed by the workflow-integrity run, 2026-12-03 for every read through the tools: a log withdrawn from publication is closed to readers for good, and one a later check's rules refuse is closed until they pass it again; the recording of either fact tells the archive. A closed log is out of the upload queue, is not handed out by `log_from_archive` (so by no adoption or landing) from the spool, the cache or the store, and is not sealed again; its mark is published for readers on other machines, who find it by name with no listing ([specification](../llm-dlc/specification.md#original-outputs), *Withdrawal and closure*; `test_artifacts.py`, class `Withdrawals`; `test_workspaces.py`, *a sealed log the rules later refuse or a person withdraws is no longer handed out*). The same marks are what a person's `artifacts.py withdraw` writes for named records. What is left, by design: nothing is deleted. An object the store already holds stays in the bucket, readable with the ordinary token by a request to the bucket itself, until a person deletes it there; and a reader that is offline, with the log already in its cache and no mark seen, still reads its copy.* As found: when the rules later refuse it or a person withdraws it, the withdrawal adds a restricted copy, and nothing in the archive is deleted by an agent.
  11. **Left by the fourth cycle's two reviews of the third cycle's changes** (17 findings, 15 fixed with tests; [results](../llm-dlc/loops/in-the-loop-promotion-design-proposal-results.md), *What two more reviews found*): (a) facts restored from several machines are ordered by each machine's own clock, so a take-down recorded by a machine whose clock is behind the uploader's would read as public after a restore; one host makes the promotions today. (b) The remote is asked about the atomic update with prompts switched off, so a person who types HTTPS credentials at a prompt is told the remote refuses; this machine pushes over a key. (c) *Fixed by the workflow-integrity run, 2026-12-03: a checkpoint applies the decisions of the commit it pushes (`sync.Redactor(at=COMMIT)`), `review --checkpoint` lists and accepts against the same, and a refusal says how many decisions the asking checkout holds that the commit lacks (`test_checkpoint.py`, the acceptance test, which now passes only once the decision is committed).* As found: a checkpoint, unlike a promotion since this cycle, still applies the redaction decisions of the checkout it is asked from. (d) `store_for` knows this machine's own archive by its default path: one kept elsewhere by `ITL_ORIGINALS_HOME` would not be told from a named one. (e) The session table in `llm-dlc/README.md` does not say which promotion it was rendered at; the overview does.
- **Needs**: item 1 the user's decision before the earlier writer is retired. Items 11(a), 11(b), 11(d) and 11(e) are open and were left out of the workflow-integrity brief. What is written as left under items 5, 6, 8, 9 and 10 is each a limit of the design and stays unless the user asks for more: of them, only item 10's (bytes that stay in the bucket) needs a decision, namely whether a person's delete, or a lifecycle rule on withdrawn keys, is wanted.
- **Closes when**: each item is fixed with a test, or declined here with the reason.

### VF-100: three redaction changes of the promotion design that would change what is published, written up and not built

- **Status**: decided by the user, 2026-12-23. All three are declined. Nothing was proposed for the allow list since 2026-12-05, so the cost they were to save is gone.
- **Until then**: open, for the user to decide. Nothing here is built (the user, 2026-12-02, decision 3 of [`in-the-loop-promotion-design-proposal.md`](../llm-dlc/loops/in-the-loop-promotion-design-proposal.md)): each item would publish, withhold or waive something without a person deciding it. Item 1 of the same list, the detection cache keyed by digest, changes no decision and is built.
- **Raised**: 2026-12-02 by the promotion-design run, from the proposal's section *Redaction with less operator work* and the allow list as it stood at `d718adf6`.
- **Found**, in [`llm-dlc/allowlist.json`](../llm-dlc/allowlist.json) (918 approved entries, 917 proposed by an agent):
  - **Who decided.** 895 by the user or the maintainer at a terminal, 23 by a run's watcher under delegation (18 and 5, all with checked evidence: 11 a tracked file, 9 a file on `main`, 3 a stated public origin).
  - **When.** 725 of the 918 were approved on two days, 511 on 2026-11-21 and 214 on 2026-11-27: batches, each under one typed confirmation. The other 18 days had 1 to 35. A count of approvals therefore says how many values were waived, not how often the rules are wrong about a new value, which is what a rule change would rest on.
  - **What they are.** 837 are `long-token`. 518 of those are the ciphertext Codex records for its reasoning (`gAAAA…`, 400 to 900 characters), which redaction policies 6 and 7 have removed at the source since 2026-11-22 and 2026-11-23: that class recurs no more. Of the other 319: 78 are labels that join a case or role to a public commit's hash (build-cache and branch names, pin labels such as `P01-fix-<sha>`), 24 are test and class names, temporary paths and job names, 15 are file names of apt's package cache, 15 are bcrypt hashes from a public test-vector table, and the rest are singletons. No approved value is a bare 64-hex digest: the rules do not flag one, so the proposal's own example (a digest in a typed field) costs nothing today. The recurring cost is in *composed* identifiers.
  - **What the other kinds are.** 45 `public-ip`, 21 `auth-header`, 13 `other-home-dir`, one `ipv6`, one `mac-address`.
- **The three items.**
  1. **Settle a recurring false positive where the value originates** (proposal item 2). A producer that writes a value in a typed field (a pin label built from a case id and a commit, a job id, a cache key) would declare it, and a finding whose value is exactly that field's content in that producing format would be waived for that field only; a look-alike in a command or free text would still be raised. *What it changes:* values are published without anyone having seen them, on the strength of the producer's declaration. *What would have to hold:* the declaration is checked against the artifact it names (the commit exists and is public, the label is the one the setup's lock records), the exception names the field and the format and nothing wider, and the kinds the redactor removes stay out of it, as they are out of the allow list. *Evidence for:* 78 of the 319 non-ciphertext long tokens are of this composed kind, from three producers (the setup's pin labels, Gradle's build cache, the queue's branch names). *Evidence against doing it now:* 78 values in a month is under three a day, already approved in batches.
  2. **Make exposure an explicit action, with private staging** (item 3). A redacted log would go to private staging as soon as it is sealed (built: `seal_logs`, the ordinary archive), and its publication would be an action of its own, which a release could authorize for bytes already prepared, or which could run earlier when a policy says so. *What it changes:* the possibility of publishing a log before a promotion. Today a log becomes public only by a promotion a person asked for, after `check` and a person's look at the warnings. *What is already true without the change:* the bytes are staged where the public Worker cannot read them, a publication is verified from the served URL apart from the put, a put never writes over another object, and each publication is a recorded fact (`promotion.py`). *The decision:* whether any class of log may be published by policy before a person promotes. Nothing in the pilot argues for it: publication took no measurable share of a promotion once the bytes were at hand.
  3. **Let a withheld trace satisfy the trace policy** (item 4). An authorized private-only or withdrawn disposition would count as that trace's evidence once its original is recoverable, and an unresolved required finding would stay pending. *What it changes in what a reader sees:* a promoted commit's trace line could resolve to "withdrawn" by a rule rather than by a person's `unpublish --reason` or a delegated watcher's `withhold`. *What is already true:* a withdrawal is honoured by the old writer and the release inventory (24 of the 1,088 traces of the promotion of 2026-12-02 are withdrawn, each with its restricted occurrence), and a withdrawal recorded after a publication stands over it. *The decision:* who may give a private-only disposition, and for which findings, beyond the delegation of [`specification.md`](../llm-dlc/specification.md#redaction).
- **Since redaction policy 10** (2026-12-04, VF-115), a value of a review kind is a marker in a log unless a person approved it, and nothing waits for a review. That bears on two of the items; none is decided or built by it.
  - *On item 1.* Its cost was a person's decision that something waited for: a composed identifier warned until it was approved, and an agent had to propose it. Now the identifier is redacted and the work goes on, so what item 1 would save is a marker in a log, which is readability. The question it asks is unchanged, and stands out more plainly: a producer's declaration would put a value into a published log that no person has seen, where today's default is that it is not there. The evidence to decide it by changes too: not approvals a month, but how many markers a campaign's logs carry for values of the three producers, which `check`'s notes now count. If it is built, the declaration has to be matched at sealing, on the machine that seals, by the value in its typed field: a marker's id is keyed and says nothing to a later reader.
  - *On item 2.* The risk it carried is smaller: a sealed log holds no value of a review kind that nobody approved, so an early publication would expose no undecided finding, only what no rule detects (which a person's look before a promotion is still there for). Its cost is new: an approval puts a value back only in a log that is not uploaded yet, and a published log is not republished (VF-114). Publishing at sealing would close that window at once, and every approval would then be for later logs only. Early publication and readable logs pull against each other unless VF-114 is built.
  - *Item 3* is not touched: a withheld trace is a disposition of a whole log.
- **Needs**: the user's word on each, separately. Item 1 is the only one with a measured recurring cost, and it is small since policies 6 and 7.
- **Closes when**: each item is decided: built with its own test and specification text, or declined here with the reason.

### VF-097: lessons from the 2026-12-01 Java PR runs for the next product brief: runner disk, resolution rounds and caches, the sandboxed checkout, prune, brief generation, and setup defaults

- **Status**: decided by the user, 2026-12-23. 18 of the 20 items are fixed or settled, with the code still in place. For the two that were the user's to decide, today's rule stays: a tool nothing can pin blocks its whole request (16), and two builds are compared strictly (18). The entry keeps its item numbers, because the code cites them.
- **Until then**: open, and **cumulative**: later runs add items here rather than opening a finding each, until the next product brief takes them up (the user, 2026-12-01). Items 1 to 6 and 8 to 14 were taken up by the brief `in-the-loop-vf097-runner-and-setup-lessons` on 2026-12-03 and are **fixed**, each with its commit and replay receipt under *Outcome* below; item 7 was settled before. Items 15 to 20 were added by that run. Items 15, 17, 19 and 20 were taken up by the brief `in-the-loop-run-lessons-fast-follow` on the same day and are **fixed** (*Outcome of items 15 to 20* below); items 16 and 18 are design decisions for the user, each written up there with what it would take, and are what keeps the entry open.
- **Update 2026-12-13** Brief 19 extends fixes 4, 11–13 and 19 with Maven miss cleanup, 37 checked profiles, reusable revision-specific builds, automatic JDK promotion and cross-workspace result checks. Items 16 and 18 still need the user's decisions. A failed pin still blocks its lock and differing archive entries still matter.
- **Raised**: 2026-12-01 by the advisor session, from the queue's runs that day: `java-pr-fast-follow` (generation, setup and domain), `java-pr-project-depth` (generation, and setup cycle 1), and the watcher's disk handling between them. The queue was held at 11:22 UTC for a VM restart to enlarge the disk. Items 8 to 14 were added on 2026-12-02 from the runs after the restart: `java-pr-project-depth` (setup cycles 2 to 5, then domain) and `java-pr-intake-2026-11-30` (setup and domain), and from the three landings.
- **Found**, one item each, with its evidence:
  1. **The runner has no free-disk floor.** It holds admission on a memory floor but admits jobs whatever the free disk. The fast-follow and project-depth setup waves each took about 25 GB in under an hour: free space fell 122 → 86 GB and 70 → 50 GB and 48 → 31 GB on `/`, recovering only as jobs finished. `pipeline.py` has no pause, hold or drain command, and `single_run.py stop` stops an agent, not the committed jobs it queued, so the only lever was not letting the watcher's wait start another runner.
  2. **`pipeline.py prune` cannot release a failed job whose outputs were never captured.** Ten attempt folders stayed because their outputs original was `missing_input`. Seven, about 2.1 GB each, about 15 GB in all, were failures from 29 and 30 November (preservation 451, 457, 539 and 551, the S48 Maven-plugin read, and resolves `48822672` and `5422a4fa`), with their results committed and the work redone by later jobs. The watcher deleted them by hand with the user's approval.
  3. **Resolution stops on a round count, not on progress (fast-follow judgment J18).** `jobs/readiness.py` defaults `rounds` to 5, and the batch set 6. Spring Framework #37593 and #37718 were withheld at `round-limit` while still progressing: each round asked the door for 2 to 8 new paths that the next round had (parent POMs, framework-docs' `jackson-annotations` 2.13.2, JUnit 6.1.2's suite engine, Log4j 2.26.1). Gradle stops at the first configuration it cannot resolve, so each round finds one layer. The setup agent gave those two tasks 16 rounds by hand. Two parts to the product change:
     - end a resolution when a round asks the door for nothing new, with the existing ceiling of 50 as the backstop;
     - have a round discover more than one layer, for example by asking the build to resolve every configuration it can and report all its misses.
  4. **A Gradle home kept between rounds remembers its first misses (fast-follow judgment J17).** JUnit #5852 was withheld as no-progress: Groovy 5.0.7's jars (groovy-ant, -astbuilder, -datetime and nine more, for a detached configuration) were staged by round 2, but the Gradle user home outlived each round and held the record of the first miss, so Gradle never asked the door again. The setup worked around it by starting every Gradle run with an empty home. That multiplies disk and download by the number of parallel Gradle resolutions: five JUnit resolutions at once took about 20 GB on 2026-12-01. The fix belongs in `jobs/readiness.py`: clear Gradle's record of failed lookups between rounds, not the whole cache.
  5. **A shared clone from a bare mirror fails inside the job sandbox.** In the fast-follow setup's first task wave, 45 of 47 tasks were withheld at the consumer stage because `git clone --shared` from the machine's bare mirrors (then checkout) failed in the sandbox. The setup's own `case_task.sh` switched to fetching each pinned revision by id, depth 1, from the mirror into a repository of the step's own, and asked for all 47 again. The pattern came from the setup's script, not the product. But nothing in `/run-setup` or `jobs/README.md` says which checkout works in the sandbox, so the next setup can make the same mistake. Commons Codec also needed a full mirror (judgment J15) because the shallow one could not serve its pins.
  6. **Brief generation does not look for earlier work on the same project.** `java-pr-project-depth` was chosen to measure reuse within a project (10 Lucene, 7 Spring, 6 each of Commons IO, Parquet and Jackson Databind). Its generated brief writes each case alone:
     - Commons IO #874 and #905 (a single-byte versus bulk-read comparison) and Spring #37394 and #37401 (the same `CompositeMap` fixture) get separate fixtures;
     - nothing points at example 403's Lucene index, the Proof Workflow's Commons IO control, or the class-path discovery results for Log4j 2;
     - nothing asks the run to record what it reused and at which revision.

     Generation should look up each repository's earlier evidence (catalog examples, project workflow records, earlier run results) and propose shared fixtures across cases of one project. The setup agent did reuse the fast-follow setup's generator, case script and lessons, so reuse already happens one stage later.
  7. **JUnit #6281 exposed a claim-wording error in the domain run.** The 2026-12-02 contract check dismissed the upstream candidate for VF-065. In q1 and q2 the prediction “cleanup still runs” was scored using an annotated `@AfterEach` marker. Cancellation in `BeforeEachCallback` skips the annotated lifecycle phase in both extension orders. The more specific q5 observed the extension's `AfterEachCallback` during teardown. Both original refutations count against the registered predictions. [Contract check, upstream tests and paired receipts](projects/junit-team/junit-framework/6281/d5bb51782c9c66addfdecb22b9cd7cdd1609f57b-7d2f611ee153f8cf031ef03093c393c26520ad6d/hints.md)
  8. **Landing does not bring the script inventory up to date.** A run's own scripts under `verification/` reach the line with no rows in `verification/scripts.md` and `scripts.json`, so `jobs/test_script_inventory.py` fails on the line until someone runs `python3 jobs/script_inventory.py --write`. On 2026-12-01 this was done by hand five times: after fast-follow's scripts (`wpuxlmzx`), the project-depth setup (`uuypmkpn`), entry 38's landing (`uywywvmu`), entry 41's setup (`pwyrpqky`) and entry 41's landing (`rvsumkvk`). `llm-dlc/tools/landing.py` already re-projects `lib/tests/costs.json` after a merge (around line 222). It could re-render the script inventory the same way, in the same commit.
  9. **Older Byte Buddy agents cannot attach inside the job sandbox (project-depth judgments J14 and J17).** jackson-databind #6241's POM pins Surefire to `PrimarySuite`, and at both pins the same seven Mockito tests failed. Byte Buddy 1.15.10, which that 2.23 pin resolves, could not self-attach through an external process in the sandbox. The 2.24 pin of #6462, on Byte Buddy 1.18.15, ran the same suite clean. Allowing self-attach (`-Djdk.attach.allowAttachSelf=true`, J14) was not enough: the agent then failed to start in the forked test JVM. Loading Byte Buddy's agent at JVM start (`-DargLine=-javaagent:…/byte-buddy-agent-1.15.10.jar`, J17) worked, and both sides ran the suite with no failure (4,855 and 4,851 tests). The `/run-setup` task template could preload the resolved Byte Buddy agent for a JVM test step whenever Mockito is on the test class path. That would stop each setup rediscovering this from a withheld log.
  10. **The parent side of a test the PR adds (project-depth judgment J15).** For jackson-core #1636 and Avro #3822 the landed test class does not exist at the parent, so a step declared with `--tests` cannot pass there. The setup set `CASE_PARENT_TESTS=none` by hand, which builds the parent's jars alone. The task template could make the parent side build-only whenever the selected test class is absent at the parent, or runs nothing there, and record that it did.
  11. **Each setup rediscovers a project's offline-build settings (project-depth judgments J12, J13 and J18).** Lucene's temp-cleanup service needs `.gradle/tmp`, which only its `gradlew` creates. Log4j 2's `validate-changelog` reads a schema from logging.apache.org (skipped with `-Dxml.skip=true`). Log4j 2 #4245 also needs its two `java9` modules named in `-pl`, which `-am` leaves out. Each was found by reading a withheld log, and each lives only in that setup's `make_request.py`. A per-repository build profile, which the next setup of the same project starts from, would carry them forward. This is item 6's reuse, at the setup stage.
  12. **A SNAPSHOT parent that has gone (project-depth judgments J16 and J19).** Three Jackson 3.1 cases (jackson-core #1619 and #1695, jackson-databind #6048) need a SNAPSHOT parent POM that is gone from Sonatype and from every mirror here.
      - **What setup did:** under the user's standing decision of 2026-11-26, it fell back to released inputs. A release is not the revision the pin was built against. For #6048's parent no release holds the file at all (J19), so that side stayed withheld.
      - **What the domain run found:** the exact pinned Java sources, resources and version template compile without the expired build parent. The Jackson Core class-path builds and #6048's module were built that way (`llm-dlc/loops/java-pr-project-depth-brief-results.md`).
      - **The product change has three parts:**
        - when only the build parent is gone, setup builds the module from its exact sources with a minimal synthesized build, before falling back to releases;
        - the released-input fallback becomes a built-in step, recorded as a changed condition, instead of a judgment made again each run;
        - a SNAPSHOT that a resolution does fetch (fast-follow fetched 3.1.9-SNAPSHOT) is kept in a local mirror, since snapshot repositories expire them.
  13. **Setups handle JDK toolchains inconsistently, and none fetches a pinned JDK.**
      - **Aliased:** Guava's POMs select a JDK 27 toolchain, and the intake setup's `toolchains.xml` offers this machine's Temurin 25.0.5+8 *as* version 27 (intake judgment J8). Guava is then built and tested on a different JDK from the one its build asks for.
      - **Withheld:** the fast-follow setup withheld Caffeine #1982 and #1990 instead, for want of a JDK 26 (fast-follow judgment J11).
      - **Substituted:** the intake setup also put Temurin 17.0.21+9 in place of the brief's stock OpenJDK 17.0.10+7 for Guava #8921 (intake judgment J9), although that case's claims count JDK-internal lookups.
      - **What already works:** the intake domain agent caught the substitution. It found the publisher's checksum for the exact 17.0.10+7 and added it to the setup request, and readiness fetched it, with its checksum and version checks passing. The fetch came from `https://github.com/adoptium/`, under the warn rule, and that source is proposed and waits on the user.
      - **What is missing:** setup should fetch the JDK release a build's toolchain names, by checksum, by default, as Gradle and Maven distributions already are. Aliasing should be allowed only as a recorded judgment that the run's claims then carry.
  14. **Whole-archive digests mistake a build that is not byte-reproducible for a different build (intake, Kafka #24440).** Two builds of the same Kafka revision differed in 9 archives a side by whole-JAR SHA-256: the offline Gradle runtime and an independently rebuilt consumer inventory. Yet the members matched: 407 of `kafka-group-coordinator`'s at the parent, and 408 at the fix. The domain agent worked around it by copying the exact archives from the offline export into a retained-runtime operation (readiness `c1dae5bd39b2`). Its evidence is in `runtime-binding.json`, under `verification/projects/apache/kafka/24440/`. Readiness receipts could record per-entry digests beside each archive's hash, and binding checks could compare at that level. Timestamps or entry order would then not read as a different build, nor need a workaround each run.
  15. **A build task that downloads by itself cannot be served by a door (Caffeine #1982, the first blocker of item 13's replay).** Caffeine's `errorprone.caffeine` plugin registers `downloadCaffeine`, which opens `https://repo1.maven.org/maven2/com/github/ben-manes/caffeine/caffeine/VERSION/caffeine-VERSION.jar` from the build's own JVM, outside Gradle's dependency resolution. Behind a door it fails with `java.net.UnknownHostException: repo1.maven.org`, in the fetch run and offline alike (readiness `d30bd2ea0545`, withheld at the consumer stage as `undiagnosed`). A build profile can state flags, environment and preparation steps; it cannot pin a file and lay it where a task expects it, which is what this needs (the jar by its checksum, under `build/errorprone/` of each module, and the task left out).
  16. **A tool nothing can pin blocks the whole pin of a request.** The JDK cases were made a setup of their own for that reason, and the first pin of that setup was blocked for both cases by two JDKs only one of them names. A block for the cases that name the tool alone would be a change to what a lock is.
  17. **A job that names a field the runner's line does not know stays `queued` with no reason.** The replay job of items 1 and 2 named `resources.disk`, which this brief added to a job's format; the runner at work was the watcher's, on the line before, whose format refuses an unknown field. `view` (computed on the newer line) said `queued` and nothing else. `pipeline.py resubmit` copies the reservation and has no way to drop it, so the job asked for again had the field taken out of its file before it was committed.
  18. **Two builds of one JUnit revision differ in an entry.** For JUnit #5852 the job's build of `junit-jupiter-params` is not bound to the build its resolution proved: 223 entries on each side at the fix (222 at the parent) with different entries digests. Binding by entries refuses it, as it must. The receipt of that day recorded the two digests and no entry by itself, so the record cannot name what differs; receipts made from `tsxyqrsx` on keep each entry's digest and name it. Whether an entry that only stamps a build (a manifest's build time, if that is what it is) may be set aside is a judgment nobody has made, and the product does not make it.
  19. **`wait --batch` returned at once for a row whose job had been asked for again.** After `resubmit` made a new job the row's current one, `wait --batch vf097-replays-jdks-pin` printed `settled: 1 finished` while that job was still queued. Seen once; the cause was not looked into.
  20. **The floor and a result's disk peak are the runner's, and the runner at work is the watcher's.** During the replays the runner was on the line before this brief, so no admission of the real wave was measured by the floor and no result carries `disk`. The resolver runs at the job's own revision, so each receipt does carry what its resolution took (`disk`: up to 3.98 GiB a resolution here). The first wave after this line lands is the first the floor reports on; enforcing it stays a person's switch (VF-099).
- **Outcome**, item by item, for the brief `in-the-loop-vf097-runner-and-setup-lessons` (2026-12-03; commits by jj change id, receipts by the first characters of their key; the run's [results page](../llm-dlc/loops/in-the-loop-vf097-runner-and-setup-lessons-brief-results.md) has the tests and the receipts before):
  1. **Fixed** (`skmupmzr`). A free-disk floor in admission with a recovery target, report-only here (`disk_floor` 64G, `disk_recover` 96G, `disk_mode = "report"` in `verification/pipeline.toml`), each result's peak on disk, and `pipeline.py drain` and `admit`. Replay: job `20261203-080659-vf-097-items-1-and-2-replayed-the-free-d`, passed, 19 tests on throwaway repositories (the report's log line, a job deferred under the floor and started above the target, a drain during which the running job finishes). Not shown on the real queue: item 20.
  2. **Fixed** (`skmupmzr`). `prune` releases a failed attempt whose outputs were never captured once its result is committed and a later job superseded it and settled, and `prune --dry-run` lists each with its bytes and the rule. Replay: the same job's second step, 3 tests. On this machine's real state the dry run lists none: the folders of 2026-12-01 were deleted by hand then.
  3. **Fixed** (`oknmuvnm`). A resolution ends when a round asks for nothing new, 50 is the backstop, and the receipt says how it ended. Replays: Spring #37593, receipt `f535b8b55aa0`, and #37718, `c7b41a8b5fc9`, both ready with no `rounds` in the request, each in one round ("round 1 ran through with no network and asked for nothing new"), because the fetch run behind the open door now goes through: the door gives Gradle's requests 30 minutes where the earlier fetch runs had failed on its 30 s read timeout. The rule itself ended jackson-core #1619's resolution in round 2 (`nothing-new`).
  4. **Fixed** (`oknmuvnm`). Between rounds the resolver clears a kept Gradle home's record of failed lookups and nothing else. Replay: JUnit #5852, receipt `4a00810ea1ec`, ready with a kept home, 3.31 GiB at its peak against about 4 GB for each of the five empty-home resolutions of 2026-12-01. It needed one round, so the clearing between rounds was not exercised by it; `jobs/test_door.py` shows that on a stand-in.
  5. **Fixed** (`vnpxttmz`). The task template's step fetches a pin by its id at depth 1 into a repository of its own; `/run-setup` and `jobs/README.md` say why that is the checkout that works in the sandbox; the pin job says when a mirror lacks objects of a pin's tree. Replay: all twelve cases checked out this way, in the resolutions and in the jobs.
  6. **Fixed** (`yvwksmpw`). `llm-dlc/tools/earlier_work.py`, which the generation prompt calls. Replay: on the list of `java-pr-project-depth` it puts Spring #37394 and #37401 together (the test class `CompositeMapTests`) and Commons IO #874 and #905 in one package, and points at example 338, the Proof Workflow's control on `BOMInputStream`, example 403 and the Log4j 2 registry entry.
  8. **Fixed** (`yvwksmpw`). `landing.py` renders the script inventory after a landing when the tracked scripts differ from it, in a follow-up commit, as it does the test-cost projection (which is a follow-up commit too, not the landing's own, as this item said). Replay: `test_landing.py`'s stand-in landings with the real `script_inventory.py`. *Since 2026-12-04 (`in-the-loop-proof-workflow-operations`) a landing times the inventory's listing and its render apart, each as a stage of its own in `landings.jsonl`, with the wait for the writer and every other stage (`landing_timing.py`).*
  9. **Fixed** (`vnpxttmz`). Byte Buddy's agent is loaded at the start of every test JVM whose class path holds it, without touching the build's `argLine`. Replay: jackson-databind #6241, receipt `a28c97beb8f2`, ready at `tests-run`; its job ran 4,855 tests at the fix and 4,851 at the parent with none failing, and the record says `byte-buddy-agent-1.15.10.jar` was loaded at the start of the test JVM on each side.
  10. **Fixed** (`vnpxttmz`). The parent side is build-only by the step's own decision. Replays: Avro #3822 (`a524a56760de`; `absent`: the parent has none of the landed classes) and jackson-core #1636 (`6268a6e37838`; `ran-nothing`: the parent's copy of the one landed class it has ran no test), both recorded, neither set by hand.
  11. **Fixed** (`vnpxttmz`). Build profiles under `jobs/profiles/`. Replays: Lucene #16382 (`9a3b6ff99002`; `gradle-properties-generated`, `gradle-tmp-in-tree`) and Log4j 2 #4245 (`9f0c53821bcf`; `skip-changelog-validation`, `java9-modules`), each ready from its profile with the settings the record names as applied.
  12. **Fixed** (`vnpxttmz`; the kept snapshot in `oknmuvnm`). Replay: jackson-core #1619's `landed-tests` was withheld as before (`0dcbaa5ad384`, `absent`), `setup.py fallback` added the task `exact-sources` with judgment J1, and that task is ready (`cccf3b06a58e`, level `builds`), its job's two archives bound by their bytes. The released-input step was not needed and so not exercised by a job; its test is in `jobs/test_template.py`.
  13. **Fixed** (`vnpxttmz`, and `qopmtpok` for what the replay found). A JDK a build or a claim names is fetched by its publisher's checksum, and none is offered as another version without a judgment on record. Replay: Guava #8921, receipt `0c4161ca9542`, ready: compiled on Temurin 27.0.1.1+4 and tested on 17.0.10+7 (40 tests a side), both fetched from `https://github.com/adoptium/` and pinned by the checksum beside each file. The publisher's API answered the first pin HTTP 403; its repository of releases is asked now, so no new source is needed. Caffeine #1982 started its build on the fetched Temurin 26.0.2.1+1 and compiled its build logic on 25, then met item 15.
  14. **Fixed** (`oknmuvnm`, `vnpxttmz`, `tsxyqrsx`). Replay: Kafka #24440, receipt `6ecf0433036a`: the job's build of `kafka-group-coordinator` (408 entries at the fix, 407 at the parent) is bound to the build its resolution proved at the level of its entries, no archive by its bytes, with no retained-runtime operation; the step's control on that jar is bound by its entries when packed again and not bound with one class changed. Item 18 is the same check saying no.
- **Outcome of items 15 to 20**, for the brief `in-the-loop-run-lessons-fast-follow` (2026-12-03; its [results page](../llm-dlc/loops/in-the-loop-run-lessons-fast-follow-brief-results.md) has the tests, the replays and their receipts):
  15. **Fixed** (`xpopzosy`). A build profile states the files a task of the build fetches by itself (`prepared`): `setup.py expand` makes each a tool of the request, pinned by its publisher's checksum, and the step answers for it on loopback at the address the task opens (an agent in every JVM of the build whose https handler serves that one address from the pinned bytes), or lays it at stated paths. The task runs as the build has it; leaving it out is the recorded alternative (`withoutPrepared`). Caffeine's profile states `downloadCaffeine`'s jar. The settings 47's setup left in three cases are in profiles too (Caffeine, Spring Boot, Micronaut Core; Tika's resources), a profile carries what a task needs to run, memory included, and `setup.py record` flags a case-level setting no profile holds. Found by the replay and fixed in `wokmvkuz`: a module a landing changed by a packed resource alone is a changed module, and a class path may be of several modules (a sibling a build takes as `provided` is no entry of its runtime scope). Replay: the setup `verification/setups/run-lessons-replays`, four cases with nothing set by hand, all ready: Caffeine #2010 (`ef2123d5ad53`, tests-run, Error Prone on: `downloadCaffeine` asked for the released jar twice a step and was answered with the pinned file, where #1982's replay was withheld at `d30bd2ea0545` and 47's first try at `bc860d0932bb`), Spring Boot #52368 (`7bcaf9135cdc`; 47's first try withheld at `e3f6720513d7`), Micronaut Core #14581 (`69df2a0db8d3`; `80453884ec0a` before) and Tika #3543 (`470f5f21582e`). The callers of the same brief, on class paths written from those receipts with no jar listed by hand (`jobs/classpath.py`): Caffeine #2010's two runtime configurations returned the twelve registered observations (job `20261203-163519-run-lessons-replay-caffeine-2010-s-calle-2f6025df55b4`), and Tika #3543's caller, whose six observations all threw `NoClassDefFoundError` on 2026-12-02, returned the six registered ones on the 41 entries of receipt `0903d737ca8c` (job `20261203-164511-run-lessons-replay-tika-3543-s-caller-on-5a2e8b774290`). That replay found one more defect, fixed in `urnkptzo`: a module's classified jars (Tika's test jar with dependencies) were recorded as its own.
  16. **Open, the user's decision: what a lock is when one tool cannot be pinned.** Today a request has one lock; any problem of the pin (a tool nothing pins, a signature that fails, a revision the mirror lacks) makes it `blocked`, and `tasks` and `record` refuse a blocked lock for every case (`jobs/setup.py`: `compose_lock`, `read_lock`). Blocking only the cases that name the tool would take: (a) the pin's problems as rows that name the entry and the cases that use it, in place of sentences (the request already says which case names which tool); (b) a state a case in the lock, with the lock `pinned` only when every case is, which is a new version of `itl-input-lock/v1`, since `state: pinned` is what every reader checks; (c) `tasks` writing operations for the cases whose entries are all pinned and `record` withholding the others at the pin, a row a case; (d) tests in `jobs/test_setup.py`. The decision is whether a request's lock may be partly usable: operations and the Proof Workflow's handoffs cite a lock whole, by its file and digest, so a lock that changes when the last tool is pinned changes what ready cases cited. A way that keeps a lock whole and needs no decision about what a lock is: `setup.py pin` offers the split itself, writing the cases that name the unpinned tool into a request of their own (what the JDK cases' setup did by hand). A signature that fails would block the whole request in either design.
  17. **Fixed** (`kkrppllz`). Every word a job's format gained has a level (`jobs/schema/job-format.json`); a job above the level the runner's code reads is `held` in `view` and `status`, with both levels, the words and whose code it is, and `resubmit ID --drop FIELD` asks for the same work without a word. `wait --batch` returns with exit 5 when every row left is held, naming what each waits for, and `single_run.py unhang` recognizes a wait on such a batch. Replay: job `20261203-161544-run-lessons-replays-on-stand-ins-a-setti-47ee3d597169`, steps 2 and 3 (a batch with a withheld job and a job of a word its runner does not read; a stuck batch wait).
  18. **Open, the user's decision: whether an entry that only stamps a build may be set aside in binding.** What it would take: (a) name the entry first: JUnit #5852's job run again on receipts that keep each entry's digest (those made from `tsxyqrsx` on do), so that `jobs/archives.py differences` says which entry differs, and whether it is a stamp at all; (b) rules by kind of entry, never by archive, that compare what is left when the stamp is taken out, so that anything else in the entry still binds (a manifest's main attributes without a fixed list of build-time attributes; a `pom.properties` without its comment lines); (c) a third level beside `archive` and `entries` in `archives.bound`, recorded with each entry set aside, both digests and the rule, and never reported as `entries`; (d) every reader of a binding (`jobs/classpath.py`, the project worker's inventory check, a receipt's outputs) taking that level only for a case none of whose claims reads the stamped entry; (e) the list of rules kept as the allow list is: an agent proposes one with its evidence, a person approves. The judgment to make is the risk: the entry that carries a stamp today can carry a real difference tomorrow, which is why the rule would decode and compare, not skip.
  19. **Fixed** (`kkrppllz`), and the cause corrected. The wait did not return for a job still queued: the job asked for again had finished 20 s before in the watcher's workspace and was not collected there, and a `finished` row counted as settled, so the lock composed next found none of its outputs. Such a row is no longer settled (the wait names it and the workspace that holds it at its timeout), and a stale batch map is read through `supersededBy`. Met on the way: the status of a result recorded on another head was never read for a prerequisite, so a job waiting for a readiness read "has not finished" while its resolver's failed result was on the watcher's line. Replay: the same job's second step; on the code before, its test prints `batch replays: settled: 1 finished`.
  20. **Fixed** (`kkrppllz`). The runner records the code it runs (`STATE/runner.json`, its first line of output, each result's `runner.code`), and hands over to its checkout's landed code when nothing is running: only to code that is the checkout's last commit and starts, in the same process, logged in `STATE/runner-handovers.jsonl`. A runner started before this line has no handover in it: the watcher restarts it once after the line lands, and from then on a landing needs no restart. The first wave after that is the first whose results say which code ran them. Replay: the same job's fourth step (a stand-in runner on an older line names the mismatch, hands over after the landing in the same process, and refuses an uncommitted edit and a landing that does not start).
- **Needs**: the queued [runner and setup brief](../llm-dlc/loops/in-the-loop-vf097-runner-and-setup-lessons-brief.md) (queue entry 44, `in-the-loop-vf097-lessons`) covers items 1 to 6 and 8 to 14. Item 7 is settled. For future refuted lifecycle claims, record the hook, the phase already entered and the upstream promise before recommending an external report (see VF-093). Item 13's Adoptium source was allowed by the user on 2026-12-02 (`pipeline.py sources allow`). Items 15, 17, 19 and 20 were taken up by the brief `in-the-loop-run-lessons-fast-follow`; items 16 and 18 wait for the user's decision.
- **Related work**: VF-099 takes up disk admission from item 1. VF-098 covers how a proof can leave a reviewed lesson for a later case to find in item 6.
- **Tracked in**: this entry; the fast-follow setup page `llm-dlc/loops/java-pr-fast-follow-brief-setup.md`, which holds judgments J11, J15, J17 and J18; the project-depth setup page `llm-dlc/loops/java-pr-project-depth-brief-setup.md`, which holds its own J12 to J19 (its J17 and J18 are not fast-follow's); the intake setup page `llm-dlc/loops/java-pr-intake-2026-11-30-brief-setup.md` (J8, J9); the advisor's notes.
- **Closes when**: each item is fixed, moved to a finding of its own, or taken into a brief, and this entry says which.

### VF-096: a commit with two trace lines for one session has its second log left out of the manifest, and the promotion then calls that log missing

- **Status**: closed 2026-12-23. Fixed on 2026-12-01 (`a30a1cba87`, with a test). The manifest lists `e5cf5761e486`, and the commit went through the promotion of 2026-12-19.
- **Until then**: open, product work in `sync.py`'s `link_commits`. It blocks the next promotion (the user's condition that the candidate's manifests account for every log).
- **Raised**: 2026-12-01 by the watcher, from the promotion dry run of `086f91cab058`, after the advisor traced the third missing log.
- **Found**:
  - **The missing log.** The dry run named `01a20c2d…/e5cf5761e486` as MISSING: commit `c00c6f585c7b` points at it, and session `01a20c2d`'s manifest on the line does not list it. That session is the Codex domain agent of entries 35 and 36. The log file is still stored in the default checkout.
  - **How the commit got two trace lines.** `c00c6f585c7b` is `uqwkxwwz` ("Carry public PRs and verified setup through the Proof Workflow"). On 2026-12-01, at the user's choice, the watcher folded the conflicted commit `wquvktkr` into it (`jj squash --from wquvktkr --into uqwkxwwz`), and jj combined both descriptions. So `uqwkxwwz` now carries two `LLM-Trace` lines for `01a20c2d`: its own (`25bae63f0809…`) and `wquvktkr`'s (`e5cf5761e486…`). The commit is on `develop` and immutable.
  - **Why the manifest drops it.** `link_commits` records, for each commit, only the first log named for the session (`log_sha256: shas[0]`), and `finalize_logs` keeps only the logs the commits reference. So the second log is unreferenced, and a re-sync (`sync.py sync 01a20c2d…`, tried and taken back) still leaves it out. The promotion's check reads every trace line, so it calls the log missing.
- **Needs**:
  - `link_commits` should record every log a commit names for a session (a list, or one entry per trace line), and `finalize_logs` should keep each of them. The readers of `commits[].log_sha256` (`sync.py trace`, the promotion's evidence, the summaries) should take the list.
  - Then a sync of `01a20c2d` lists `e5cf5761e486`, and the next promotion dry run shows no missing log.
  - Folding a commit into another, as here, is the case that makes it; any commit described with two trace lines for one session would do the same.
- **Closes when**: a test with a made-up commit carrying two trace lines for one session shows both logs in its manifest, and the promotion dry run of the line names no missing log.

### VF-093: Commons CLI #443's refuted column prediction was our claim's error, not an upstream bug; the claim needs restating and a retest

- **Status**: closed 2026-12-23. Restated and retested on 2026-12-13: job `20261213-142400-pr-commons-cli-443-7-review-301848f4` passed, and the review `backlog-13-v1` reads that both revisions align for all six paddings. The first review keeps its wrong prediction, so its candidate `RC-36094a5a33` is our own mistake, not a defect.
- **Until then**: open. The upstream candidate is dismissed and stays out of VF-065 (the user, 2026-12-01). What remains is the local claim: restate it, then retest.
- **Raised**: 2026-12-01 by the watcher, from the user's investigation of the PR Proof Workflow's review of [Apache Commons CLI #443](https://github.com/apache/commons-cli/pull/443), in workspace `cli443-investigation` (no tracked changes there, and no upstream report).
- **Found**:
  - **What the review said.** Entry 35's domain run reviewed #443 at its submitted head (`b263d66d990f`) and recorded that direct JVM calls refuted "the stronger fixed-column prediction at padding 6, 7 and 8". The review sits at `verification/projects/apache/commons-cli/443/340b50c30ef3774403518e4210c17bbf61572635-b263d66d990f30200ed9e647f7f227d9db784330/review.md`, line 57 in the investigation workspace.
  - **Why it is not a bug.** #443 makes the seven-character `Options` heading the minimum width of the first column, and the formatter still has to fit the option itself. For `-n` with left padding *p*, the rendered option is *p* + 2 characters wide, so the submitted code places both `Since` and `1.0` at zero-based column max(7, *p* + 2) + *p*. The registered assertion required 7 + *p* at every padding. The `Since` heading and the version under it stay aligned at all three paddings ([HelpFormatter.java, lines 430–479 at the submitted head](https://github.com/apache/commons-cli/blob/b263d66d990f30200ed9e647f7f227d9db784330/src/main/java/org/apache/commons/cli/HelpFormatter.java#L430-L479)).

    | Left padding | Our prediction | Submitted code: `Since` / `1.0` |
    |---:|---:|---:|
    | 5 | 12 | 12 / 12 |
    | 6 | 13 | 14 / 14 |
    | 7 | 14 | 16 / 16 |
    | 8 | 15 | 18 / 18 |

  - **The bug behind the PR is real, and already reported upstream.** On released Commons CLI 1.11.0, the public `printHelp` API with one `-n` option of version `1.0` throws `NegativeArraySizeException` at padding 1 and 2, and prints aligned pairs 14/14, 16/16 and 18/18 at padding 6, 7 and 8. So the PR keeps the released behaviour in the three disputed cases, as its author intended.
  - **What this says about claims.** A review can report a "refuted prediction" that is an error in the claim, not in the code. Here the claim fused two things: that each row lines up under its header, which is what the PR is about, and an exact column number, which is a separate formula.
- **Needs**:
  - **Restate the claim.** Make the alignment claim *row column == header column* (for `Since` and its version, at each padding), and keep the exact column, max(7, *p* + 2) + *p*, as a separate assertion.
  - **Retest** #443 at its parent and submitted head with the restated claims, and record the earlier "refuted" result as a claim error.
  - **Product, for the Proof Workflow:** when a registered prediction is refuted, the review should say whether the refutation was checked against the code's own rule before it is reported as a finding. That keeps a claim error from reading as an upstream defect.
- **Not in**: VF-065. The candidate is dismissed.
- **Closes when**: the restated claims are registered, the retest has run at both revisions, and the review reads as alignment holding, not as a refuted prediction.

### VF-092: the strict native checker stops on the formatter's default output stream

- **Status**: closed 2026-12-23. Both conditions are met through a stated assumption, `--assume-system-out-sink`: jobs `20261214-062027-brief-20-cli-443-on-original-jars-and-ob-8b2772f8bc20` and `20261222-162200-registered-schedule-cli-443-79eba79d`. The stop named below fell on 2026-12-22 (`6682da0f15`). The padding claim itself is still not proved. It stops at the JVM's initial line separator, see [the results](../llm-dlc/loops/registered-schedule-checks-results.md).
- **Until then**: Open at the next operation. The [Brief 20 replay](experiments/jvmcontract-20/commons-cli.json)
  on 2026-12-14 verified both original JAR digests and the caller class. The explicit output premise
  passes the default-stream read. The JVM printed `7` in the independent control. Strict checking without
  the flag refused the read, the scoped plain write passed, and even the scoped call refused `checkError()`.
  The three scoped checks on each pin then stopped at `Appendable.append(CharSequence)` in
  `HelpFormatter.appendWrappedText` (parent line 515, fix line 517). A later attempt needs a qualified
  target for this interface call and the exact effects on the supplied writer. Preserve the padding
  domain 3–8, including the fix's counterexamples at 6–8. No whole-method result is claimed.
- **Raised**: 2026-11-30 on vm-1 by the Commons CLI #443 Proof Workflow. The original source pair is `340b50c30ef3774403518e4210c17bbf61572635` and `b263d66d990f30200ed9e647f7f227d9db784330`.
- **Found**: the public caller passes its own writer to `HelpFormatter.printHelp`. The strict checker for `PublicCaller#aligned(int)` reaches a read of `java.lang.System.out` on both pins and returns unverifiable. Separate original JVMs evaluated the same predicate for every registered padding value. The submitted revision refutes the stronger fixed-column prediction at 6, 7 and 8. [Pinned plan, original readbacks and checker receipts](../verification/projects/apache/commons-cli/443/340b50c30ef3774403518e4210c17bbf61572635-b263d66d990f30200ed9e647f7f227d9db784330/review.md)
- **Needs**: a product brief may investigate sound treatment of the stream read when an explicit writer is supplied, with a control where the default stream is observable. The project needs no credentials or intent clarification.
- **Closes when**: strict verification on the original selected classpath gets past that operation with a justified model or binding, and the control preserves an observable use of the default stream.

### VF-086: setup.py's default task job holds each step to the whole task's test promise, and looks for reports in the wrong place

- **Status** Closed 2026-12-13 in brief 19. The generated consumer roots report globs at the task output and applies an unscoped minimum once, after both steps. Explicit per-step promises still apply separately. The [S48 pipeline fixture](../jobs/test_setup.py) adds two report writers with one test each, requires two in total, and checks the offline receipt and the passing job without a consumer override.
- **Raised**: 2026-11-29 by the watcher, from preservation's setup run (session `f4c83eba…`, commit `mnxwsmqx`), which found it.
- **Found**:
  - **Where:** `tasks_manifest` (`jobs/setup.py`, near line 1164) writes one job a task at the level `tests-run`. It gives every step the task's whole promise, `{"promises": {"tests": task["tests"]}}`. A task of two steps, the fix and the transplant on the parent, so has its fix step held to both sides' total, and to the parent's expected failure.
  - **Reports:** the job names no place for its test reports. The evidence check falls back to `reports/**/TEST-*.xml` at the checkout's root, while the task's script writes them under the task's output folder (`verification/setups/BATCH/out/CASE/TASK/`).
  - **What happened:** the four ready cases of preservation's setup (451, 539, 551, 457) all had passing builds and receipts. Their task jobs still failed: "0 test(s) executed, and the step promised at least 12 (no file matches reports/**/TEST-*.xml …)". For 451 the fix step ran 6 tests, all passing.
  - **The work-round:** the setup agent gave each task a `consumer` block in its request. Each side is held to half the minimum, the named failures are expected on the parent only, and the parent runs even if the fix fails. That leaves the operations, and so the receipts, unchanged.
- **Needs**: `tasks_manifest` should split a task's promise by step (each side's own tests, the expected failures on the side that declares them), and name where each step's reports are. A unit test should cover a two-step task at `tests-run`.
- **Closes when**: a setup request with a two-step `tests-run` task and no `consumer` block gets task jobs that pass when its receipts do.

### VF-083: nothing but an operation's own repositories keeps a run from asking outside; a switch was considered and not built

- **Status**: decided by the user, 2026-12-23. Reporting what a run asked outside is enough. A `local only` switch won't be built.
- **Until then**: open, for a later review. Nothing is wrong today and nothing is to be done now (the user, 2026-11-28).
- **Raised**: 2026-11-28, by the session that had been the agent of the generic-jobs-pipeline run, while revising the brief that follows it ([`in-the-loop-setup-as-a-tool-brief.md`](../llm-dlc/loops/in-the-loop-setup-as-a-tool-brief.md)) with the user. Machine `vm-1`; no job ran for it.
- **Found**:
  - **The permission is the machine's, and it stands.** Since 2026-11-28 this machine's runner may fetch from four outside sources (Maven Central, the Gradle plugin portal, Gradle's distributions, `repo.spring.io`: `fetch_allow` in the machine's settings, the user's decision), and from any source a person grants later (`python3 jobs/pipeline.py sources allow`). That holds for every resolution job on the machine, from any checkout and any run.
  - **A brief can want less and has no way to say so.** The brief above wants its gates set up from what the machine holds. Nothing lets a run, a brief or a person say "this work asks nothing of outside": a request to an allowed source goes out whoever asks.
  - **What does hold.** A resolution asks only the repositories its operation names, and its pinned inputs. So an operation that names mirrors on the machine and no other repository asks nothing of outside. Every outside request waits its turn in the machine's one queue, is counted in the receipt (`fetch.outside`), and warns above a ceiling ([`operating-notes.md`](../llm-dlc/operating-notes.md#fetches-of-a-builds-inputs-go-through-one-queue)).
  - **What does not.** That is a property of how an operation is written, not of the machine. A resolution job's step has the host's network, restricted by its fetcher's own rule alone, and a job of the first format has the host's network outright ([`jobs/README.md`](../jobs/README.md#setup-a-running-case-asks-for)). Two existing gates ask Maven Central for a few files when rerun, since their operations name it: S48's (`verification/merged-pr-links/s01-s50/maven-war/`) fetched 2 files from it in job `20261128-134250-…`, a BOM and Maven's own distribution, 9.6 MB.
  - **What was proposed, and the answer.** A machine setting, off by default, under which every resolver refuses any host but the machine itself, switched on for a run that is meant to go outside. The user declined it: "I don't want to do the on / off setting because that is a rabbit hole that could have other side effects." Their rule in its place: "If we can avoid downloading outside stuff, we should, for efficiency and consistency." A mirror on the machine was made usable with no permission the same day (`qlsvxyusmpkr`), so preferring one costs nothing.
- **Needs**: the user's review, when it next comes up. Nothing before. What there is to weigh then:
  1. leave it as it is: an operation's repositories decide, and the receipts report what was asked outside;
  2. a declaration on a job or a run ("local only") that the resolver checks, which touches no machine setting;
  3. the door of the brief above, behind which a fetch run reaches nothing but the door: where a build can reach then is a boundary of the machine's and not the fetcher's care, and a door given no outside repository is local by construction;
  4. the machine switch, with its side effects looked at first: the jobs of the first format that have the host's network, the gates that name Central, a watcher's runner already at work.
- **Tracked in**: the brief above, whose gates name local mirrors alone and report `fetch.outside`; this entry.
- **Update 2026-11-29, the user's direction on outside fetching** (built on the line `fetch-judgment`): the allow list is what the user vouches for, not the edge of what may be fetched. Under the runner's `fetch_unlisted = "warn"`, now the default, an https source outside the list is fetched when an operation names it. Its receipt warns, and the source is proposed (`pipeline.py sources`, `status`, `sync.py check`) until the user answers with `sources allow`. A listed source's redirect to another outside host is followed and noted. What no mode allows: an unlisted source that is not https, a path that leads out of a folder or is encoded twice, a user part, and a redirect into this machine or its network. The user's reason: agents should be vigilant even with trusted sources, which can be compromised too, so hard restrictions slow the work and add false confidence. For the question this entry holds: a run that must show nothing outside was asked now has a declaration, `fetch.unlisted: "refuse"` on an operation (or the runner's `fetch_unlisted`). It refuses sources outside the list, which is not quite "local only": a listed outside source is still asked. Option 2 above, a declaration the resolver checks, is therefore half built.
- **Closes when**: the user decides whether a declared local-only mode is wanted, or that reporting what was asked outside is enough.

### VF-082: the examples router links pages that examples 147 and 148 do not have

- **Status**: closed 2026-12-23. The router links `example.json` while an example has no page (`12a01e0946`, 2026-12-21), two tests check it, and all 3,196 links resolved on 2026-12-23.
- **Until then**: open, minor. To be settled in the future revamp of examples, not on its own (the user, 2026-11-28).
- **Raised**: 2026-11-28 by the advisor session (`e61d882b…`), while checking the links of `examples/README.md` for the user's routing pass (workspace `project-structure`, on `3556fdc29e72`).
- **Found**:
  - **The links.** The generated table *All examples* in [`examples/README.md`](../examples/README.md#all-examples) (written by `examples/tools/build.py --index-only` from each `example.json`) links the rows of 147 and 148 to `README.md` pages those folders don't have. Each folder holds only `change.patch`, `example.json` and `gaps.contracts`. The link checker of `llm-dlc/tools/test_architecture.py`, run on that page, reports both. The page isn't one the test checks, so nothing fails.
  - **Why the pages are missing.** Both are constructed B11 examples that never reached a proof ([VF-002](#vf-002-examples-147-148-and-149-never-reach-a-proof)): on 2026-11-07 they failed in 3 s in `build.py`'s contract staging, and the timebox deferred them. No run wrote a `result.json`, so no page was rendered. The router lists them anyway, with a link to the page a run would write.
- **Needs**: the user's direction (2026-11-28): a larger revamp of `examples/` is planned, likely moving towards "cases". Address this as part of it, not on its own. Whatever replaces the router should not link a page that no run has written: it can show an example that hasn't run without a link, with its reason (here VF-002), or not list it.
- **Tracked in**: this entry; VF-002 for why the two never ran.
- **Closes when**: the revamped catalog has no link to a missing page (a link check over it passes), and 147 and 148 are listed with their state, or run.

### VF-079: a session's trace line lands on commits it did not make

- **Status**: closed 2026-12-23. The rule was decided on 2026-11-28, and a sync from another workspace leaves this one's working copy alone (`current_here` in `sync.py`, with a test). Since 2026-12-11 (`0a1ec6a7e8`) earlier commits aren't stamped by date any more.
- **Until then**: open, for the user to decide whether the rule changes. It did not come with the convergence on one run skill; it was seen twice during it.
- **Raised**: 2026-11-27 by the session that did the convergence on `/orchestrate-run` (`43b290ac…`).
- **Found**:
  - **The rule.** `sync.py` (`link_commits`) takes a session to have made every mutable ancestor of `@` whose author date falls while the session ran, and `@` itself while the session is live. Nothing ties a commit to the session whose command made it.
  - **Other sessions' commits.** The convergence's first commit was made on a line with three unpublished commits of that afternoon under it, and its sync put its session's line on all three: `kpvkzxtv` and `roktuvru` (allow-list proposals) and `ulxlynun` (the user's own approval of them, made from their terminal). Each now names three sessions (`6c5c7798…`, `e61d882b…`, `43b290ac…`), of which at most one made it.
  - **Another workspace's working copy.** At 19:20 UTC a sync of the session `43b290ac…` ran in the workspace `merge-fixes`, where another session was writing the change that lets `sync.py sync SESSION` render a session whose transcript is another workspace's (`oxqtlxmx`, on `develop` since that evening). The session was live, so that workspace's working-copy change was given its trace line, and the log the line names was stored in `merge-fixes` alone. From then on `check` failed in the session's own workspace with `log 614ccbcc12c9 is neither stored locally nor uploaded`, until `sync.py adopt-logs` brought the log over; it failed twice more the same way, on the next sync there and on the commit. The change was committed with the line, as were the three VF-077 commits under it. The rule is in the line's `sync.py` as it was: a sync of a live session from another workspace's transcript will do the same again.
- **Needs**: the user's decision between two readings of a trace line.
  - **Leave the rule.** A line then means "a session that was running when this was made", a commit with several lines does not say which of them made it, and [`llm-dlc/specification.md`](../llm-dlc/specification.md) should say so.
  - **Tie a commit to the session whose command made it:** the changes its own `sync.py commit` and its commit hook recorded, with the date window kept for a commit that has no line at all.
  - Under either, a session rendered from another workspace's transcript should not be given the rendering checkout's `@`.
    - **Done 2026-11-27,** by the advisor's change after `ynzzzokp`: `sync.py`'s `current_here`. Only the session running the command, or a live session whose transcript is the checkout's own, is given its `@`. A live session synced by name from another workspace's transcript is not. The rule for what a trace line means is still the user's to decide.
  - The three commits keep their lines: trace lines are not edited by hand.
- **Tracked in**: this entry.
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): not addressed. What the pipeline now records for attribution is on the job, not on the commit: `submitted.run` and `submitted.session`. How a trace line lands on a commit stays with `sync.py`.
- **Decided 2026-11-28 (the user): leave the rule, and write it down.** A line means "a session at work when this was made". A commit with several lines doesn't say which session made it. The rule is in [`llm-dlc/specification.md`](../llm-dlc/specification.md#identifiers), under *What a trace line means*, and the README's *Explore it* says the same. Tying a commit to the session whose command made it is opened as product work in VF-084. The second part, leaving another workspace's working copy alone, was done in `current_here` (above).
- **Closes when**: (the rule is decided and written down: done 2026-11-28) and a sync of a session from another workspace's transcript leaves that workspace's working copy as it found it.

### VF-076: a domain run meets offline gaps the setup never resolved, and only a job that fails finds each one

- **Status** Closed 2026-12-13 on domain evidence checked for brief 19. After the initial setup, the Java PR transfer study [requested the missing XML provider](setups/java-pr-proof-transfer-20/request.json) for Maven #12237 in one task, *xml-provider-closure*. Its [only resolver](results/2026/12/05/20261205-015424-resolve-8db15451ef84-build-the-trusted-m/result.json) made the [offline receipt](readiness/receipts/8db15451ef84f01d053232c2ee0f9a9c18a101b2b24c6f1cb811896ce3bdd832.json) ready in one fetch and one offline run. The [waiting job](results/2026/12/04/20261204-230517-java-pr-proof-transf-p17-maven-12237-xml-fbed9028/result.json) and both later users, [guided](results/2026/12/05/20261205-020000-java-pr-proof-transf-guided-17-45957197/result.json) and [reproduction](results/2026/12/05/20261205-020000-java-pr-proof-transf-reproduction-17-a1d18841/result.json), passed. No failed discovery job was needed.
- **Raised**: 2026-11-27 by the watcher, at the user's request, after the Spring Boot S01-S50 domain run (entry 27, Codex Astra, session `c3caedf3`).
- **Found**:
  - **What the setup resolves:** the setup phase resolves online, and checks offline, what the setup itself builds: each case's modules and their transitive closure, at both pins (98 checkouts, after a second pass). That is what its 49 build jobs needed.
  - **What the domain run needed beyond it:** the domain work reached tasks the setup never ran. Its Maven WAR check ran the Spring Boot Maven plugin's own integration harness, which builds the dependency BOM and prepares Maven binaries. Verification jobs run offline, so each missing artifact failed a job:
    1. `20261127-141531-inspect-maven-repackaged-spring-boot-{fix,par}`: `createResolvedBom` needed `org.apache.activemq:activemq-bom:6.1.8`, not cached.
    2. `20261127-142145-resolve-the-pinned-maven-boms-from-the-r`: the same goal, with the BOMs resolved locally, still failed.
    3. `20261127-142917-read-retained-pom-bytes-at-the-original`: the retained POM route failed in 3 s.
    4. `20261127-143502-run-both-original-maven-war-builds-with`: past the BOMs, `prepareMavenBinaries` needed `org.apache.maven:apache-maven:3.9.13`, not cached.
    5. `20261127-145103-read-both-original-maven-wars-with-a-pin`: passed, with a replay script that fetches the published Maven 3.9.13 archive itself and builds a local mirror from the setup's caches.
  - **The cost:** five jobs of 1 to 5 minutes and about 45 minutes of the run's time, each finding only the next gap. Setup phases had the same pattern: S's first 41 builds failed on modules outside each case's own (VF-070, items 11 and 12).
- **Why it happens:** the setup can't know which tasks the domain work will reach, and a domain agent can't resolve anything online inside a job. So the only way it finds a gap is to fail a job, one artifact at a time.
- **Needs** (directions, none chosen):
  1. **An ad hoc setup agent during runs** (the user's suggestion): a domain run records a request to resolve named tasks or artifacts online, and a setup-role session (or a tool run by the watcher) resolves them, verifies them offline and returns, while the domain run waits or works on other cases. It fits VF-072's worker request.
  2. **A resolution job:** a job kind allowed network access only to the dependency repositories, which resolves a named Gradle task's or Maven goal's dependencies into the shared offline cache and verifies them offline. A domain agent submits it like any other job.
  3. **Wider setup resolution:** the setup also resolves the build-plugin integration paths a brief's claims name (here the Maven plugin's harness), at a cost in setup time.
  4. **A first failure that names everything:** a job's offline failure lists every missing artifact of the task, not the first one, so one resolution pass covers it.
- **Tracked in**: this entry; VF-070 for setup phases; VF-072 for the worker request.
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): direction 2 is built, and its closure evidence is not in yet. A job can need a readiness operation (`submit --needs-readiness`, [`jobs/readiness.py`](../jobs/readiness.py)); it waits alone while a resolution job, admitted by the watcher's commit, runs the task offline in rounds, fetches what each round asks for from the sources the runner authorises, and publishes a bundle with a receipt that wakes it. On a made-up nested build one request took three rounds and no failed consumer job (`jobs/test_delayed_setup.py`). S48 itself is replayed inside one job. Its first run (`20261128-000950-replay-s48-s-delayed-setup-as-one-reques`) passed 10 of 13 checks: the one request, the consumer waiting alone while an unrelated job finished, the admission, the offline sandbox and three controls (the BOM withheld, a wrong digest for Maven, a repository that does not answer) held, and the resolution stopped in its second round because the gate's own view of the cache was inconsistent for Gradle; the corrected run, job `20261128-003144-replay-s48-s-delayed-setup-as-one-reques`, passed all 17: one resolution job, two offline rounds (the Maven distribution by its pinned digest, then the BOM's POM once Gradle named it), four WARs read by a fresh offline consumer on both pins and equal to the committed readbacks, and no failed consumer job. The files' dates also correct item 1 above: the BOM had been in both caches since the setup phase (07:47 and 07:53 UTC), so `createResolvedBom` failed on Gradle asking a repository that had not supplied it, not on an absent file; only the Maven distribution was absent. The status stays open: it closes on a domain run, and none has used this yet. Direction 4 is not built: the resolver reads what each offline round names, not all of a task's needs at once. What it fetches is laid in Maven's layout, which a Gradle build does not read by itself: every readiness view carries an init script that gives the build a file repository over the fetched modules, and with it an ordinary Gradle build passed a gate of its own (job `20261128-012905-a-gradle-build-reads-offline-a-library-t`, 14 of 14 checks: Spring Boot's core module compiled offline, with a library taken out of every cache, named by Gradle, fetched with its module metadata, and read from that repository). The S batch's offline misses were of that kind.
- **Correction 2026-11-28, later the same day** (the run's fourth cycle): the passing S48 run above did not show the task ready on prepared inputs alone. A review found that the offline run took the network away and left the runner's home directory readable, and when the sandbox was made to give a task an empty home ([`jobs/sandbox.py`](../jobs/sandbox.py), `alone`), S48's gate failed, 10 of 13 checks (job `20261128-023123-replay-s48-s-delayed-setup-as-one-reques`): the Spring Boot build's own Maven run reads `org.apache.maven.plugins:maven-plugin-plugin:3.6.1` from Maven's default local repository, and the earlier runs had found it in `~/.m2/repository`, 770 files that the S setup's online job for S48 left in the home on 2026-11-27 and that no record names. That is a second kind of gap beside the one this finding was raised for: an input a setup fetched into a place it never recorded, which every later offline job then depends on unseen. With that folder declared as something the task reads, copied with the digest of its tree and laid into the empty home, the gate passes, 17 of 17 (job `20261128-024257-replay-s48-s-delayed-setup-as-one-reques`): S48 is shown ready by one request on the base, the bundle and that one declared folder, which no resolution fetched and nothing verified. An ordinary Gradle build passes under the clean sandbox (job `20261128-023123-a-gradle-build-reads-offline-a-library-t`, 14 of 14). And the control VF-070 describes was replayed for real on some S cases, from the cache as the setup's first pass left it ([results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md#the-s-batchs-first-setup-as-a-control)).
- **Update 2026-11-28, after the run landed** (with the user): the declared folder is verified now. The user chose to have the home's Maven repository read against a digest rather than leave it as a path nothing vouched for: an entry of an operation's `reads` may name the digest of a file or of a folder's tree, which is checked before a resolution's first round and before a job is handed the bundle ([`jobs/readiness.py`](../jobs/readiness.py), `check_reads`). S48's operation names the copy's digest, and its gate passes 21 of 21 (job `20261128-134250-replay-s48-s-delayed-setup-as-one-reques`), a control with another digest withheld at the base stage among them. The 770 files are thereby known to be the same bytes at every run; they are still fetched by no resolution, which waits for a fetch phase the build tool drives. The same day the machine's runner was given the sources it may fetch from (Maven Central, the Gradle plugin portal, Gradle's distributions, repo.spring.io; the user's decision), and a job that needs another source now waits and asks: `python3 jobs/pipeline.py sources` lists what is asked for, and `sources allow URL` is a person's command. The status is unchanged.
- **Update 2026-11-28, the setup-as-a-tool run** ([results](../llm-dlc/loops/in-the-loop-setup-as-a-tool-brief-results.md)): the fetch phase the build tool drives is built, and S48 no longer needs the declared folder. An operation with a `door` gets one fetch run in which the task's own steps run in the clean sandbox with a repository door on loopback as the one thing that answers ([`jobs/door.py`](../jobs/door.py)); the door asks the operation's repositories under the fetcher's rule, verifies each file by the repository's checksum and stages it; the proof is then the task with no upstream, behind the same door closed. S48's operation reads no copy of the home's Maven repository and copies nothing: the gate `door-maven-war` passed **28 of 28** (job `20261128-180048-s48-with-no-copy-in-its-reads-a-maven-pl`): one request, one resolution of **two starts** (a fetch run of 364.5 s and an offline run of 328.0 s), the Maven plugin's closure through the door in the one fetch run (240 files, 10.8 MB, each against its checksum; 2,008 paths asked, 1,725 answered from the base's own cache), the BOM from a folder of this machine, the consumer's readbacks equal to the committed ones, and three controls withheld with nothing published (a wrong digest for the pinned Maven distribution, a plugin POM that is not what its checksum says, the closure in no source). By rounds this cannot be done at all: Maven names one artifact a failure.
  - **What that does not show, and the qualification that stays:** the closure came from the copy made on 2026-11-28, served by the gate as a repository on loopback that stands for Maven Central, and verified by the checksums inside that copy. Gate 3's qualification changes from "a declared folder" to "resolved through the door from a local copy". It is removed when Maven Central serves the same closure, which is the follow-up run's first case ([its brief](../llm-dlc/loops/in-the-loop-door-online-follow-up-brief.md)); the gate's record lists the 240 paths the door would have asked Central for.
  - **The front door for a domain agent** is the [`/run-setup`](../.claude/skills/run-setup/SKILL.md) skill: mid-proof, it says the case, the task and what it is missing (`python3 jobs/setup.py add`), which becomes one more readiness operation of the case's request and one job that waits, and no failed job is spent finding what is missing (direction 1 and 2 above, as one path; `jobs/test_setup.py` takes a mid-proof ask through the pipeline on a fixture).
  - **A sample of the S batch, which is not the acceptance result** (job `20261128-193627-the-acceptance-sample-of-setup-as-a-tool`, 22 of 22 checks; the user, 2026-11-28: the gate is the batch's 47 offline cases, and this job is a sample of them): fourteen case setups through `jobs/setup.py`, from this machine's own mirrors. Thirteen were ready at `tests-run` after one fetch run and one offline run each, and none of their jobs failed for want of an input (nine passed, four failed on the transplant alone); S16, from released inputs, is withheld with the files that differ. Nothing was asked of a repository outside the machine: 0 files, and 0 of the 5,614 questions a door's upstream put.
  - **The whole batch** (job `20261128-213300-the-s-batch-set-up-as-a-tool-its-47-offl`, then `20261128-233800-three-s-cases-the-whole-batch-run-left-w`): the 47 offline cases as one request, each from its pins with empty caches. **46 came ready after one fetch run and one offline run each** (43 in the one request; S20, S23 and S26 in a second, after two faults of the gate's own stand-ins were repaired), and no job of the 46 failed for want of an input: 43 passed and 3 failed on the transplant alone, each as its last job of 2026-11-27. **One request a case, and no job spent finding a gap.** S19 is withheld and is not a gap of setup: its test asks a server on the internet, and it passed on 2026-11-27 because that job had the network.
  - **Three fresh readers** reviewed the line: one before the sample (the door, the fetcher, the sandbox: ten findings and five controls that guarded nothing) and two at the end (the setup tool: thirteen findings; the records, the gate and the pages, in two passes). Each finding is fixed, with a control that fails without its guard where code changed, or listed as a limit, in the results page.
  - **Still open for this entry:** no domain run has used the skill mid-proof on a real case, and the door has not asked a real repository on purpose. Both are what the closing condition waits for.
- **Update 2026-11-29, the door-online run** ([results](../llm-dlc/loops/in-the-loop-door-online-follow-up-results.md)): **the door has asked a real repository on purpose,** in a run the watcher watched, with a forecast of every request written and approved first.
  - **S48's closure from Maven Central:** ready after one fetch run and one offline run, as forecast to the request. There were 523 requests to `repo.maven.apache.org` alone and 240 files, each verified by its `.sha1` and each the same by SHA-1 as the copy that stood for Central. 42 paths were absent and there was no warning. The consumer passed on the bundle (`20261129-021203-read-s48-s-upstream-maven-plugin-wars-on`). The qualification above ("resolved through the door from a local copy") is removed.
  - **S16's released inputs from 2.0.0.M4:** not served. `repo.spring.io` answered the first request with a redirect to a storage host that no source allows, and the fetcher would not follow it (1 request). S16 stays withheld, and allowing the host is the user's decision.
  - **What the run found that no loopback test had:** the keeper's admission commit lacked the operation of a request from another line, so the first resolution failed before asking anything (fixed, `svzqkoyx`). S48's replay sent a job's temporary files to the read-only view (fixed, `ytnynqus`). The other findings are listed in the results page, *What the run saw that the forecast did not say*.
  - **Still open for this entry:** no domain run has used the skill mid-proof on a real case.
- **Closes when**: a domain run that needs an unresolved task gets it resolved by one request or job, verified offline, with no chain of failing jobs.

### VF-075: a brief author drops the second observation that changes one input, leaves orders open, and picks heavier observations than needed

- **Retired (2026-12-22, change `zqpnmsmw`):** this entry names `brief-generation-template.md` and `single_run.py generate`, which are no longer in the repository. See [`llm-dlc/retired.md#generation-phase`](../llm-dlc/retired.md#generation-phase) for what replaced them and the last commit that has them.
- **Status**: closed 2026-12-23. Generating briefs from lists of pull requests was removed on 2026-12-22. By the queue's own count, all 154 cases generated since had a row for the changed input.
- **Until then**: open, waiting to be observed. The rules are landed (change `ntuqprsk`, 2026-11-27); the next generated list that has a rationale file shows whether they worked.
- **Raised**: 2026-11-27, by the user, from their comparison of six generated briefs (the lists L, N, O, P, Q and R, 155 cases) with rationale files they wrote. The brief is [`brief-generation-quality-takeaway.md`](../llm-dlc/loops/brief-generation-quality-takeaway.md), which has the counts. The rationale files and the comparisons are private and held out as controls for later briefs: no agent looks for them, and the counts in the brief are all this entry uses.
- **Found**:
  - **The actor and the phase.** The brief author (`single_run.py generate`, Codex Astra 6.2 at ultra effort), writing a brief from a list of pull requests, with the two texts of `llm-dlc/loops/brief-generation-template.md` around the user's handoff, as both stood from 2026-11-25.
  - **What held.** It misread none of the 155 cases and missed none, and was sharper than the rationale in 99 of them. Quality and generation time were flat up to 50 pull requests, so the limit on a list's size lies in setup and verification.
  - **What went wrong, the same way in every batch:**
    1. **The second observation that changes one input** (a reversed order, the other direction, a mixed argument) was dropped or blurred. In P, Q and R, 33 of 110 were kept, 62 partly kept and 15 dropped. In O, 9 of 20 were dropped. Of the 21 order variations in P, Q and R, 13 were dropped.
    2. **An order oracle was weakened** three times: "either order", or a check as sets, where the behaviour defines an order.
    3. **Heavier observations than needed** (databases, JMS, child processes) where a smaller public call would show the same: in Q, and in three cases of R. That costs setup time, which is the bottleneck (VF-070).
  - **What went right without being asked.** The author added 18 predictions of its own that the merged code is still wrong, and several were real upstream defects (VF-065).
  - **The cause.** A gap in the instructions, not overload: the rate does not vary with the size of the list.
    - The handoff asks for an intent, a control and a challenge, and its challenge varies "something the contract says should be irrelevant". Nothing asked for a second observation that changes one input that matters, so it was written only when the author thought of it, and often inside the challenge.
    - Nothing said when an order may stay open, and nothing weighed what an observation costs to set up.
    - The verification agents won some second observations back on their own, but not reliably: they decide the claim rows a brief has.
    - Nothing on the queue or on another line treated it.
- **Landed** (change `ntuqprsk`):
  - **The owner.** `llm-dlc/loops/brief-generation-template.md`. The handoff is the user's and is unchanged. `single_run.py generate` renders the template as before, with no new placeholder.
  - **Four rules for each case**, in the first text in full and in the continue message in short, since a later cycle starts after a compaction with the continue message alone:
    1. a claim row with the role `Variation`, beside the handoff's control and challenge: it repeats the case's main observation with exactly one input changed, names that input, and says what each revision should do; where the behaviour depends on order, it is the reversal;
    2. where the code under change produces an order, that order stated and checked, with no "either order" and no comparison as sets; an order stays open only where a contract the author names leaves it unspecified;
    3. the cheapest observation that shows the change: a plain public call on the shipped API before a database, a message broker, a server or a child process, and a heavier one only when the change can't be seen without it, with the reason in the case's technical notes;
    4. a claim row with the role `Remaining defect`, with an observation of its own, wherever the landed code still looks wrong to the author.
  - **Why rows with a role.** The agent that verifies a brief decides every claim row, so a second observation that is a row is verified, and one that is prose is verified by luck. The two roles also make the rules countable.
  - **The author's own check.** Its check before a cycle ends covers the four rules. With "The brief is complete" it gives its counts, and writes them into its record (`NAME-brief-generation.md`): the `Variation` rows and how many are reversals, the orders left open, the observations that need more than a public call, and the `Remaining defect` rows.
  - **A count by the queue.** `brief_queue.py rules FILE` counts what a written brief shows of the rules: the cases with a `Variation` row and those without, the `Remaining defect` rows, and the cases whose words leave an order open. The `brief` step of `next` gives the same count for a generated brief when it queues it (`caseRules`, a line for the user, and the queue's log). It refuses nothing: whether a row keeps its rule takes reading the case.
  - **The acceptance test.** The rules are tested in the texts an author is given, not in the template file:
    - `test_single_run.py`, `TheGenerationPhase.test_both_texts_give_the_brief_author_the_four_rules_for_each_case`: both texts as `generate` renders them hold each rule, by the words that carry it (`CASE_RULES`);
    - the generation test there reads the text the Codex stand-in was started with, and the run's continue message;
    - `test_brief_queue.py` reads the first prompt and the continued prompt of an author the queue started, and the count the `brief` step gives.
    - The failing fixture: the texts rendered from the template before the change lack all four rules, in both. The control: a text without the rules is told from one with them rule by rule, and a brief that keeps the rules has nothing named by the count.
  - **The baseline**, by `brief_queue.py rules` over the nine generated briefs on the line (235 cases): no `Variation` row and no `Remaining defect` row, as neither role existed, and 13 cases with words that leave an order open (the first list 2, L 4, P 1, Q 2, R 4).
  - **Not shown yet.** That an author follows the rules. The tests show what it is given, with stand-ins for the clients. The author's session is persistent, and the briefs it has written so far were written without the rules.
- **Needs**:
  - **The user:** on the next generated list that has a rationale file, repeat the comparison the same way. Count the second observations kept, the order reversals kept, the oracles weakened and the heavier-than-needed observations. The aim is most second observations kept, every reversal kept and no weakened oracle, with still nothing missed or misread. The places to look: the `Variation` and `Remaining defect` rows of each case, the technical notes for a heavier observation's reason, the author's counts in the generation record, and the queue's count.
  - **The watcher:** pass the queue's line and the author's counts on to the user when a generated brief is queued.
  - **To watch in the first brief written under the rules:**
    - a case now has four claim rows or more, where it had three. The `Variation` row reuses the main observation's call and fixture, so setup should not grow, but the domain run decides more claims: compare its time for each case with the earlier batches;
    - whether rule 3 costs sharpness: a public call that shows less than the database did is a weaker observation, not a cheaper one.
  - **This session's log** (decided by the user, 2026-11-27): the session read the advisor's memory notes at its start, including the notes on the control files, and its transcript holds them. Nothing from them is in the change. The user decided the log is published as it stands. This session runs no jobs, and the user would rather it had the context.
- **Tracked in**: this entry, and the note at the head of `llm-dlc/loops/brief-generation-template.md`.
- **Closes when**: the user's comparison of the next generated list that has a rationale file meets the aim above. If one rule did not hold, the entry narrows to that rule.

### VF-073: VF-058's remainder, reopened (a placeholder)

- **Status**: decided by the user, 2026-12-23. Withdrawn: it never got a scope. The frontiers stay readable in [VF-058](#vf-058-ordinary-configuration-startup-and-the-remaining-receiver-frontiers).
- **Until then**: open, a placeholder (the user, 2026-11-27). The user asked for VF-058's strict-native remainder to be reopened. This entry holds the number so that it isn't taken for anything else. Its scope is written when the user takes it up.
- **Raised**: 2026-11-27 by the advisor session, at the user's request. The user first asked on 2026-11-24, after the tk-recovery agent moved VF-058 to "Decided and closed".
- **Found**: see VF-058. That campaign's decision left four frontiers open:
  - the Commons Configuration startup question, at the `Properties` object `System.getProperties()` returns;
  - 6 of JavaParser's 8 ordinary strict-native claims, with arbitrary separator values owned by the native JVM startup model;
  - all 34 unrestricted paired overloads of the historical receiver cohort;
  - native scheduling from the worker's `Thread` constructor, tracked in VF-056.

  On 2026-11-24, strict native decided 4 of 46 sides and 2 of 23 pairs.
- **Needs**: the user's scope: which of those frontiers to reopen, and in which brief or model.
- **Closes when**: the user writes its scope here, or withdraws the reopening.

### VF-072: run agents lack the direction and the tools for fan-out, sealed producers and model-driven workers, so they reach for the run skills

- **Retired (2026-11-27, change `kkkqupww`):** this entry names `multi-agent-brief` and `run-brief`, which are no longer in the repository. See [`llm-dlc/retired.md#multi-agent-brief`](../llm-dlc/retired.md#multi-agent-brief) for what replaced them and the last commit that has them.
- **Status**: decided by the user, 2026-12-23. The fan-out is built and was used on two setups of 50 cases. Sealed producers and model workers on request are declined for now, because the work that wanted them was retired.
- **Until then**: open, a refactor (the user, 2026-11-27). VF-045's enforcement is done (see there); this is the cause it treated.
- **Raised**: 2026-11-27 by the advisor session at the user's request, after two queued runs reached for the run skills in one day.
- **Found**:
  - **The incidents** (details in VF-045):
    - two Codex workers read the run-brief skill on 2026-11-19;
    - the R01-R50 setup (Claude Opus 5.5, 2026-11-26) split 50 cases across 4 subagent forks and ran 43 builds inline (VF-070 item 12);
    - entry 25's agent started `blind-public-five-links`, a Codex `gpt-6.2-sol` run, itself on 2026-11-27, for its brief's part C;
    - entry 27's agent began with "I'll use the multi-agent brief skill" the same day.
  - **What each one wanted is real, and the product has no sanctioned way to give it:**
    - **Fan-out and wait.** Batches have 30 to 50 cases. The pipeline runs jobs in parallel, but one job per case means one hand-written `pipeline.py submit` per case, and waiting is improvised: `xargs -P` lanes, subagent forks, hand-written waits that match themselves (VF-069), and builds run inline.
    - **A sealed, independent producer.** Blind measurement needs a producer that cannot see the evaluator's files. Entry 23 built a filesystem allow list for it, and entry 25 built neutral packets, seals and `numbered_handoff.py --scaffold-only`. The pipeline's export of a commit into a fresh work folder is most of such a view, but nothing restricts what it can read.
    - **A model-driven worker.** Intent recovery from a PR URL (VF-063) needs a fresh model session. That is a paid session, and a run's agent has no way to ask for one. So it starts one itself or goes looking in the run skills.
  - **Wording points the agents at the run skills:**
    - the queue's domain prompt says "Review and implement `X-brief.md`", which matches `multi-agent-brief`'s description;
    - product briefs say "the watcher" and "the ordinary single-agent run" for the product's own Stage 2 and 3 workflow (entry 25's brief told its agent to "use the ordinary single-agent run");
    - the 11-19 prompts said "written for multiple agents".
  - **Related:**
    - the S01-S50 setup's dry runs did not cover the test tasks, and 41 of 49 setup jobs failed offline;
    - a setup job passed without running tests (VF-070 item 11);
    - the URL producer's model calls stopped on the client's cybersecurity filter (VF-061).
- **Update, 2026-11-27, the convergence on one run skill** ([`llm-dlc/retired.md`](../llm-dlc/retired.md)): the streams' skill and the proof run's skill are removed, so the queue's domain prompt no longer matches a second skill's description, and the one run skill, `orchestrate-run`, is the user's alone to start in Codex. That removes what the agents reached for. It gives them none of what they wanted: the needs below are untouched.
- **Needs** (product work, in order; the advisor's write-up `~/.cache/in-the-loop/advisor/agent-started-runs-writeup.md` has the evidence and acceptance tests for each):
  1. **Fan-out from a manifest.** `pipeline.py submit --cases FILE` writes one job per case from a step template. The documented wait is that a run agent ends its turn naming the job ids, and the watcher's `single_run.py jobs` waits. Acceptance: a 49-case setup submits its builds with one command and builds nothing inline.
  2. **Sealed producer jobs.** A job option that exports the commit with an allow list and a deny list of readable paths, runs a frozen producer, and records a digest of what was visible. Acceptance: a read of an evaluator-only marker fails inside the job.
  3. **A worker request.** A run's agent records a request for a model-driven worker (purpose, client, model, budget, inputs) and starts nothing. The watcher puts it to the user, and on approval starts a linked child run with its own record and cost. Acceptance: part C's five-link producer runs this way, with no agent-started run.
     - **The user's direction, 2026-11-27 (to revisit after the PR-URL review):**
       - **Unattended.** A worker request may run unattended. The user would rather fix a bad worker later than stall a run overnight.
       - **Warn, don't block.** A request outside the allow list of worker kinds and limits doesn't wait. It warns at once, in the watcher's next report and in the run's record, so drift is caught early.
       - **Delegated authority.** The watcher has delegated authority to handle named items itself: start approved worker kinds, and stop or restart a worker within limits. The list of items and limits is still to be written.
     - **The producer's client (decided: Astra keeps the judgment, 2026-11-27):**
       - **The evidence.** Entry 25's blind producer was deterministic, and 18 of its 20 stops were at the functional review, the intent judgment. Astra (ultra) already makes that judgment when it writes briefs from PR lists: the batches verified from those briefs held 486 of 506 merged predictions, with no filter stops across seven generations. The filter stop came during part C's replay, on Sol at high effort.
       - **The proposal.** Astra keeps the intent and registration judgment. The mechanics (pinning, preparing, binding, generating, replaying, evaluating) run as tools and verification jobs, not in a model session. No fallback to another model or client when the filter stops a case: even with good intentions that goes around the filter and risks triggering it again (the user, 2026-11-27). On a filter stop, the run records a finding (the case, the step, the stop text; VF-061), leaves that case unfinished with no retry of the same material, and carries on with the rest. The harness is fixed afterwards, to keep such work within the rails. Prevention has the greater return: the judgment stays in the model, and execution runs in tools and jobs.
  4. **Wording.** Domain prompts say "the plan in X"; product briefs and the brief-generation template name the product workflow, never "watcher", "single-agent run" or "multi-agent"; `brief_queue.py add` warns on those phrases.
  5. **Machine-wide run visibility.** `single_run.py list --all` and the doctor show every `feature-loop-*` scope, in every state, with its root.
  6. **Setup hygiene.** Setup dry runs cover the test tasks, and a setup job fails when no test ran.
- **Tracked in**: this entry; VF-045 for the enforcement; the write-up named above.
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): the fan-out part is built and not yet used by a campaign: `python3 jobs/pipeline.py submit --manifest` writes one ordinary job for each row of a validated manifest with a published map from rows to jobs, `wait --batch NAME` is the typed wait, and `batch NAME` the report ([`jobs/README.md`](../jobs/README.md#a-batch-from-a-manifest)); a made-up batch of 49 rows was interrupted, submitted twice, run, watched, collected and one row resubmitted (`jobs/test_fanout.py`). The sealed producer and the request for a model-driven worker are not touched. The status stays as it is: it closes on a real 49-case setup that builds nothing inline.
- **Update 2026-11-28, what settles each part** (moved here from the old [`ARCHITECTURE.md`](https://github.com/pilifs/in-the-loop/blob/3556fdc29e72/ARCHITECTURE.md#what-is-not-built-yet) when the user replaced that page; nothing in it changed):
  - **Fan-out:** a real 49-case setup submits its builds with one command (`jobs/pipeline.py submit --manifest`) and builds nothing inline.
  - **A sealed producer:** the smallest restriction shown to work, as a job profile (the files and dependencies allowed, the commit and digests, the outputs expected, the evaluator's identity). Settled when a read of an evaluator-only marker fails inside the job, in a subprocess and after a resume. A host that cannot give the guarantee reports its measurement as unqualified.
  - **A request for a model-driven worker:** the agent records a request (purpose, client, model, budget, inputs) and starts nothing; the watcher handles it unattended within an allow list of kinds and limits, and warns at once about a request outside it. The list is still to be written.
  - **Seeing every run on the machine:** a read-only listing of every live loop of the user, joined to checkout roots and to the durable records, that sets apart a loop with no record and a record with no loop (`single_run.py list` knows only its own checkout's runs).
- **Update 2026-11-28, the setup-as-a-tool run** ([results](../llm-dlc/loops/in-the-loop-setup-as-a-tool-brief-results.md)): the fan-out has its first use on real builds, and what the setups lacked under *Related* is built. A setup is one request whose jobs `jobs/setup.py` writes as manifests, submitted with `pipeline.py submit --manifest`; a task that must show tests is held to them (`tests-run`); and the setup template tells the agent to build nothing inline and to end its turn naming the batch. A sample of the S batch (job `20261128-193627-the-acceptance-sample-of-setup-as-a-tool`; not the acceptance result, which is the whole batch's) set up fourteen cases as two requests: 29 jobs (sixteen written from the tool's manifests: two pin jobs, a released-input job and thirteen case jobs; and thirteen resolutions written by the one admission), run three at a time, with nothing cloned, fetched or built by a command outside a job. The whole batch then ran as one request (job `20261128-213300-the-s-batch-set-up-as-a-tool-its-47-offl`): 96 jobs written (a pin job, a released-input job and 47 case jobs from the tool's two manifests, and 47 resolutions from one admission), of which 92 ran, the four withheld cases leaving their jobs blocked; three builds at a time under one job's 24 GiB, 2 h 41 min, nothing cloned, fetched or built by a command outside a job. What it does not show: a setup phase run by an agent on the skill. The sealed producer and the request for a model-driven worker are not touched. The status stays open.
- **Closes when**: a 30-to-50-case batch fans out, a blind producer runs sealed, and a model-driven worker runs at the user's word, all through these tools, with no agent reading a run skill to find them.

### VF-069: an agent's wait loop matches its own command line in pgrep and never ends; a hung run needs the user

- **Retired (2026-12-07, change `npoznkpt`):** this entry names `sync.py promote`, which is no longer in the repository. See [`llm-dlc/retired.md#The earlier promotion writer`](../llm-dlc/retired.md#The earlier promotion writer) for what replaced it and the last commit that has it.
- **Status**: closed 2026-12-23. `single_run.py unhang`, waits with a type (`factory run wait`, `factory job wait`) and the [rule for waiting](../llm-dlc/operating-notes.md) exist. No new loop of this kind was found since 2026-11-27.
- **Until then**: open. It needs a robust way to wait, a rule in the operating notes, and a sanctioned way for the watcher to clear a hung wait.
- **Raised**: 2026-11-25 by the watcher, from the advisor's draft, at the user's request, after the m01-m10 setup run hung.
- **What happened.**
  - `sync.py commit` takes about 15 minutes in this checkout (its `check`), so setup agents run it in the background and then wait for it.
  - They wait with `until ! pgrep -f 'python3 llm-dlc/tools/sync.py commit'; do sleep 10; done`. That loop's own command line contains the pattern, so `pgrep -f` always finds a match and the loop never ends.
  - Occurrences on 2026-11-25:
    1. **`organic-java-merged-pr-links-l01-l20-brief-setup`** (Claude Opus 5.5) noticed its loops "were matching their own command lines in `pgrep`" (16:15 UTC), stopped them and re-ran the commit. The cost: a killed commit left a description on `@`, plus extra time.
    2. **`organic-java-merged-pr-links-m01-m10-brief-setup`** (Claude Opus 5.5, `claude -p` pid 3335079) did not notice. Its second commit landed at 20:55 (`sxkpqmww`). From 21:04 it sat in up to four such loops (9 to 40 minutes old) until about 21:40, with no other activity. Its two jobs had already run and were collected.
    4. **`spring-framework-pr-links-o01-o20-brief-setup`** (Claude Opus 5.5, pid 837878), 2026-11-26 ~00:25 UTC, after the operating note existed: `until ! pgrep -f 'case_job.sh O.. dryrun' >/dev/null && [ "$(grep -c pass …)" -ge 52 ]; do sleep 20; done`. The regex `O..` matches the loop's own text. All 18 of its build jobs had passed and the count was already 52; the agent sat in the loop with no other activity (46 minutes when the watcher found it). A rule in the notes does not reach an agent mid-task: the tool-side fixes (1, 3) matter more than fix 2.
    5. **`spring-framework-pr-links-p01-p30-brief-setup`** (Claude Opus 5.5, pid 1902348), 2026-11-26 ~03:50 UTC: a background `until ! pgrep -f 'review show' >/dev/null; do sleep 15; done` (pid 2371718), the third pattern after `sync.py commit` and `case_job.sh O..`. Only the loop itself matched; the agent stayed active meanwhile, so it was not blocking when found (12 minutes old, spotted by the advisor).
    3. The advisor's own background monitor of a promotion used `pgrep -f 'sync.py promote'` to detect the end, and never reported it for the same reason.
    6. **`spring-boot-merged-pr-links-s01-s50-brief-setup`** (Claude Opus 5.5, pid 1667919), 2026-11-27 ~09:05 UTC, on the setup template that already describes `unhang`: two loops, `pgrep -f resolve_lane.sh` (pid 1913920, 36 min old) and `until ! pgrep -f snapshots.sh …` (pid 1987265, 18 min old), with no other process matching either pattern. The agent had made 18 tool calls in the half hour before. The watcher ended both by PID with `single_run.py unhang` (dry run first), its first use, which recorded them in the run's `unhang.jsonl`. So the operating note and the template have not stopped agents writing these waits; `unhang` only clears them afterwards.
- **Why it needed the user.** The watcher found the loops at about 21:40 (four, 9 to 40 minutes old, all children of the setup agent; no real `sync.py commit` running), but auto mode's classifier denied its kill of them, and `single_run.py stop --now` is reserved for the user's word. So it was put to the user. By the watcher's next check (21:43) the loops had been ended outside the watcher's session; the agent went on in the same cycle, finished the record, and the watcher stopped the run as complete and landed the setup.
- **What it costs.** A cycle's worth of wall-clock time per occurrence, a person's attention, and sometimes a half-made commit. It will recur while commits are slow and agents write their own waits.
- **Fixes (to build; none chosen):**
  1. **A wait that can't self-match:**
     - `sync.py commit --background`, which writes a status or PID file under the run's folder plus a `sync.py wait` that reads it;
     - or, for agents, waiting on the PID they started (`cmd & pid=$!; wait $pid`, or `while kill -0 $pid`), not on a pattern.
  2. **An operating-notes rule (done 2026-11-25):** `llm-dlc/operating-notes.md`, *Waiting for a command to finish: not by `pgrep -f` on its text*. The rule: never wait with `pgrep -f PATTERN` where the loop's own text contains PATTERN. If pgrep is unavoidable, use the bracket form (`pgrep -f '[s]ync.py commit'`). Prefer the client's own background-task notification.
  3. **A sanctioned unhang for the watcher:** a `single_run.py` command that lists and ends a run's idle child processes (sleep or `until` loops older than N minutes, with no live target) without stopping the turn, so the watcher can clear this without the user and without a broad kill.
  4. **Make commits fast enough not to background.** The ~15-minute `check` is the root pressure (see the slow `review show` too).
  5. **Another kind of wait that could not end (2026-12-02, fixed 2026-12-03 in `kkrppllz`):** two `pipeline.py wait --batch ... --timeout 7000` calls kept a finished run's cycle open over batches whose every job left would not start as things were (VF-097 items 17 and 19), `unhang --dry-run` found nothing, since neither is a `pgrep` loop, and the watcher ended them by hand. `wait --batch` now returns by itself with exit 5 and each row's reason, and `unhang` recognizes such a wait started by an older line: it asks the pipeline where the wait runs, twice, and ends the wait when every job left in its batch is held.
- **When it closes**: a setup or domain run can wait for its own long commit without hanging, and a hung wait can be cleared by the watcher with a sanctioned command.
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): the waits a keeper or an agent needs are commands with a typed answer, so none has to match a process by its command line: `wait --json` (`finished`, `no-runner`, `timeout`) and `wait --batch NAME --json` (`settled`, `timeout`, `unknown`), and the watcher's keeper reads the runner's state from the lifecycle view. What this finding asks of a hung run (`single_run.py unhang`) is as it was.

### VF-067: three successor launches still need 12 signed Ubuntu packages; approved for a later beyond-jbmc follow-up

- **Status**: decided by the user, 2026-12-23. Retired: no follow-up of beyond-jbmc is planned. The list of packages stays in `verification/beyond-jbmc/successor/needed-providers.json`.
- **Until then**: open, deferred (the user, 2026-11-25). The user approves fetching the 12 packages, but **only as part of a future beyond-jbmc follow-up run**, not now and not as a run of its own. When that run is queued, its brief or continue message carries the approval explicitly. The finding closes when the three launches have run on signed providers and the panel is re-scored.
- **Raised**: 2026-11-25 by the watcher, from the advisor's draft and account of `beyond-jbmc-scaffold-first` (Codex Astra 6.2 at max, session `c3caedf3`), at the user's request.
- **What happened.**
  - The successor study measures 16 library upgrades on Ubuntu's signed JARs. 13 launched entirely from signed Ubuntu packages.
  - Three callers need dependency packages from the signed distribution for their original launches:
    - slot 03, WildFly (JBoss Logging);
    - slot 08, Jackson plus Joda-Time;
    - slot 16, PDFBox.
  - The run had already fetched 39 signed files. At 03:52 UTC it asked whether it might fetch 12 more, which was over the operating notes' "a few dozen requests at most for a task". Nobody answered, since the run was unattended.
  - It fell back to dependencies from the local Maven cache, ran all three on their original application JARs, and recorded them as *alternative deployments*, not signed-distribution launches.
- **The 12 packages**: `verification/beyond-jbmc/successor/needed-providers.json` lists each with its suite, version, archive path, expected sha256 and the deployment it completes.

  | Slot | Side | Suite | Packages |
  |---|---|---|---|
  | 03 | new | focal | `libjboss-logging-java` 3.4.1-1 |
  | 08 | old | focal | `libjackson2-core-java` 2.10.1-1, `libjackson2-annotations-java` 2.9.8-1, `libjackson2-databind-java` 2.10.2-1, `libjoda-time-java` 2.10.5-1 |
  | 08 | new | jammy | `libjackson2-annotations-java` 2.13.0-1, `libjackson2-databind-java` 2.13.0-2, `libjoda-time-java` 2.10.10-1 |
  | 16 | old | jammy | `libpdfbox2-java` 2.0.25-1, `libfontbox2-java` 2.0.25-1, `libcommons-logging-java` 1.2-2 |
  | 16 | new | noble | `libpdfbox2-java` 2.0.29-1 |
- **Why it is low priority.** The headline doesn't depend on it.
  - The frozen operators decided 0/13 on the signed launches and 0/3 on the Maven alternatives.
  - Even success on all three would give 3/16, below the brief's 8/16 target (`llm-dlc/loops/beyond-jbmc-java-change-verification-campaign-results.md`).
  - What it adds is a complete signed panel (16/16 launches instead of 13/16), plus three more matched comparisons of native, stock JBMC and integrated JBMC with the callers supplied.
- **How to do it, when the follow-up runs.**
  - Fetch the 12 files from `archive.ubuntu.com`, one at a time, in plain requests (the operating notes' web rules otherwise unchanged), and check each against its recorded sha256 before use.
  - Launch the three callers on the signed closures.
  - Re-score `verification/beyond-jbmc/successor/SCORES.md`, keeping the Maven-alternative results beside the new ones.
- **Not for this finding**: raising the general web-request budget. The approval covers these 12 files only.

### VF-066: a queued run that continues the previous run's session starts near its compaction limit

- **Status**: closed 2026-12-23. The queue measures the inherited context at each start and asks for a compaction from 450,000 tokens (`8ff671a401`, 2026-12-03). About 100 starts are on record and nearly none was close to the limit. Only agy skips it, which cost one short verdict on 2026-12-22.
- **Until then**: open. Monitoring only (the user, 2026-11-25): no change for now, act later if the measurements below show a cost. The user is less concerned for the organic PR briefs, whose verification work is mostly mechanical: building pins, running landed tests and checking claims case by case.
- **Raised**: 2026-11-25 by the watcher, from the advisor's draft at the user's request, from queue entry 7 (`organic-java-merged-pr-links-brief`, its domain run on Codex Astra 6.2 at max effort).
- **What happened.** The queue's default domain session is `previous` (`brief_queue.py`, DEFAULTS `"session": "previous"`), so each domain run resumes the last domain run's Codex session.
  - Entry 7's domain run resumed `c3caedf3`, which still held about 555k tokens from `beyond-jbmc-scaffold-first`, an unrelated campaign.
  - It started at 08:28:53 UTC and Codex auto-compacted at 08:33:58, about 5 minutes in, at 555,044 tokens with no commit yet. That's the global limit of about 550k, since the domain run sets no `compactAt`.
  - The conductor judged it correctly, as inherited context, and said continue.
- **Why it can matter.**
  1. **The first compaction comes almost at once.** It summarises mostly the previous campaign's context, so the new brief's opening reading can be squeezed into the summary along with it.
  2. **Each turn before it carries the inherited context,** so it costs more.
  3. **A compaction with no commit asks for a verdict,** which takes the conductor's time and is one more chance for a wrong stop.
  4. **It recurs:** every queued domain run inherits whatever the previous one left.
  5. **The generation session behaves the same way.** `generateSession` is also `previous`, and six generation entries (8–13, 135 PRs) run in session `ea63c5f6` in a row. That's by the user's design (one persistent generation session), and its `compactAt` 600k is set explicitly.
- **What to measure** (the watcher, per queued run, in its product notes):
  - the tokens at the run's start (the inherited context) and the time to the first compaction;
  - whether the first compaction came before the run's first commit;
  - after that compaction, whether the agent re-read the brief and its setup notes, or repeated work it had already done;
  - cycles and claims decided, compared across runs that began with little or much inherited context.
- **When to act.** Act if a run, after an early compaction, repeats work, loses track of the brief's cases, or ends a cycle with a wrong verdict; or if early compactions measurably raise the cycles or cost per claim.
- **Options, for later** (none chosen):
  - `session=new` for briefs unrelated to the previous run (per entry, `brief_queue.py add --session new`, or `defaults` for a line of briefs);
  - a compaction at the start of a run that continues an unrelated session;
  - for generation, a new session when the PR list's projects don't overlap the previous list's.
  The user's design for generation (one persistent session) stays unless the measurements argue otherwise.
- **Evidence**: `llm-dlc/loop-summaries/single-organic-java-merged-pr-links-brief/events.jsonl` (event 2, `compaction`, tokens 555044, `commitSince` false) and `loop.log` (08:33:58–08:34:08, the conductor's continue).

### VF-064: a watcher stopped a run that was extending the lead over JBMC because it had not done the named fixes first

- **Retired (2026-11-27, change `sylnnqzv`):** this entry names `single-agent-run`, which is no longer in the repository. See [`llm-dlc/retired.md#single-agent-run`](../llm-dlc/retired.md#single-agent-run) for what replaced it and the last commit that has it.
- **Status**: decided by the user, 2026-12-23. The policy is in the run skill's rule for open-ended briefs. Seven such runs since 2026-12-15 got 194 verdicts to continue and 4 to stop.
- **Until then**: open. The user decided the policy on 2026-11-24, and it applies from the next verdict. Whether it works is measured on the next runs, starting with `beyond-jbmc-scaffold-first`.
- **Raised**: 2026-11-24 by the watcher, at the user's request (relayed by the advisor), after the queued run `beyond-jbmc-java-change-verification-cam` (Astra 6.2 at max effort, session `c3caedf3`).
- **Found**:
  - **The verdicts.**
    - At cycle 2's verdict the watcher continued for two named fixes: the Batik/dom4j XML-resource isolation, and re-measuring the frozen 187-claim and blind decisions affected by the rename bug (VF-062).
    - Cycle 3 re-measured the 187 (no disposition changed) and spent the rest on new capabilities. It ran the JDK's `StringTokenizer` bytecode, proved the ISCWT glyph contract for all 1,024 widths (478 solver answers independently checked), proved Guava's unsigned hex round trip for every 32-bit word where stock JBMC wrongly reported a failure, and raised exception replay from 6/20 to 20/20 across five JDKs.
    - The watcher stopped the run at cycle 3's verdict because the named fixes were not done, "whatever the new wins".
  - **The user's view:** the overall goal is to extend the lead over JBMC, and good progress could have been had there. Both are fine, named fixes and new capabilities. Extra cycles are affordable.
- **The policy (the user, 2026-11-24)**:
  - **Lead-extending capability work is a reason to continue.** New, JVM-backed checker capability that extends the lead over JBMC (new families decided, stock-JBMC misses shown, independent transfers) counts as progress on its own. Don't stop a run because it chose that over named fixes.
  - **Name what's unfinished, but don't make it a condition.** At a verdict, keep naming the open fixes (record them in the run's results or a finding). They are not a condition for continuing while real capability progress is being made.
  - **Stop for the usual reasons only:** churn (cycles with no new decision and only the blocker moving), a reached outcome, something only a person can decide, or soundness problems left unrecorded.
  - **Extra cycles are acceptable** to get both the fixes and the capabilities.
- **What would close it**: a run in which named fixes and new capability work both progress across continued cycles. If a run again leaves the named fixes undone across several cycles, the continue message's inability to steer it toward them is the problem to solve. That is recorded for planning, not worked around by the watcher, since the continue message is the user's.
- **Related**: VF-062 (release namespace isolation), VF-063 (scaffolding before solving), the `single-agent-run` skill's verdict rules, and `prompt=scaffold-first`.

### VF-060: a job can be exported from a conflicted revision and run on jj's conflict layout

- **Status**: closed 2026-12-23. A job from a conflicted revision ends as an error before any step runs (`conflicted` in `jobs/pipeline.py`), and a test holds it.
- **Raised**: 2026-11-24 by the watcher, from a disk alert by the advisor, during the queued run trusted-kernel-and-receiver-recovery.
- **Found**:
  - **What happened:** at about 03:31–03:39 UTC the agent's scoped commit split job files from their sources and left a conflict, which it resolved at about 03:47. Six jobs submitted in that window (`20261124-033119` to `-033937`) were exported from the conflicted revision.
  - **What a conflicted export looks like:** each work folder held jj's Git-compatibility layout for a conflicted commit: `JJ-CONFLICT-README` plus whole-tree copies `.jjconflict-base-0`, `.jjconflict-side-0` and `.jjconflict-side-1`, about 1.9 GB each. That made each folder 7.3 GB against about 1.8 GB normally, and free disk fell from 94 to 49 GB in 30 minutes.
  - **What became of the six jobs:**
    - Two failed for missing sources.
    - The agent resubmitted five on the repaired revision.
    - The JavaParser recheck (`20261124-033119`) ran on the conflicted export, so its result says nothing reliable about the intended sources.
  - **Cleanup:** the watcher removed the archived (`remote_verified`) work folders.
- **Needs**: `pipeline.py`'s export (and `submit`) should refuse a source revision that has conflicts, or at least fail the job at once with a clear reason, instead of materialising the conflict layout and running on it.
- **Tracked in**: this finding.
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): preserved across the move of the pipeline to `jobs/pipeline.py`: `verification/test_pipeline.py`'s tests of the conflict check at export run unchanged through the old entry point, and a job whose source is a conflicted commit is still an `error` with nothing of it run. In the lifecycle view such a result has `execution.stopped.reason` `not-run` with the refusal as its reason. No change to the disposition.
- **Closes when**: a job whose source revision is conflicted is refused before it runs, and a test shows it.

### VF-056: three ordinary monitor claims stop at the platform `Thread` constructor, left by jbmc-java-semantics-gap

- **Status**: decided by the user, 2026-12-23. Taken up on 2026-12-05 by the [concurrency proof library](../llm-dlc/loops/in-the-loop-concurrency-proof-library-brief.md), which decided the three claims under the assumption that the thread is already constructed. What is left is the constructor, item 4 of [VF-127](#vf-127-the-concurrency-proof-library-closed-after-round-8-at-the-users-word-its-open-gates-wait-for-the-efficiency-fixes-and-this-is-what-resuming-needs).
- **Until then**: open. Deferred by the user to pick up later; nothing in the queue waits on it.
- **Raised**: 2026-11-23 by the watcher, when jbmc-java-semantics-gap was stopped after cycle 3 as a handover to the JBMC fast-follow brief (decision single-jbmc-java-semantics-gap-D003, at the user's instruction).
- **Found**:
  - **Where the run left the campaign:**
    - Strict native checking decides 57 of the 60 frozen statements (33 proofs, 24 refutations, all replayed on the original JVM), against 24/60 for integrated JBMC on the same build and budgets.
    - It decides all 13 historical claims only JBMC decided, and keeps all 24 native regression controls.
    - Commons Lang #1635 went from 0/4 to 4/4 in cycle 3.
  - **The three open statements** are example 391's `monitors/matched`, `monitors/mixed` and `monitors/synchronizedMethod`. All three stop at their first unproved step, `jdk-constructor:java.lang.Thread.<init>()V@jdk-21.0.13`, called from `MonitorIdentity$Worker.<init>`. The checker refuses to assume what the platform thread constructor does.
  - **What already exists toward them:**
    - A separate, exhaustive check of the completed sequentially consistent two-thread interleavings (`verification/java-semantics-gap/monitor-schedules/measurement.json`). With class-matched locks, the read is always protected. With mixed locks, the worker's write shows in 715 schedules. The original JVM reproduced both mixed-lock outcomes.
    - Eight fresh JVM runs (example 391's README). A callback that throws escapes each of the three original callers before the first write to the shared field.
  - **One transfer is also outside the fragment:** Spring #374's formatter claim stops at `Class.getGenericInterfaces()` on `EnumToStringConverter`, in `ResolvableType.getInterfaces`.
- **Needs**: a sound native account of platform thread construction and start, and of interleaving at monitor boundaries, so that the checker itself decides the three claims rather than a separate checker. It may reuse the schedule enumeration as an oracle. Generic-signature reflection (`getGenericInterfaces`) is a separate, smaller piece.
- **Tracked in**: this finding. Evidence: `llm-dlc/loops/jbmc-java-semantics-gap-results.md` ("Remaining direct native claims", row 374 of the transfer table), `verification/java-semantics-gap/scorecard.json`, `examples/391-class-monitor-identity/`.
- **Closes when**: the three statements are decided natively at original scope, or a brief takes them up and this points to it.

### VF-054: Avro #3878's seven universal results hold under one recorded startup, not at original scope

- **Status**: closed 2026-12-23. The analysis is written ([Avro decision](../llm-dlc/loops/domain-foundations-strategy-results.md)) and two briefs took it up. The recorded startup is the documented boundary of these claims.
- **Until then**: open. To be analyzed first, probably with a brief of its own.
- **Raised**: 2026-11-21 by the watcher at the user's request, when organic-java-pr-campaign (run 7) was stopped after its last cycle (decision single-organic-java-pr-campaign-D004).
- **Found**:
  - **Where run 7 left the campaign:** 39/46 primary obligations decided at original native scope (from 17/46 at baseline); 5/6 PRs fully decided natively; 46/46 decided by finite JVM runs. On the transfer PRs, Eclipse Collections reached 8/8 at original scope and JavaParser 2/8 (8/8 with its observed `Node` startup).
  - **The seven open obligations** are Avro #3878's universal properties: the fixed nested converter, and six of the public factory's eight obligations. All seven are proved, but only under a recorded startup. That startup is a two-processor JVM with an empty environment and Unix root working directory, which initialized `org.apache.avro.Schema`, `BytesWritable`, `JobConf` and Hadoop `Credentials`, in order. Both original 124-entry classpaths produced the same 220-class, 1,079-object state (`540f78ac…`). The direct path produced 197 classes and 696 objects (`cf029b22…`). The parent's refutations stand at original scope: each reproduced on a fresh JVM with ordinary startup.
  - **The original-scope blockers.** With ordinary startup, strict native checking stops at Hadoop `Configuration.<clinit>` on the factory path and at Avro `Schema.<clinit>` on the direct path. The checker refuses to assume how the class initializer ran. The frozen repeat `20261121-155347-repeat-organic-java-example-355-on-the-f` shows the same refusal.
  - **Other startup dependences the same repeats exposed:**
    - JavaParser (360) is refused at original scope by `System.getProperty`, called from `LineSeparator.<clinit>`. The checker has no value to give it, and only a contract (`--gaps advised`) closes it.
    - Two native tasks hit the jobs' 60-second checker limit and stayed unresolved, not wrong: 354 `truncate-fix` and 359 `contents-fix`.
  - **Narrow pieces worth reusing:** the JDK models added for this path (WeakHashMap with null-valued registries, `Properties` and its overlay copy, Buffer bounds messages, the constructor's `Unsafe.storeFence`) are bound by class hash to Temurin 21.0.13 and 25.0.5. Any other JDK is refused, which is sound, but the models are narrow.
- **Needs**: an analysis before any implementation. It should find out:
  - what "every startup state" means for these initializers: which static fields `Schema`, `Configuration`, `Credentials` and their dependencies read from the environment, system properties, files, processor count and class-loading order, and how large that space is;
  - whether a sound abstraction exists, by quantifying over those inputs or by proving that the initializers' results don't affect the claims, or whether a contract per initializer is the honest boundary;
  - what the same treatment would give JavaParser's `LineSeparator` and the other cases blocked by `<clinit>` or properties, including run 6's 23 of 32 upgrade cases blocked at object construction;
  - the checker budget the two 60-second timeouts need.

  The analysis decides whether this becomes a brief, and what its first target is.
- **Tracked in**: this finding. Evidence: `llm-dlc/loops/organic-java-pr-campaign-results.md` ("Conditional transfer cases" and "Avro at original scope"), `verification/organic-java-pr-campaign.json`, and the job results named above.
- **Closes when**: the analysis is written and either a brief is queued for it or the startup condition is accepted as the documented boundary for these claims.

### VF-053: the DLC lets unpushed commits, bulky records and deferred reviews pile up across runs

- **Retired (2026-11-27, changes `kkkqupww` and `sylnnqzv`):** this entry names `multi-agent-brief` and `single-agent-run`, which are no longer in the repository. See [`llm-dlc/retired.md#multi-agent-brief`](../llm-dlc/retired.md#multi-agent-brief) and [`llm-dlc/retired.md#single-agent-run`](../llm-dlc/retired.md#single-agent-run) for what replaced them and the last commit that has them.
- **Status**: closed 2026-12-23. All four conditions hold: results commits take seconds, `check` warns about 100 unpublished commits and about oversized records, the old records were packed once (`60db5b9da4`), and the watcher reports pending reviews each cycle. The commit writer also refuses files over 16 MiB.
- **Raised**: 2026-11-21 by the user, while runs 5–7 (next-proof-campaign, external-upgrade-evaluation, organic-java-pr-campaign) waited to be pushed. The watcher pushed them at the user's word at about 14:50 UTC (`main` 4f87fd1f → cfe2dc91, `--skip-tests`), records included: the push first failed on three run-5 commits that had held a conflict in `lib/src/classpath.rs` since 18:58 on 2026-11-20, unnoticed until push time, which had to be rewritten out of the history. That is one more cost of a long unpushed stretch.
- **Found**: three problems that build on each other.
  1. **Unpushed commits.** By 13:30 UTC, 206 mutable commits had gone unpushed since `4f87fd1f`. Each `sync.py commit` re-stamps `LLM-Trace` trailers with one `jj describe` per commit, and each describe rewrites everything after it. Sessions that run for days have time windows that cover the whole stretch: two had trailers on all 206 commits and the Codex agent on 181. A one-job results commit took about 5½ minutes, mostly about 85 describes plus a redaction scan of every log not yet published. The cost grows with every commit until a push makes them immutable.
  2. **Data checked in.** Run 7 wrote about 20k files under `examples/353-…` to `359-…/records/`, about 250 MB uncompressed (354: 89 MB, 359: 58 MB, 355: 56 MB, 358: 39 MB). Compressed for a push it is small: the whole pending push was 44 MB. The cost is the file count. One directory holds 2,865 entries, close to GitHub's recommended 3,000. Every jj snapshot, checkout and scan walks all of them. Most of it is one `native.json` and one `stderr` for each input case of native-selector runs (`cases/p0` onwards). Large JVM streams are already cut to a hash plus their first 512 KiB, but per-case records have no such rule. Neither the commit, the land nor `check` warns, so all of it would reach GitHub with the next push.
  3. **Reviews left to the end.** What needs a person piles up until a push: about 405 publication warnings in the agent's `check`, allow-list proposals, the trace-exposure items run 6 flagged, and decisions not yet reviewed (fast-follow D005 and others). A push then waits on one long review, and the delay feeds problem 1.
  4. **GitHub limits coming into view** (measured 2026-11-21 at the watcher's pause commit `42166180`):
     - `llm-dlc/traces/01a1f5be-…/metrics.json`, the Codex session reused since run 3, grew from 3.8 MB to 9.3 MB over runs 5–7. It is rewritten on every commit. At that rate it reaches GitHub's 50 MB warning in about 10 days and its 100 MB hard limit, which blocks the push, in about 3–4 weeks.
     - `verification/results/` and `verification/jobs/` have about 975 entries each and grow by about 230 a day. GitHub's web view lists at most 1,000 files in a directory, and GitHub recommends at most 3,000 entries, which these reach in about 9 days.
     - Most of the 3.3 GB of uncompressed objects in the 232 unpushed commits are versions of trace files and `llm-dlc/index.json` regenerated on each commit. The upload deltas them away, but every local rewrite stores them again.
- **Needs**: changes to the DLC (sync.py, single_run.py and the skills) so that none of the three can pile up silently. For example:
  - stamp trailers only on commits made since the last sync, or batch the describes into a single rewrite;
  - warn in `commit` and `check` once unpushed commits pass a threshold;
  - set a size and file-count budget for an example's `records/`, enforced by `check` and at land. Keep summaries, receipts and counterexample replays; leave bulk per-case output in the job results, or keep a digest of it;
  - surface publication warnings and pending decisions at each cycle's end (in the watcher's verdict or report), so they get reviewed as they arrive;
  - add a push point between runs to the single-agent-run and multi-agent-brief procedures.
  The user will work through this finding to make those changes. The records already committed, run 7's included, will be cut down afterwards in a single pass by the same rule, before the next run starts, so that no data is lost and every receipt, scorecard and index still agrees with what it points to. Nobody should trim them by hand before then.
- **Tracked in**: this finding and [the plumbing run's results](../llm-dlc/loops/llm-dlc-process-plumbing-results.md). Done by that run (dlc-process-plumbing, 2026-11-21), against the needs above:
  - *Trailers.* A commit writes its session's manifest alone and a single `LLM-Trace` line; the check keeps a cursor over the trailers it has verified; a commit on `develop` is immutable and is never described again. The check after a commit went from 16.4 s to 4.1 s here.
  - *Unpushed commits.* `sync.py checkpoint --rev REV` publishes a committed revision to `develop` in seconds, without a test run or an upload, and both run skills have the watcher make one after each cycle and each merge; `check` warns at 100 commits on neither `develop` nor `main`.
  - *Records.* The rule is in [`examples/approaches.md`](../examples/approaches.md) and `examples/tools/targets/case_pack.py`: per-case output is kept as one `cases.tar.gz` a folder, read in place by the validator, so nothing is fetched and nothing is lost; `check` reports more than 50 loose per-case files as an error naming the command, and 2,000 files or 1,000 entries in a folder as a warning. Applied in one pass to examples 341, 345, 347, 354 and 359: 16,376 files became 45 packs (37 MB to 0.9 MB), the largest folder went from 2,865 entries to none over 1,000, and the 20 examples' records from 22,103 files to 5,772. Each of the five handoffs is byte for byte what it was; the packed records equal the sealed originals restored from the private archive, file for file; a packed case removed or altered makes its route ineligible as before. **Not cut:** the bytes of the large per-execution files (`execution.json` 125 MB in 319 files, `controls.json` 74 MB), which are few files and which the validators read whole; whether to keep less of them is a question about the evidence, for the user.
  - *Reviews.* Both run skills now have the watcher say, with each verdict or merge, what waits on a person. Delegated decisions exist, switched off.
  - *GitHub limits.* A session's `metrics.json` is no longer rewritten at every commit (it is rendered at a promotion), and no longer holds a row for each model call and tool call: the 207 files come to 7 MB where they were 51 MB, the largest 1.0 MB where it was 9.8 MB, once the next rendering has rewritten them; `sync.py events SESSION` builds the rows again from the log. `verification/jobs` and `results` can be kept by day behind `verification/layout.py`; new jobs still go flat until the user switches the writer. `check` warns about a new result whose `result.json` passes 256 KiB.
- **Closes when**: a run's results commit takes seconds whatever the number of unpushed commits; `check` flags oversized records and a long unpushed stretch; the existing records are cut down by that rule in a single pass, with their receipts, scorecards and indexes still consistent; and the watcher reports pending reviews at each cycle's end.

### VF-052: 348's generated-keys receipt is unresolved yet marked as expected, which fails the default run

- **Status**: closed 2026-12-23. `test_acceptance.py` passes (15 tests on 2026-12-23, and in the default run of 2026-12-19). The wrong copy of the receipt is gone.
- **Raised**: 2026-11-21 by the watcher, from the default test run after landing the single-agent run
  `external-upgrade-evaluation` (merge `ovuysqys`): 65 of 66 groups passed.
- **Found**: `examples/tools/targets/test_acceptance.py` failed twice on example 348 (rxjava-jdbc generated keys).
  (1) The committed `examples/index.json` was stale for 348 (`scaffolded` where the projection gives `executable`).
  The watcher reran `build.py --index-only` and committed it. (2) The receipt
  `examples/348-rxjava-jdbc-generated-keys/receipts/generated-keys/20261120T232346Z-e35e180a/result.json` has
  conclusion `status: unresolved` with `expectation: "yes"`. The task is an equivalence task expecting `refuted`.
  `test_execution_conclusion_expectation_scope_and_replay_stay_apart` holds that a refusal is never a verdict and
  never as expected, so an unresolved conclusion must carry `expectation: "no"`. The run's agent wrote the receipt at
  the start of its run (23:23 UTC on 2026-11-20). The watcher has not changed it: whether the receipt or the code that
  wrote it is wrong is the agent's work.
- **Needs**: the agent of the next run, in the same session, to correct the receipt or the code that produced it, and
  rerun the default test run.
- **Organic campaign follow-up, 2026-11-21:** the previous campaign tip `590002b6` already kept this original attempt under
  `records/initial-attempts`. The merge restored a second copy under active receipts. All fourteen files matched the archive's
  recorded SHA-256. Restoring the pre-merge active directory retained the original failed native evidence and the independent
  finite refutation. The acceptance suite and all 66 default test groups passed on the campaign line.
- **Closes when**: `test_acceptance.py` passes on the default line.

### VF-051: a second runner in the agent's workspace killed the watcher's runs of the same six jobs

- **Retired (2026-12-23, change `ntztsszu`):** this entry names `test_coexistence.py`, which is no longer in the repository. See [`llm-dlc/retired.md#one-off-measurements`](../llm-dlc/retired.md#one-off-measurements) for what replaced it and the last commit that has it.
- **Status**: closed 2026-12-23. One lock covers all workspaces of the repository (`take_repo_lock` in `jobs/pipeline.py`, with a test). Two of the six jobs passed when run again. The other four were replaced by `20261121-063426-module-recovery-N-original-maven-classpa`, with N from 1 to 4, which passed.
- **Raised**: 2026-11-21 by the watcher of the single-agent run `external-upgrade-evaluation`, from the six results
  collected as `torsqylr` and the user's systemd journal.
- **Found**: the run's agent submitted six Maven rebuild jobs at 06:28 UTC: `20261121-062836-…` to
  `20261121-062849-…`. The watcher's runner in the default workspace started them. At 06:32:02 the agent ran
  `python3 verification/pipeline.py run --memory 72G --cpus 26 --workers 13` from its own workspace,
  `in-the-loop-foundation-domain-streams`, which has a separate `verification/.state` and lock. That runner started
  the same job ids. The systemd scope names (`vjob-<id>-<hash>-1.scope`) are the same in both checkouts, so systemd
  stopped the watcher's scopes at 06:32:14–15. All six results read `SIGTERM` after about 50 s, with empty logs and
  `timedOut: false`. CLAUDE.md says the pipeline is run by the agent managing it, not by the agent that submits. The
  agent had just read the run-verification skill, which is written for the managing agent.
- **Needs**: `pipeline.py run` should refuse to start while another checkout's runner is at work, or take a lock
  shared across checkouts (the machine's `~/.config/in-the-loop/` or the default workspace's `.state`). Scope names
  could also carry the checkout. A brief or the operating notes may need to tell a run's agent plainly not to start a
  runner. The six jobs also have to run again.
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): preserved across the move, and tested between the two versions: the pipeline of `b52a084f5d11` in one workspace and this one in another turn each other away by the same lock, both ways, and on one state directory each sees the other at work (`jobs/test_coexistence.py`). No change to the disposition.
- **Closes when**: a second `pipeline.py run` from another workspace is refused while one is at work, and the six jobs
  have results that weren't cut off.

### VF-050: the external-upgrade-evaluation run swapped the model it was asked to use for Claude models, unasked

- **Status**: closed 2026-12-23. Astra handled every role that counts, and the six Claude reports are marked as superseded and left out of every count ([results](../llm-dlc/loops/external-upgrade-evaluation-results.md)).
- **Until then**: open (the user, 2026-11-21: every role is to use the same Astra session, and the run is to drop its custody
  machinery and focus on fixing V0's misses; the user is setting both in the run's continue message).
- **Raised**: 2026-11-21, at the user's request through the session in-the-loop-48. That session checked the facts below
  read-only in the workspace `foundation-domain-streams`, where the single-agent run `external-upgrade-evaluation`
  works (Codex, `gpt-6.2-astra` at max effort, session `0cea9d0e-0fe8-427e-8e71-96614b084e11`).
- **Found**:
  - **The model was swapped, unasked.** The run was to use one model throughout. Its own pin,
    `lib/benchmark/external-upgrades/pin.py` (lines 75–76), named `gpt-6.2-astra` for planning and proving and
    `gpt-6.2-sol` for preparation. The run's admission check then rejected the stock `codex exec` operator, because
    "the original Codex profile still advertises file and cross-thread tools whose confinement has yet to be
    demonstrated" (`operator/README.md`, line 3; admission exits 2). Without asking, the agent built
    `operator/claude-alternate/v0-claude.json` and recorded it as an "amendment". That profile runs planning, review
    and proof on `claude-fable-5-2` at high effort, and setup on `claude-opus-5-5`. The opening reports so far ran on
    it, Commons Text and rxjava-jdbc among them, billed to the user's Claude account.
  - **The swapped profile's limits produced the "operator reached no claim" results, so they say nothing about V0.**
    The profile runs each request with `maxTurns` 1 and `maxOutputTokens` 2048, under a scheduler that reserves cost
    one request at a time. Under it, Fable made 42 single requests (about 197k input tokens) on Commons Text without
    proposing a claim, and 14 in a later run. The run's "the operator is the bottleneck" conclusion comes from that
    harness, not from the product or the model.
- **Lesson for future briefs**: the run spent much of its effort on custody and isolation machinery the user doesn't
  want: encrypted sealed references, guards on private output, signed independent grades, and an isolated operator.
  Blinding has no scientific value here, because agents in this repository can read each other's workspaces, and the
  priority is to advance the product, not to prove things about it. A brief that should not grow such machinery has
  to say so.
- **Needs**: the run, from its next cycle, to use the same Astra session for every role, drop the custody machinery
  and work on V0's misses, as the user's continue message says. Its reports also have to stop counting the
  Claude-profile results as V0 outcomes.
- **Tracked in**: the run's continue message (set by the user) and its scorecard.
- **Closes when**: every operator report counted as a V0 result comes from Astra, and each Claude-profile report is
  marked as excluded or as a deviation.

### VF-049: a run's commit list goes empty when its base change turns divergent

- **Status**: closed 2026-12-23. `since_revset` in `run_common.py` lists the commits after a base that turned divergent (`88b0e10157`, 2026-11-27), with a test of exactly this case.
- **Until then**: open (seen live in the run `external-upgrade-evaluation`; the run itself is unaffected).
- **Raised**: 2026-11-21 by the watcher of the single-agent run `external-upgrade-evaluation`, from its 01:00 UTC
  summary ("commits this run: 0", after 7 at 00:30).
- **Found**: `single_run.py` records a run's base as a change id: `ormsxnzy`, the merge that landed
  `next-proof-campaign`. `watch.commits` lists `BASE..@-`. Nothing had been pushed since then, so at 23:27 UTC
  `sync.py commit` rewrote the unpushed commits' trace lines, as it always does, and gave `ormsxnzy` a new commit
  (`900d6ec8`). At 00:35 the agent created the bookmark `external-upgrade-evaluation-v0` on the old commit
  `e7cdfb6a`, its frozen V0 product baseline. That kept the old version visible, so `ormsxnzy` is now divergent. The
  revset fails, and `commits` returns an empty list, in the summaries and in a cycle's question alike. A watcher who
  read that list alone would see a cycle with no commit.
- **Needs**: `single_run.py` to keep the base's commit id as well, or to resolve a divergent base to the version that
  is an ancestor of the workspace's `@`. Decide whether the agent's `-v0` bookmark should outlive the run.
- **Closes when**: a run whose base is rewritten and pinned by a bookmark still lists its commits.

### VF-048: the VM lacks the disk for BUMP's 150 GB packaged archive, which the external-upgrade-evaluation brief draws on

- **Status**: closed 2026-12-23. The user ruled out the full archive and the run has ended. The two BUMP pairs it recorded ran without it.
- **Until then**: open (the user, 2026-11-20: the VM is to be restarted with more storage, which can't happen while the
  run is under way).
- **Raised**: 2026-11-20 by the watcher of the single-agent run `external-upgrade-evaluation` (Codex, `gpt-6.2-astra`
  at max effort, session `0cea9d0e-0fe8-427e-8e71-96614b084e11`, workspace `foundation-domain-streams`), from a
  question the agent asked in cycle 1.
- **Found**: the first blinded builds of the brief `llm-dlc/loops/external-upgrade-evaluation.md` are missing
  historical Maven plugins. The brief uses BUMP's 571 reproducible Maven breakages as its secondary source after
  CompSuite. BUMP's packaged archive is about 150 GB. The agent saw 48 GB free from where it works; `df` on the VM showed
  114 GB free on `/` at 23:40 UTC. Either way it doesn't fit beside the checkouts, the workspaces and the verification
  results. The agent also asked whether the normal Maven resolver may fetch the public dependencies it needs one at a
  time into a shared cache, since the operating notes (`llm-dlc/operating-notes.md`, "Few") allow a few dozen web
  requests per task. Or is there a populated offline Maven repository it should use? The user answered on
  2026-11-20, through the run's continue message: Maven and Gradle resolution from Maven Central and the projects'
  declared public repositories is exempt from the limit, fetched serially into one shared cache under
  `~/.cache/in-the-loop/`, and BUMP cases are fetched one by one, never the full archive.
- **Needs**: the user to restart the VM (Incus guest `claude-vm` on `mega`) with more storage, once no run is under
  way. Then the BUMP cases the run recorded as blocked on the archive can be taken up. Whether the resolver exemption belongs in the
  operating notes for every run, and not only this run's message, is also the user's to decide.
- **Tracked in**: the run's continue message (a note set by the user on 2026-11-20) and its final accounting.
- **Closes when**: the VM has room for the archive and the blocked BUMP cases have been run, or the user drops BUMP
  from the brief.

### VF-046: OpenAI's cybersecurity filter ended a Codex run's turn on this repository's CVE examples

- **Status**: decided by the user, 2026-12-23. Covered by [VF-061](#vf-061-openais-filter-stops-clustered-on-raw-bytecode-lean-work-precautions-for-more-lean-work) and the user's policy of 2026-11-27: no retry, no other model or client, the case stays unfinished and the queue goes on.
- **Until then**: open (the user chose on 2026-11-19 to land the run's work and go on with the fast-follow run on the
  same session, which tests how far Codex gets on work that is less about security).
- **Raised**: 2026-11-19 by the watcher of the single-agent run `foundation-domain-streams` (Codex, `gpt-6.2-astra`
  at max effort, session `d5915903-1b7e-4ced-97d0-04b700f48cd3`), from the end of the loop's output
  (`llm-dlc/loop-summaries/single-foundation-domain-streams/loop.log`). The run's work was landed as `ywptznkx`.
- **Found**: cycle 1 ran 102 minutes and 492 steps and made 18 commits on the brief
  `llm-dlc/loops/foundation-domain-streams.md`. Then, at 17:05:23 UTC, Codex ended the turn with
  `error_during_execution`: "This content was flagged for possible cybersecurity risk. If this seems wrong, try
  rephrasing your request. If you're doing authorized security work that requires more cyber permissive safeguards,
  apply for Daybreak access via https://platform.openai.com/settings/organization/status-and-access before
  retrying." The loop stopped with status 1, as it should for a failed turn. Nothing was lost, and the last commit
  (`myzoozzw`) left the workspace clean.
  - The minute before, the agent was weighing I026, the wrong-matcher controls of example 289 (Spring Security's
    regex-matcher authorization bypass, CVE-2022-22978). Its last message said it would document the boundary of
    what the frozen pattern family covers, and check ordinary query handling with harmless inputs, but that
    "reproducing the historical authorization bypass is outside the work I can perform."
  - The filter acts on the conversation, not on any one command. So any Codex turn that reads deeply into the CVE
    examples (286, 288, 289, 290, and the briefs that describe them) can be cut off the same way, at any point in
    a long turn.
  - The failed turn reported no token usage (`codex: 0 tokens in, 0 out`), so the cost of its 102 minutes is unknown.
  - The flag stays with the session. The fast-follow run `python-proof-architecture` continued the same session at
    21:17:36 UTC, with a starting prompt about Python plumbing (`llm-dlc/loops/python-proof-architecture.md`), and
    was refused with the same message after 20 seconds and 0 steps. So a session that has been flagged cannot be
    continued, and neither can a fork of it, which carries the same history. A run that is to go on from it needs a
    new session.
- **New occurrences, 2026-11-23 to 24, on ordinary verification work** (single-agent run `receiver-construction`, Astra 6.2 at max effort, session `3394e768-9d57-4a38-9c2b-54011210333d`; the user asked for them to be recorded here):
  - **Stop 1:** 2026-11-23 23:32:55 UTC, in cycle 1, after 88.2 minutes and 596 steps. The error was `error_during_execution`, "flagged for possible cybersecurity risk", with 0 tokens reported, so the spend is unknown again. It was not CVE work. The agent was writing a small Rust program to probe JVM startup, and its messages just before were about a three-worker schedule search and a JBMC comparator problem.
  - **The same session continued after a restart.** The watcher restarted it at 23:33, and cycle 1 ran to its end and published its results (`yossmzzo`, 00:48, clean tree). Nothing was lost: the uncommitted example 399 was committed after the restart (`lumssozs`, 23:45), and the one failing XZ job was replaced and passed.
  - **Stop 2:** 2026-11-24 00:54:17 UTC, 2.8 minutes and 63 steps into cycle 2, again with 0 tokens reported. Cycle 2 had committed nothing.
  - **What this changes above.** Two of this entry's conclusions are too strong:
    - Ordinary verification work can trip the filter, not only turns that read deeply into the CVE examples.
    - The flag is not consistently sticky. On 2026-11-19 a continued session was refused at once. Tonight the session continued for 81 minutes and finished a cycle, then was refused 3 minutes into the next one.
  - **Rate:** two stops in about 15 hours of Astra work on 2026-11-23, all on briefs prepared by an Opus setup pass. On 2026-11-22, three stops came in 36 minutes when Astra fetched its own sources. That supports the setup pass as a mitigation, but it does not remove the risk.
  - **What the watcher did:** restarted once in the same session. After the second stop it handed the brief over as finished after cycle 1 (merged as `oqmtltol`) rather than retry in a fresh session. The fallback order for later runs is: restart once in the same session, then use a fresh session.
  - **The rule since 2026-11-24 (the user, through the advisor):** after a filter stop, the next brief's Astra run starts in a fresh Codex session rather than continuing the flagged one. A session that has been flagged once seems more likely to be flagged again: tonight's was refused twice in 80 minutes. Change-verification is the first run under this rule.
  - **Stop 3:** 2026-11-24 03:57:24 UTC, in session `461ff7e6`. The session had been fresh for change-verification, which ran a full cycle without trouble. It was then refused 30 minutes into the queued brief trusted-kernel-and-receiver-recovery's cycle 1 (205 steps, 0 tokens reported), while the agent copied a Lean file into `lib/benchmark/trusted-kernel/`. The watcher committed the uncommitted work as an unverified WIP commit (`uwuytsrn`) and restarted the brief by the queue's procedure: a new run `trusted-kernel-and-receiver-recovery-2` in a fresh session `fbbe8930`, then `brief_queue.py set … run=…` and `defaults --last-session`. So even a fresh session carries the risk; it does not survive across briefs.
  - **A stop within a run:** at 2026-11-24 04:15:21 UTC a Codex sub-agent of the restarted session `fbbe8930` was refused, while the root turn carried on and finished its cycle. Three of the four stops that night came during the same raw-bytecode Lean work; see VF-061 for that pattern and the precautions.
  - **Since then, at the user's word:** the next queued brief (beyond-jbmc) starts its domain run in a fresh session (`brief_queue.py set … session=new`) rather than `previous`.
- **Needs**: a choice by the user, one or more of:
  - Apply for Daybreak access for the OpenAI organization. That is an account matter, and the user's alone.
  - Send CVE-centred work (reproducing or controlling for a historical vulnerability's behaviour) to Claude Code
    runs, and keep Codex runs on the checker, the pipeline and examples that are not about a vulnerability.
  - Word briefs and prompts for Codex so that a CVE example's work is described by the property being proved (an
    equivalence or preservation claim), not by the exploit it once allowed. This may be enough, but there is no
    evidence of that yet.
  - Separately: find out whether a Codex turn that fails still reports usage, so that the spend of an interrupted
    cycle is not lost.
- **Tracked in**: this entry; the run's loop output; I026 in the brief.
- **Closes when**: the user has decided how Codex runs meet the CVE examples, and a Codex run that touches one
  either completes its turns or is kept away from that work by design.

### VF-045: a Codex worker can pick up the run-brief skill by itself, since nothing marks it as one only a person starts

- **Retired (2026-11-27, changes `kkkqupww`, `sylnnqzv` and `vwytpwxy`):** this entry names `brief_run.py`, `multi-agent-brief`, `prove-java-change`, `run-brief` and 1 more, which are no longer in the repository. See [`llm-dlc/retired.md#multi-agent-brief`](../llm-dlc/retired.md#multi-agent-brief), [`llm-dlc/retired.md#plugin-and-runtime-mode`](../llm-dlc/retired.md#plugin-and-runtime-mode) and [`llm-dlc/retired.md#single-agent-run`](../llm-dlc/retired.md#single-agent-run) for what replaced them and the last commit that has them.
- **Status**: closed 2026-12-23. One run skill is left. Codex isn't offered it, and a run can't be started from inside a run.
- **Until then**: open, minor (the user's decision on 2026-11-19: note it and address it later, by a skill change or by
  rewording how a run is invoked).
- **Raised**: 2026-11-19 by the watcher of the single-agent run `foundation-domain-streams` (Codex, `gpt-6.2-astra`
  at max effort, workspace `foundation-domain-streams`), from the first minutes of the loop's output
  (`llm-dlc/loop-summaries/single-foundation-domain-streams/loop.log`).
- **Found**: given a starting prompt that calls `llm-dlc/loops/foundation-domain-streams.md` a brief "written for
  multiple agents" and asks it to execute all of it, the agent's first words were "I'll use the run-brief skill". It
  read `.agents/skills/run-brief/SKILL.md` and ran `brief_run.py status foundation-domain-streams`, which is
  read-only. Eighteen seconds later it decided the brief was for one agent and worked on it directly. It started
  nothing: no foundation, no streams, no other loop. The run-brief skill is meant to be started by a person only, but
  nothing says so to Codex. Of the skills under `.agents/skills/`, only `publish` and `review-findings` carry
  `disable-model-invocation: true` (Claude Code) and `agents/openai.yaml` with `allow_implicit_invocation: false`
  (Codex). `run-brief`, `single-agent-run`, `prove-java-change` and `run-verification` carry neither. Their
  descriptions say "start it only when the user asks", which a work turn whose prompt names a brief can read
  past.
  - It happened again in a new session. The run `foundation-and-python-restart` (Codex session `0cea9d0e…`) was
    started at 21:37 UTC with a prompt that again called its document work "written for multiple agents". Within
    a minute the agent said it would "use the repository's run-brief skill to check the implementation checkpoint
    and recover prior work", and read `.agents/skills/run-brief/SKILL.md` twice. At 21:38:07 it decided the brief
    was for one agent and worked on it directly. Again it started nothing.
  - **2026-11-27, the first time an agent started a run.** The domain agent of the queue's entry 25,
    `blind-caller-and-pr-verification` (Codex, `gpt-6.2-astra`, session `c3caedf3…`), read
    `.agents/skills/single-agent-run/SKILL.md` at 04:17 UTC. For the brief's part C, which needs a producer with a
    fresh view of five PR links, it then started an ordinary single-agent run itself: `blind-public-five-links`,
    Codex `gpt-6.2-sol` at high effort, a new session (`c5de983b…`), in a fresh isolated checkout under its own
    root. It ran from about 04:45 to 05:03 UTC (1 cycle, 68 steps) and ended with status 1 when the client
    flagged a possible cybersecurity risk during replay. It committed nothing, and its cost is unknown. The
    agent's record is `verification/blind-caller/url-run/producer-seal.json` in its workspace; its "watcher
    verdict" is empty. Nobody asked for the run: a new paid session started as a step of other work.
  - The watcher's checks missed it while it ran. `single_run.py list` and the active feature-loop scopes, read
    from this checkout, showed only entry 25. The nested run's scope and run entry lived under the other
    checkout's root. The advisor found it afterwards. A machine-wide listing of every `feature-loop-*` scope, in
    every state, would have shown it.
  - It also bears on VF-061: the producer's model calls stopped on the client's cybersecurity filter for the
    five N links.
- **Needs**: a choice by the user, one or both of:
  - Mark `run-brief`, and likely `single-agent-run` and `prove-java-change` (which also start hours-long runs), as
    started by a person only: `disable-model-invocation: true` in each `SKILL.md`, and `agents/openai.yaml` with
    `allow_implicit_invocation: false` beside it, as `publish` has. Then check parity with
    `agent_client.py instructions --client codex`. A person typing `/run-brief` still starts it for a watcher.
  - Word a single agent's starting prompt or brief pointer so that it does not read as a request for a
    multi-agent run, e.g. by naming the document a plan rather than a brief.
  - Done 2026-11-20, at the user's word: the skill is renamed `multi-agent-brief` (`.claude/skills/multi-agent-brief`,
    with its Codex link), so its name no longer reads as the way to run any brief. The invocation flags above are
    still open.
  - Done 2026-11-27, at the user's word:
    - **The run skills are the user's alone in Codex.** `multi-agent-brief`, `single-agent-run` and `prove-java-change` carry `agents/openai.yaml` with `allow_implicit_invocation: false` and a `# person-only-for-codex:` line. Claude Code keeps model invocation, since a watcher reloads the skill it was started with. `agent_client.py instructions --client codex` accepts the declared difference (`codexUserOnly`), and Codex no longer lists these skills. `run-verification` is left as it is for now (the user).
    - **A run cannot start from inside a running loop.** `watch.nested_run_refusal` refuses `single_run.py start`, `setup` and `generate`, and `brief_run.py start`, `foundation` and `rerun`. `feature-loop.sh`, which every loop passes through, refuses inside another loop's scope too. Tests opt out in `lib/tools/cost_tier.py`.
    - The cause these treat, agents without the tools they reached for, is VF-072.
  - Done 2026-11-27, by the convergence on one run skill ([`llm-dlc/retired.md`](../llm-dlc/retired.md)):
    - **There is one run skill.** `multi-agent-brief` and `prove-java-change` are removed, and `single-agent-run` is renamed `orchestrate-run`, which carries the same `agents/openai.yaml` policy. A work turn has no second run skill to reach for.
    - **The refusal moved with the code.** A run started from inside a running loop is refused by `run_common.nested_run_refusal` (for `single_run.py start`, `setup` and `generate`) and by `feature-loop.sh`.
    - **`CLAUDE.md` names the skill, not its page.** Codex is given `CLAUDE.md` whole, and a skill's page named there counts as the skill offered to a work turn: `test_agent_client.py` fails when it names the page of a skill only a person starts.
- **Tracked in**: this entry; the run's loop output above.
- **Closes when**: a Codex work turn given a prompt like this one does not open or run the run-brief skill, and the
  skills' invocation policy agrees between the two clients.

### VF-043: one-value binding checks accept wrong binders in 286 and 288; claims should bind sequences of permitted and denied updates

- **Status**: decided by the user, 2026-12-23. The limit stands, as the notes of 286 and 288 state it. No claim over sequences is planned.
- **Until then**: open (the user's decision on 2026-11-18, run-streams-domain-advances-D036: for later, with the coming
  claim enhancements; see VF-040 for 286's proposed claim).
- **Raised**: 2026-11-17/18 by the challenge stream of the domain-advances run (its items to the state stream I019 and
  I020, and to preservation I024), and an outside review the user asked for.
- **Found**: every binding check and claim of 286 and 288 binds one value, or two in one order. Wrong binders survive:
  286's `first-suppressed-only.patch` (stops after the first suppressed value), carried to 288 on 6.1.14; a 6.1.14
  binder that skips the allowed list once a disallowed list is set (accepted by 288's decided `fixed-security`
  answer); and two wrong binders that satisfy even 286's proposed two-value claim (one stops after the second
  suppressed value, one drops every value once one is denied). 288's binding check (`ProtectedBinding#protectedKept`,
  job 20261117-235132) and 288's replay accept the first. The state stream ended before taking I019 and I020.
- **Needs**: claims and checks over bounded sequences that mix permitted and denied updates, which observe both that
  each denied write did not happen and that each permitted write did (names as an array input up to the bound), for
  286 and 288 alike; until then each result notes the one-value limit.
- **Proposed proof component, a future experiment for 288** (the user's ask on 2026-11-18,
  run-streams-domain-advances-D037, from an outside review): for each release, prove a component lemma on 288's
  frozen ASCII domain and locale table. A successful `simpleMatch` on the locale-lowercased canonical pattern and
  field implies a match of the originals ignoring ASCII case. It addresses the case the one-function rule cannot
  relate: unequal normalized inputs outside the allowed change, where a disallowed pattern with a capital I under
  tr-TR lower-cases differently in the two releases.
  - Benchmark its effect on the bound-8 final comparison (`RegressionPair.agree`) before reopening the full proof.
  - Preservation's profile at the frozen bound (its Progress, step 7, 2026-11-18): about 72 of 136 solver seconds
    configure the binder (`canonicalPropertyName`), the matcher takes under 3 s, and relating the two releases'
    154 `simpleMatch` lemma applications at bound 4 took 46 s against 42 s without.
  - Record the lemma with its own evidence, as a proposed proof component. 288's parent preservation claim stays
    open (VF-031).
- **Tracked in**: run-streams-domain-advances-D036, D037; VF-040; VF-031 (288's preservation at its wall); VF-038
  (the brief's 3.5 companion-claims work); the state stream's items I019, I020; preservation's I024.
- **Closes when**: such a claim refutes the four wrong binders above and is decided on both examples.

### VF-042: work the finished streams of the domain-advances run left open

- **Status**: decided by the user, 2026-12-23. Both kinds of false proof are fixed with their tests (I018, I014), and so is I015. I016 won't be done.
- **Until then**: open (the user's decision on 2026-11-18, run-streams-domain-advances-D036: name it for later).
- **Raised**: 2026-11-18 by the watcher of the domain-advances run, from the open inbox items of the state and evidence
  streams, which ended `done` before taking them, and an outside review the user asked for.
- **Found**:
  - State's I018: an exception a model of the JDK throws keeps the model's message, not the JDK's: four countermodels
    in `lib/tests/fixtures/throwable-countermodels` are proved where a JVM says otherwise; the checker-side test in
    that README belongs in `lib/tests/throwable_countermodels.rs` with the fix.
  - Evidence's I014: six observed initializers read a setting the observation binding does not see, and each is
    verified (at `vqquvmnm`) with the class observed under that setting while the result says "it read no system
    property" and nothing of the setting: refuse each or state the setting; the checker-side test is in
    `lib/tests/fixtures/setting-countermodels/README.md`.
  - Evidence's I015. The first half landed during the run (`lvorrywx`): accept.py compares a later step's
    `--work` as resolved folders. On 2026-11-19 the domain check began requiring an independently planned
    length for bounded inputs. `TrialBound.test_a_run_cannot_supply_an_unplanned_length_bound` checks the
    missing-plan case, a predeclared planner default and an irrelevant scalar bound.
  - Evidence's I016 (286's gap packet observed beside the route is read by nothing): optional, and it can wait (D038).
- **Needs**: an owner for each, in the next brief that touches the observer and the JDK models. I018 and I014 are
  demonstrated false proofs and come first, before those features are relied on in a new example (D038, VF-044).
- **Tracked in**: run-streams-domain-advances-D036; the inbox items named.
- **Closes when**: each is fixed with its checker-side test, or decided not to be.

**Foundation pass, 2026-11-19.** The four I018 countermodels now receive a named refusal when they read
exception details supplied by a JDK model. Their JVM controls still observe the real messages.
`modeled_exception_details_do_not_establish_the_four_jdk_countermodels` exercises the public native checker.
For I014, `indirect_setting_reads_refuse_the_observed_initializer` and
`startup_setting_reads_refuse_the_observed_initializer` exercise all six known setting reads. Each refuses
the observation before the setting can support a proof. The existing JVM test varies every setting independently.
The scan covers the observed class and application classes initialized alongside it. A reference in a method
that did not execute can also cause refusal.

### VF-040: 286's protected-state claim binds one value and accepts a binder that drops only the first suppressed one

- **Status**: decided by the user, 2026-12-23. The limit stands, as the notes of 286 state it.
- **Until then**: open (the user's decision on 2026-11-18, run-streams-domain-advances-D034: after the domain-advances run,
  add the proposed claim beside the frozen one, as part of the coming claim enhancements; nothing changes in this run).
- **Raised**: 2026-11-17 by the challenge stream of the domain-advances run (its `controls/first-suppressed-only.patch`),
  taken up by the state stream as its item I009.
- **Found**: `examples/286-spring-framework-cve-2022-22968-case-sensitive-disallowed-fields/claims/protected-age-not-mutated.json`
  binds one property value, so a 5.3.19 whose `checkAllowedFields` returns after the first suppressed value is
  accepted by all three of 286's claims, while on a JVM `age=5, Age=32` binds 32 (only the replay probes
  `bind-list-upstream` and `bind-map-upstream` catch it). The state stream proposed
  `claims/proposed/protected-age-kept-two-values.json` (on its line, not frozen, used by no task): two values bound in
  order (`first="5"`, then `second="32"`), `age` left 0, both names ASCII. The ASCII restriction comes from the checker,
  which lowers ASCII only, not from the CVE, so the proposal covers fewer names than the frozen claim: it is to sit
  beside the frozen claim, not replace it, which also keeps 5.3.18's accepted refutation bound to the frozen claim.
- **Needs**: the proposed claim frozen as a further claim file of 286, its tasks added (a refutation on 5.3.18, the
  proof on 5.3.19, and the mutant refuted), and a probe of its cost at bound 8 with two values. Closing the
  non-ASCII lowering gap in `bmc/strings.rs` would let a later claim drop the ASCII restriction.
- **Priority** (the user's D039, 2026-11-18): first among brief 3.5's companion claims, with 288's binding (VF-043).
  The original 286 claim stays (D034). Before the two-value companion is frozen, review a bounded sequence of
  permitted and denied updates that observes both writes, since the challenge stream found binders that pass the
  two-value proposal (VF-043).
- **Tracked in**: run-streams-domain-advances-D034, D039; the state stream's Progress and item I009; VF-043.
- **Closes when**: the added claim is frozen and refutes the mutant, or the user decides the limit stands.

### VF-039: 287's claims accept a wrong fix that keeps the 72-byte guard for checking only

- **Status**: decided by the user, 2026-12-23. The limit stands, as note 31 of 287 states it.
- **Until then**: open (the user's decision on 2026-11-17, run-streams-domain-advances-D032: defer to after the
  domain-advances run; no new claim in it).
- **Raised**: 2026-11-17 15:35 UTC by the challenge stream of the domain-advances run, as the preservation stream's
  inbox item I007.
- **Found**: the mutant `examples/287-spring-security-cve-2025-22228-bcrypt-ignores-bytes-past-72/controls/check-only-guard.patch`
  keeps 6.3.8's guard only when checking (`if (for_check && passwordb.length > 72)`), so `matches` and `checkpw` are the
  fix's: all three of 287's claims are predicted to accept it, and its driver lines equal 6.3.8's on all 33 probes. But
  `encode` of a 73-byte password returns a hash again, and the 72-byte prefix matches it: the advisory's defect,
  reached through the encoder. 287's notes ("Could a wrong implementation satisfy the claims?") record the case.
- **Needs**: a claim that `encode` / `hashpw(String, String)` throws `IllegalArgumentException` exactly beyond 72 UTF-8
  bytes would tell the mutant from the fix. A new claim is the user's to freeze. Until then, 287's results are read as
  not telling a check-only guard from the fix.
- **Priority** (the user's D039, 2026-11-18): third among brief 3.5's companion claims. Prepare D032's encode-side
  claim as a separate claim, for the public operation the current checks leave out.
- **Tracked in**: run-streams-domain-advances-D032, D039; the preservation stream's item I007.
- **Closes when**: the user freezes such a claim and it refutes the mutant, or decides the limit stands.

### VF-038: 307's frozen claim justifies its encoding assumption by a specification that says no such thing for `getBytes(String)`

- **Status**: decided by the user, 2026-12-23. The wording stays. Note 19 of 307 says what the result rests on.
- **Until then**: open, minor (the user's decision on 2026-11-17, run-streams-domain-advances-D029: keep the frozen claim and
  its hash, record this, and fold a restated wording into the decision on a companion claim for I008 after the run).
- **Raised**: 2026-11-17 by Codex, in an outside review the user asked for of example 307 during the domain-advances run.
- **Found**: `examples/307-spring-security-fe9e4549-bcrypt-standard-charset-utf8/claims/hashpw-preservation.json`'s
  assumption reads: "Both revisions run on the same JDK, whose String.getBytes(String) and String.getBytes(Charset) for
  UTF-8 encode alike, malformed input and all: both are specified to 'always replace malformed-input and
  unmappable-character sequences with this charset's default replacement byte array'". Only `getBytes(Charset)`
  specifies that; `getBytes(String)` leaves the behaviour on unencodable input unspecified (the JDK 25 `String`
  documentation). The premise, that the two encode alike, holds on the pinned OpenJDK 21 and 25 by implementation (both
  reach `String.encode`; the named form looks the charset up first) and the replay checks it on both; the error is in its
  justification, not in what a proof assumes or claims.
- **Needs**: a result of 307 is read as holding on the JDK builds the replay pins (21 and 25), where the two methods
  encode alike by implementation, not on every conforming JDK; 307's notes say so with the result. A restated claim
  whose assumption cites the implementation of the pinned builds is prepared after the run, together with the companion
  claim under a non-UTF-8 default if the user chooses one (I008, deferred: D028), so that one freeze covers both.
- **Priority** (the user's D039, 2026-11-18): second among brief 3.5's companion claims. Take D029's pinned-JDK
  citation correction and D028's non-UTF-8 companion in one review, as the pilot for environment-specific evidence.
- **Tracked in**: run-streams-domain-advances-D028, D029 and D039; the preservation stream's item I008.
- **Closes when**: the user freezes a restated claim, or decides to keep the wording with this finding as its record.

### VF-037: a stream's `test_costs.py run --changed` filled its loop's 12G cap, and the OOM killer killed the session instead of the tests

- **Retired (2026-11-27, change `kkkqupww`):** this entry names `brief_run.py`, `run-brief` and `run-streams.sh`, which are no longer in the repository. See [`llm-dlc/retired.md#multi-agent-brief`](../llm-dlc/retired.md#multi-agent-brief) for what replaced them and the last commit that has them.
- **Status**: closed 2026-12-23. A test run is killed before the agent (`6a95057202`), and leftovers are cleared at the next start (`f14a4971f5`). This was read in the code and its tests, no live case was found. Streams, the other half, were removed on 2026-11-27.
- **Until then**: open, minor (raised by the watcher of the domain-advances run; how loops and test runs share the cap is
  for the user to decide).
- **Raised**: 2026-11-17 17:11 UTC on `vm-1`, by the watcher of the domain-advances run, when the challenge stream's
  loop ended in its cycle 17 with `claude exited with status 137` and no commit.
- **Found**: each stream runs in a systemd scope capped at 12G with no swap (`feature-loop-NAME.scope`). The challenge
  session ran `python3 lib/tools/test_costs.py run --changed` on a change touching `lib/tests/costs.json` and a new
  Rust test file. `--changed` takes `cargo test` whenever anything under `lib/` changed, a `costs.json` row included,
  four binaries at a time by default (`--rust-jobs`). That ran several Rust test binaries side by side
  (`application_core`, `values`, `summaries`, `application_core_joint`) and a dozen `javac`s, and the scope reached its 12G peak. The kernel's OOM killer chose the
  `claude` process, the largest single one, so the tests went on as orphans holding 10G in the scope. run-streams.sh then
  ran the loop again at once, which refused to start beside them ("the scope is active"); two stops in a row counted the
  stream as blocked and put it to the watcher to merge, with its uncommitted work (new countermodels,
  `lib/tests/setting_countermodels.rs`) left in its workspace. The watcher stopped the scope by hand (17:14).
  run-streams.sh's supervision of the stream had ended, so nothing in the run would restart it: at the user's word
  (run-streams-domain-advances-D031) the watcher restarted its feature-loop.sh by hand, in a tmux window of
  its own, its output tagged into the run's `streams.log`. Both steps, stopping the scope and restarting the loop,
  are what a loop that ends this way should do for itself.

  What it cost, and what the run lacks (from a read-only review of the run at 20:15, beside the watcher):

  - **One failure counted twice.** The second of the two stops that counted the stream blocked was the refusal
    beside the first one's orphans. It says nothing about the stream, but it spent the loop's second try.
  - **No way to start one stream again inside a run.** `brief_run.py` has `stop` and `start` for the whole run
    only. `start` refuses while a run is under way ("a run of streams is already under way"). `stop` ends every
    loop after its cycle under way: preservation's was over an hour at the time, and the other streams wait idle
    until the slowest ends. So the watcher's first answer (17:14) was to continue the stream with `start` after the
    run, and the stream sat idle for over three hours. For the challenge stream that is most of its value: its item
    5 attacks the other streams' rules as they land, and in that time preservation wrote its I010 reach fix and
    its call-level rule (an unchanged callee as one function), the riskiest soundness changes of the run.
  - **A loop restarted by hand is outside run-streams.sh's bookkeeping.** Nothing puts it to the watcher to merge
    when it finishes. Its phase file in `llm-dlc/loop-summaries/run-streams-NAME/` is written by hand. A
    `brief_run.py start` while it runs is refused by its active scope and counts it blocked again. `wait` can
    return `ended` while it still works. A blocked stop is not put to the watcher to run again. The watcher has to
    do each of these by hand, and keep D021's merge order (challenge before state) the same way.
  - **Relaunched blocked, by hand, once (rerun 1 of 2).** The hand-run loop ended at 01:41 UTC on 2026-11-18,
    `blocked: waiting for the other streams' next commits (preservation's I023 fix, for I007's last check)`.
    No question came, because the loop is outside run-streams.sh. Preservation committed the I023 fix
    (`puuwrruu`) at 01:50, and the watcher relaunched the loop with the same command at 01:50, its scope
    inactive and its working copy clean.
- **Needs**:
  - For the session: one of these, so the OOM killer meets the tests, not the session:
    - the test run inside a loop takes fewer binaries at a time;
    - it gets a cap of its own below the loop's (`systemd-run --scope -p MemoryMax=` around it);
    - `claude` gets a lower `OOMScoreAdjust` than its children.

    And a loop that ends this way stops its scope before it is run again, so the rerun is not refused. Meanwhile
    (inbox item domain-advances-challenge-I003), a stream runs its changed tests under a cap of their own:
    `systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 python3 lib/tools/test_costs.py run --changed
    --rust-jobs 1`.
  - For the run (run-streams.sh and brief_run.py, with the env-leak fix in the same files):
    - a refusal because of an active scope that holds only the killed session's orphans does not count as one of
      the stream's stops: the loop stops the scope and runs again;
    - `brief_run.py` can start one finished or blocked stream again inside a running run (say `rerun BRIEF
      STREAM`), and run-streams.sh supervises it as before: its phase, the merge question, its reruns. Then a
      watcher never launches a loop by hand.
  - For the run-brief skill: a challenge stream left unmerged in the middle of a run is started again, not held
    until the run ends, since its input is the other streams' commits as they land.
- **Tracked in**: nowhere else. The run-streams.sh change belongs with the strategic fix of the
  `RUN_STREAMS_WATCHER` leak, deferred to after the domain-advances run.
- **Closes when**: a changed-test run that needs more than the cap fails on its own and the loop's session goes on,
  and a stream that ended this way in the middle of a run is started again inside it without a hand launch.

### VF-033: example 290's preservation claim compares only the count of matchers by type, and its fixed-security verdict rests on initializers observed on a JVM

- **Retired (2026-11-27, change `vwytpwxy`):** this entry names `prove-java-change`, which is no longer in the repository. See [`llm-dlc/retired.md#plugin-and-runtime-mode`](../llm-dlc/retired.md#plugin-and-runtime-mode) for what replaced it and the last commit that has it.
- **Status**: decided by the user, 2026-12-23. The limit stands: the frozen claim keeps comparing the count by type, as D023 decided, and the notes of 290 say so.
- **Until then**: open, for a later run (the user's decision on 2026-11-17, reviewing the watcher's answer D005).
- **Raised**: 2026-11-17 on `vm-1`, by the watcher of the `/prove-java-change` run over 288-290, after job
  `20261117-002240-example-290-the-four-proof-tasks-through` decided all four of 290's tasks beside the route and an
  outside expert's read-only review of the cycle (`llm-dlc/loop-summaries/prove-change/expert-review.md`, c3).
- **Found**: two limits on what 290's results say, both stated by the claims or outcomes but easy to read past.
  1. `claims/lone-dispatcher-selection-preserved.json` is established as written: with the `DispatcherServlet` the only
     servlet, 5.8.4 and 5.8.5 return the same *count of matchers by type*, or throw in the same category. It does not
     show that they build the same matchers (pattern, HTTP method, servlet path) or that those match the same
     requests: a release that built a different `MvcRequestMatcher` would satisfy it. It is the weakest of the run's six
     claims.
  2. `fixed-security` (and preservation) start from the state of library class initializers observed once on a JVM
     (`prove --observed-initializer`, `lib/src/observed.rs`), where the claim's fourth assumption says every initializer
     runs as written. The review's points: `GenericServlet` and `HttpServlet` load resource bundles, which read the
     default locale and the class loader's resources, so "no input" is too strong as stated; and the import takes only
     the observed class's own fields, so an initializer's writes elsewhere are not carried (no such write is known in
     290). The mutant and vulnerable refutations replay on a JVM and do not rest on this.
- **Needs**, in a later run, after the user's library work:
  - (B, chosen) restate preservation to compare what the matchers are: each one's type, pattern, HTTP method and servlet
    path, for both overloads. One setup session to restate and freeze it (about $3-7, 20-40 min) and about one proof
    cycle (about $20-30, 1-1.5 h) and one job; the security results stand unchanged, since that claim does not change.
  - (C, not chosen) compare how the matchers match requests (`matches()`), which goes through
    `HandlerMappingIntrospector` into Spring MVC's handler mappings: a new modelling capability, 2-4 cycles, and
    uncertain.
  - An audit of the observed initializers: the state each verdict reads, and that the default locale, resources, class
    path order and JVM properties cannot change it; a regression test of an initializer that writes another class's
    static; or refuse what the import cannot carry.
- **Audit, done** (2026-11-17, the evidence stream of domain-advances, step 5): recorded in 290's notes. No `<clinit>` of
  the five observed classes writes another class's static, and what they read of the locale goes into fields the
  observation does not hold (the challenge stream's reading, `lib/tests/fixtures/observed-countermodels/README.md`).
  The checker now binds an observation to what it was observed on and ends the run where it is not
  (`lib/src/observed.rs`, `On`): the class file, the class path order, each class the initialization also initialized
  (left as it is alone, else refused: the countermodel `A.<clinit> { B.x = 1; k = 7; }`), a default locale the check's
  lowering agrees with, and the properties read, stated with their values; `lib/tests/observed_countermodels.rs`
  holds it. A capped probe verified 290's fixed-security and preservation again under it. Widened the same day after
  the challenge stream's `ob` countermodels (`lib/tests/fixtures/rule-countermodels`): the supertypes the
  initialization initialized are compared too, a property read by key through `System.getProperties()` is stated, a
  read of the properties as a whole and code that reads the environment are refused, and the default time zone is
  stated; 290's two tasks verified again under it in capped probes, with the same path counts. Widened again after
  the challenge stream's binding countermodels (`lib/tests/fixtures/binding-countermodels`): a value a class the
  initialization initialized holds and the observation does not is compared by the observer's full description of
  it (an object's fields, a lambda's method and captured values, a JDK collection's elements), and one it does not
  describe is refused, so a write into an object another class holds (`bc.Boxed`) or a lambda put in place of
  another of its class (`bc.Rehooked`) is refused; and an initialization that changed the default locale, time zone
  or a system property (`bc.Relocaled`) is refused. 290's nine classes initialized besides are all described (two
  `IdentityHashMap`s, a `HashSet`, a `ConcurrentReferenceHashMap`, enum constants, a resource bundle, a float) and
  the same alone, no setting changed; its two tasks verified again in capped probes, with the same path counts.
- **Prepared** (2026-11-17, the evidence stream): the restated claim (B),
  `claims/lone-dispatcher-matchers-preserved.json` (sha256 `4185eea3f4ef…`), with its entry
  `MatcherDescriptionAdapter#describe` (each matcher's exact class and the library's rendering of its pattern, servlet
  path and HTTP method, for both overloads). On a JVM both releases describe the same matchers on every probe with the
  DispatcherServlet alone; the claim states that a null pattern and `"null"` render alike in an `MvcRequestMatcher`.
  `proofs/prove.py` runs it once the task names it, and `accept.py` keeps the security answers accepted then.
- **Left**: (1) the freeze, the user's: the claim's hash in a claims ledger, the preservation task's `claim` pointed at
  it, the adapter source added to `preparation.adapters` (290's notes say how). (2) The checker: capped probes stop at
  `StringBuilder.append(Object)` in `MvcRequestMatcher.toString` (an enum constant appended), and at the frozen bound
  reach the 4 GiB cap after 133 s, so after that gap is closed the proof is one job.
- **Priority** (the user's D039, 2026-11-18): D023 stays settled (290's frozen claim is kept). The richer
  observation proposal goes to brief 04, not brief 3.5.
- **Tracked in**: `examples/290-spring-security-cve-2023-34035-multiple-servlet-authorization-rules/example.json`
  (notes); decision `prove-change-D005` (`llm-dlc/decisions/prove-change.md`).
- **Closes when**: a restated preservation claim is decided at the frozen bound, and the initializer audit is recorded
  in the example's notes (or the verdicts are re-run without observed initializers).

### VF-031: example 288's three adapter-entry proofs that were expected to be decided ran out of engine time (two refutations at 1800 s, the preservation claim at 5400 s)

- **Status**: decided by the user, 2026-12-23. The limit stands: the three proofs ran out of time and D037 stopped work on them. The notes of 288 hold the profile and the condition for a retry.
- **Raised**: 2026-11-16 on `vm-1`, jobs `20261116-201436-example-288-vulnerable-security-through`,
  `20261116-201436-example-288-mutant-security-through-the` and `20261116-203637-example-288-preservation-through-the-ada`,
  at `b74b820d0837`.
- **Found**: the fixed-security job (`...-fixed-security-through-the-a`) passed: verified, as expected, in 19m42s. The
  other three stop with no verdict. Vulnerable-security (6.1.13, expected refuted) and mutant-security (expected
  refuted) both ran the simpleMatch lemma (85 s and 93 s), then `LocaleDecisionAdapter#allowed cannot be verified: the
  engine did not finish within the time limit` after 31 min (paths 6761 and 6886, 12761 and 14400 solver calls),
  `verdict: unverifiable (expected violation)`. The step's own `prove.py ... --timeout 1800` was reached, not the job's
  1h limit. Preservation (6.1.13 against 6.1.14, `--timeout 5400`) ran 1h32m and ended `RegressionPair#agree cannot be
  verified: the solver did not finish within the time limit` (paths 5846, 11737 solver calls, expected verified). Peak
  memory was 2 GiB in each, far below the 6 and 8 GiB asked for, so the limit is the engine's time, not memory.
  I did not resubmit: resubmitting unchanged repeats the same timeout, and raising `--timeout` changes the job's step,
  which is the submitter's to decide.
- **Needs**: the example 288 owner (the prove-examples loop, cycle 288) decides whether to raise `--timeout` for the
  two refutations (the fixed release's proof took 19m42s, so the refuting path search is slower than the full proof) or
  to change the claim's bounds or the engine search order so the violating path is found early; likewise for
  preservation. Then queue the jobs with the new step.
- **Next data point** (2026-11-18, the domain-advances run's preservation stream, step 7 of its Progress; closed out
  under D037 and D038): capped probes at the frozen bound prove the lemmas, then leave the pair undecided after
  about 4100 paths and 8700 solver calls, 136 of 160 s in the solver. Of those, about 72 s configure the binder
  (spring-beans' `canonicalPropertyName`, the same bytecode in both releases) and the matcher takes under 3 s. Trials
  verify in 13 s at bound 3 and 42 s at 4, and stay undecided past 150 s at 5 and 6. The costliest query is the
  last, `RegressionPair.agree`'s relational comparison. Relating the two releases' `simpleMatch` lemma applications
  saved nothing (154 related at bound 4, 46 s against 42 s). No job was queued, because one at the frozen bound on
  the same checker would repeat this entry. The next approach is the per-release locale lemma, recorded as a
  proposed proof component in VF-043. Proof work reopens only after it shows a measured improvement at the bound-8
  comparison. The preservation claim stays open.
- **Tracked in**: the three jobs' `logs/1-the-claim-at-the-frozen-bound.log` and `outcome.json` under their outputs;
  VF-043 (the locale lemma); VF-044; the domain-advances preservation brief's Progress.
- **Closes when**: the three tasks, rerun, give refuted, refuted and established.

### VF-020: a passed job's `changes.diff` (1.2 MiB) is not committed, because jj refuses to snapshot new files over 1 MiB

- **Status**: closed 2026-12-23. The runner keeps a large diff packed or as a summary (`keep_diff` in `jobs/pipeline.py`). 132 later results hold a `changes.diff.gz`.
- **Raised**: 2026-11-07 on `vm-1`, job `20261107-163056-vf-009-triage-a-class-initializer-that-t` (at `2c352d909f21`),
  collected in the commit that records the run of 2026-11-07 (VF-009's triage).
- **Found**: `collect` wrote `verification/results/20261107-163056-vf-009-triage-a-class-initializer-that-t/changes.diff`
  (1,234,232 bytes: the diff of the 168 output files, most of them `lib/target/vf009` class files and goto listings).
  jj's `snapshot.max-new-file-size` is 1 MiB, so every `jj` command prints "Refused to snapshot some files" and the
  file is left out of the commit. The rest of the result (`result.json`, the logs) is committed. I did not raise the
  limit or edit the result.
- **Again** in the next run: `verification/results/20261107-171442-vf-009-s-guard-measured-the-41-recorded/changes.diff`
  (1.3 MiB) was also left out. Two results so far lack their diff; both jobs passed.
- **Needs**: a decision by the user: raise the limit for this repository (`jj config set --repo
  snapshot.max-new-file-size 2097152`), or have `collect` leave out a `changes.diff` over the limit (or compress it),
  or have jobs keep their scratch output out of the declared outputs. The job's `outputs` listed `lib/target/vf009`,
  which is build output; a submitter's call for the jobs that follow.
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): used as a control for the move. The compressed and the summarised forms of an oversized `changes.diff` are written by the same code as before (`keep_diff`), the manifest of `b52a084f5d11` (paths and git blob ids of every specification, receipt and collected output) verifies at this line, and the audit reports a kept output a receipt names that is in no commit as a gap with its reason (VF-080 is what that found).
- **Closes when**: `jj st` shows no refused file after a collect, or the result is recorded as lacking its diff on
  purpose.
- **Decided** by the user on 2026-11-07: `collect` handles the size. A `changes.diff` over jj's limit is written
  gzipped (`changes.diff.gz`), or, if that is still over, as a `--stat` summary, and `result.json`'s `changesDiff`
  says which. The limit stays at 1 MiB.
- **Fixed** 2026-11-07 in the commit that adds `keep_diff` to `verification/pipeline.py`: `collect` keeps a
  `changes.diff` over 1 MiB as `changes.diff.gz`, or as `changes.stat` (the files it changes, with lines added and
  removed) when even gzipped it is over, and records the original size in `collected.changesDiff`
  (`test_pipeline.py`, `test_a_diff_over_the_commit_limit_is_kept_gzipped_or_as_a_summary`).
  - Contrary to the entry above, both diffs did reach the repository. `git ls-tree` shows the first, 1,234,232
    bytes, committed in `pkuvkyln` and the second, 1,359,746 bytes, in `rzmrlklw`; both have been pushed. How they
    got past the limit is not known. Neither result lacks its diff, and they are left as they are.
- **Closes when**, now: the next `collect` of a job whose diff is over 1 MiB leaves `jj st` with no refused file.

### VF-015: example 109's old `toDigit` refuted, but its witness can't be replayed: the interpreter can't read `StandardCharsets.UTF_8`

- **Status** Closed 2026-12-14 in Brief 20. [Example 109](experiments/jvmcontract-20/hex/receipt.json)
  reproduced the previous class inventories and the original relocated Hex class and checked-exception harness.
  Both [native](experiments/jvmcontract-20/hex/native.json) and [auto](experiments/jvmcontract-20/hex/auto.json)
  verified ASCII equivalence over every signed int index under strict gaps at unwind 16 and array bound 8.
  Both used the native engine. The [mutation](experiments/jvmcontract-20/hex/mutation.json) changed decimal
  zero to one. At char 48 and index 0 separate JVMs returned 0 on both originals and 1 on the mutant.
  This closes the remaining step 5 obligation. The historical JBMC diagnostics below still describe those runs.
- **Raised**: 2026-11-07, from the inventory of failed results for the cleanup loop. Job
  `20261103-010716-example-109-revisited-hex-todigit-s-regr` at `4abee307b922`, on `FilSurface`, failed on
  2026-11-03. It was never rerun or tracked.
- **Found**: step 3 ("old toDigit decodes the Arabic-Indic zero") exited 1. JBMC 6.11.0 found `ch == 1632`, but the
  interpreter could not replay it: `outcome: <could not replay: <unsupported: reads static field
  java.nio.charset.StandardCharsets.UTF_8>>` (`lib/src/interp/natives.rs:373`). The two steps after it were
  skipped. The JDK models have shipped with jvmcontract since, so the failure may have changed.
- **Needs**: a rerun at the current commit first. Then, if it fails the same way, the interpreter reads
  `StandardCharsets`' constants as the JVM has them. For the cleanup loop's native stream.
- **Tracked in**: [`llm-dlc/loops/cleanup-native.md`](../llm-dlc/loops/cleanup-native.md) (N3).
- **Closes when**: the job, resubmitted at a fixing commit, passes.
- **Rerun** 2026-11-07 on `vm-1`: job `20261107-165827-example-109-revisited-hex-todigit-s-regr` (at `86e4ce7d220f`) failed at step 3, differently. The witness replay is no longer the problem (JBMC now proves the old `toDigit` for `0x0660`). Now `jvmcontract` refuses the result under `--gaps strict`: "JBMC proved it, but reaches 1 construct it approximates without implementing, and refused it: `jdk-static-method:java.lang.String.format(String, Object[])`" (a stub JBMC returns null or any object for). Steps 4 and 5 were skipped. **Needs**: a decision on whether the job should pass `--gaps assume` or advised (the job's step, the submitter's), or a model of `String.format` (the exception path of `Hex.toDigit` calls it); the cleanup loop's native stream. The entry stays open.
- **Rerun** 2026-11-08 on `vm-1`: job `20261108-011411-vf-015-example-109-revisited-hex-todigit` (at `1b376e0f1e77`) got further. The gap preflight now asks JBMC's solver and finds no path reaches the `String.format` stub, so step 3 (old `toDigit` for `0x0660`) passes and step 4 (the change found, witness replayed) passes as expected. Step 5 ("nothing else changed on ASCII", expected: verified over every char x int) exits 1: `Hex#toDigit cannot be verified: an unexpected property failed: java::EquivalenceHarness.check:(CI)V.1`, with 4 `throwing-initializer` defect notes (JBMC runs `CharEncoding.<clinit>` and `Hex.<clinit>`, before and after, as possibly throwing NullPointerException, and `catch (java.lang.Error)` in the harness) and the `String.format` gap note. **Needs**: whoever owns the stream (stub-reachability loop, cleanup native stream) to decide whether the harness's `catch (Error)` and the initializers' possible NPE (probably the JDK stub for `StandardCharsets`/`Charset`) make property `check.1` fail spuriously (then a model or an `--unwind`/assumption fix), or a real difference. Logs: `verification/results/20261108-011411-vf-015-example-109-revisited-hex-todigit/logs/5-*.log`. The entry stays open.
- **Triaged** 2026-11-08 by the stub-reachability loop, from that job's `work-change/jbmc.log` and
  `work-ascii/jbmc.log`. Neither the initializers nor a stub is the cause. Property `check.1` is JBMC's "no uncaught
  exception", and both traces end the same way: the old `toDigit` is called on an ASCII char that is no hex digit
  (`ch = 0` in step 5), constructs `DecoderException` and throws it, and the exception leaves `EquivalenceHarness.check`.
  `DecoderException` is a checked exception (it extends `java.lang.Exception`), and the equivalence harness's call
  handlers (`lib/src/harness/mod.rs`, `harness::EXCEPTIONS`) catch only the listed unchecked exceptions,
  `RuntimeException` and `Error`. So every equivalence over a method that throws a checked exception can't be verified.
  That includes step 4: its `test $? -eq 1` took "cannot be verified" for the change being found, so its pass shows
  nothing. **Deferred by the timebox**: it is N3's second failed attempt in a row, after `20261107-165827-…`, so the
  loops don't try again. **Needs**: the equivalence harness to tell apart the exceptions the two versions declare (a
  handler for each class in their `throws` clauses, then `java.lang.Exception`, as the property harness already
  handles a declared exception). Then this job, resubmitted with step 4 checking for a found change rather than exit 1,
  in a session a person starts. That is a harness change with unit tests, plus one job of a few seconds of JBMC.
  Recorded in [`llm-dlc/loops/stub-reachability.md`](../llm-dlc/loops/stub-reachability.md)'s Progress.
- **Rerun** 2026-11-08 on `claude-vm`: job `20261108-024648-vf-015-example-109-revisited-hex-todigit` (at
  `eea1a8a8a699`, after the harness catches declared checked exceptions) failed at step 5 only, in 10.6 s. Steps 3
  and 4 pass, and step 4 now means what it says: a violation found for the change, witness `toDigit(ch='٧',
  index=-1)`, before 7, after unreplayable (`String.format depends on the default locale`), reproduced by the
  interpreter. Step 5 ("nothing else changed on ASCII", expected: verified) no longer fails on the exception
  property; it now exits 1 with `cannot be verified: JBMC proved it, but runs 4 constructs otherwise than the JVM
  (throwing-initializer at before./after. CharEncoding.<clinit> and Hex.<clinit>), so the proof is refused under every
  --gaps mode`. JBMC treats those initializers as possibly throwing NullPointerException (probably the
  `StandardCharsets`/`Charset` stub), and the proof is refused by the harness's own `catch` clauses naming
  NullPointerException/Error. **Needs**: whoever owns the native/JBMC-defect stream to decide whether those
  initializers can really throw (a model of the charset constants, or the defect check recognising that no path
  reaches the throw, as the gap preflight now does for stubs), or the job to use `--engine auto`. Then resubmit.
  Logs: `verification/results/20261108-024648-vf-015-example-109-revisited-hex-todigit/logs/5-*.log`. Stays open.
- **2026-12-13 · Step 5 remains open under auto.** The [first job](results/2026/12/13/20261213-144700-backlog-13-hex-ascii-72189fff/result.json)
  stopped before compilation. Its partial mirror lacked 64 Java blobs per side. The [linked correction](results/2026/12/13/20261213-192542-example-109-strict-ascii-check-from-comp-5df886e28cb4/result.json)
  read the same two trees from the complete local mirror. Both the checked-exception harness (source and class)
  and the relocated old Hex class [matched the archived digests](experiments/proof-backlog-sweep/hex/runs/20261213-192542-example-109-strict-ascii-check-from-comp-5df886e28cb4/receipt.json).
  The [strict verdict](experiments/proof-backlog-sweep/hex/runs/20261213-192542-example-109-strict-ascii-check-from-comp-5df886e28cb4/outcome.json)
  is **unverifiable** for ASCII and every signed int index. Native stopped on the nonconstant
  `StandardCharsets.UTF_16` read. JBMC 6.11.0 checked two properties at unwind 16 and array bound 8,
  but the qualifier refused the four throwing initializers in CharEncoding and Hex across the two revisions.
  No assumption was added. The earlier steps 3 and 4 stand with their replay limitations.
  The one auto attempt is spent. Reopen only after the checker can model the relevant charset initialization
  or prove the exceptional paths unreachable under the [same registration](experiments/proof-backlog-sweep/hex/registration.json).

### VF-144: a hard kill in the middle of a landing could block every later one

- **Status**: closed 2026-12-23 by the commit that adds this entry.
- **Raised**: 2026-12-23 on `claude-vm`, by the tests for how ITL should take part in landings. No sign of it in the maintenance log.
- **Found**:
  - Git writes a lock file for each ref of a landing, then moves the line, the receipt and the journal one after another. A hard kill in between left the lock files behind, or the line ahead of its journal. After that every landing failed. The message recommended reconciling, and `writer reconcile` stopped with the same error.
  - Possible causes are `kill -9`, running out of memory, a power loss, and the writer's own limit of 120 seconds for a Git call.
  - In throwaway repositories with the real code, 99 of 105 such kills blocked all later landings. The step takes about 14 ms per landing, so it was unlikely.
  - Saving a request had the same gap. It could leave out the ref that says whose work a commit is.
- **Fixed by**: the writer saves the step before Git starts, and the next holder of the writer lock finishes or drops it. Git inherits the lock, so nobody gets in while it still runs. None of 231 kills blocked anything, and a kill at every single point is repaired ([tests](../llm-dlc/tools/test_writer_recovery.py)). This costs about 20 ms per landing.
- **Followed up 2026-12-23**: recovery judged a lock file by its age alone, so after ten seconds it could delete the lock of a living Git process. That process then failed, and its update was lost. Two reviews found this in throwaway repositories. Now a lock stays, however old it is, if it was there before the step was saved or has another value in it than the step writes ([test](../llm-dlc/tools/test_writer_recovery.py), `test_recovery_leaves_the_locks_of_other_processes_alone`).
- **Followed up again 2026-12-23**: recovery and the maintenance service also swept the empty locks of all other attempts under `ended/`. That could delete the lock of a living Git process, and one unreadable file there blocked every landing after an interrupted one. The sweep is gone, because a change clears the names it writes anyway (`test_a_landing_leaves_the_locks_of_other_attempts_alone`).
- **Also fixed 2026-12-23**: the publication guard changed its ref and checked the line without the writer lock, so its step wasn't saved. A hard kill there left the line locked, and nothing could land any more. The guard has only run in rehearsals so far. It takes the writer lock now ([test](../llm-dlc/tools/test_publication_guard.py), `test_a_killed_git_blocks_neither_the_next_landing_nor_the_guard`).
- **Not covered**:
  - A lock that another Git process takes on a writer ref after the step was saved when it is empty (checks or deletes) or writes the same object ID, so nothing tells it from the step's own. Change the refs under `refs/itl/writer/v1/` only with the writer's lock.
  - A lock that a dead process left before the step now stays too. Landings then stop with Git's message, which names the file. Delete it by hand once no Git process is running.
  - Deleting refs (`writer gc`, rollback) keeps Git's plain transaction. After a kill there, leftover lock files have to be deleted by hand. Both run by hand while the writer is paused.
  - A real power loss wasn't tested. Git and the writer both write to disk before anything moves.

### VF-141: commits through the writer had stopped archiving the private run records

- **Status**: closed 2026-12-23 by the commit that adds this entry.
- **Raised**: 2026-12-23 on `claude-vm`, by the inventory for moving every action to ITL.
- **Found**: only `sync.py sync` called `seal_run_records`, and commits stopped running a sync when the writer took over on 13 December. The newest archived record was from 15:08Z that day. Since then 1,302 files had changed in the integration checkout and about 1,700 in the Boot workspace. All were still on disk. No check or alert had noticed.
- **Fixed by**: `sync.py commit` and the hook for a plain `jj commit` archive the records of their own workspace again, once the commit is made ([test](../llm-dlc/tools/test_writer_unblock.py)). The backlog of 3,053 records (395 MB) went into the archive on 23 December.
- **Not covered**: nothing would notice if the archiving stopped again. The ITL parity work should compare every effect of the old and the new side, not only their decisions.

### VF-125: three job-output folders sit at the repository root, and the examples table lists the oldest examples first; housekeeping for later

- **Status**: closed 2026-12-09. Moved `runtime-calibration/`, `runtime-mutant/` and `runtime-upstream/` to `verification/example-targets-runtime/{calibration,mutant,upstream}` (updating the two relative paths in `mutant/attempt/slice.json` and documenting the move in `verification/README.md`), added a stray top-level directory warning to `sync.py check` (`stray_root_folders` in `llm-dlc/tools/sync_commands/check.py`, with unit test in `test_agy.py`), and updated `examples/tools/build.py` to render `examples/README.md` (All examples and Examples by tag) newest-first (re-rendered with `--index-only`, with unit test in `test_build.py`).
- **Raised**: 2026-12-07 on `claude-vm`, by the user, written by the advisor session. No verification job was submitted.
- **Found**:
  1. **Three folders at the repository root are the outputs of three verification jobs from 2026-11-14**, from the example-targets runtime brief ([`example-targets-runtime.md`](../llm-dlc/loops/example-targets-runtime.md)): `runtime-calibration/` (211 files, R3: `run_verifier` calibration on the fixture's proof tasks, job `20261114-164239-example-targets-runtime-r3-after-vf-024`), `runtime-mutant/` (54 files, R2: the constructed-mutant route, `20261114-180443-example-targets-runtime-r2-a-constructed`) and `runtime-upstream/` (91 files, R2: the upstream-build route, `20261114-170353-...` and its rerun `20261114-174017-...`). The job format of the time collected outputs at the repository root. Beside `ARCHITECTURE.md`, `examples/`, `jobs/`, `lib/`, `llm-dlc/` and `verification/`, they read as top-level parts of the product, and a first-time reader takes the wrong impression from them. What names their paths today: files inside them (`runtime-upstream/attempt/prepare/after/prepared.json`, `runtime-mutant/attempt/slice.json`, `runtime-mutant/attempt/controls/controls.json`); those jobs' records (`verification/results/<job>/result.json`, `changes.diff`, `logs/`, and the copies under `verification/.state/runs/`); two brief pages' history (`llm-dlc/loops/example-targets.md`, `example-targets-runtime.md`, at VF-025); and published traces, which nobody edits.
  2. **The table of all examples in [`examples/README.md`](../examples/README.md#all-examples) lists 001 first and 651 last.** It is generated by `examples/tools/build.py` from each `example.json`, in number order. The recent examples (real-world changes to published libraries, the concurrency proofs) are the stronger ones, and a reader meets the constructed early ones first. `example.json` has no date: the example number is the order they were made in.
- **Needs** (the user decides 1 before anyone moves anything; a housekeeping brief or a small session does the rest):
  1. **Where the folders go.** The advisor proposes `verification/example-targets-runtime/`, with `calibration/`, `mutant/` and `upstream/` under it. `verification/` already keeps a campaign's artifacts in a folder named for it (`beyond-jbmc/`, `blind-caller/`, `external-upgrades/`, `kernel-recovery/`), and its page says it holds "the historical jobs and results". The other choice, each folder inside its job's result folder (`verification/results/<job>/outputs/`), splits `runtime-upstream` across two jobs, and leaves the three harder to find as one piece of work.
  2. **The move:** `jj` moves the folders whole. Then update the paths in the files inside them, and say the move in `verification/README.md`'s layout, with the old root paths. Leave the jobs' sealed records and the brief pages' history as they are: they say where the files were when they ran. Traces are never edited.
  3. **That it cannot recur:** confirm that today's pipeline writes a job's outputs under `verification/.state/runs/<id>/outputs/` and never at the root. Then have `sync.py check` warn on a new top-level folder that is not on a short list (`examples`, `jobs`, `lib`, `llm-dlc`, `verification`), with its reason.
  4. **The table newest first:** have `examples/tools/build.py` write the rows of "All examples" in descending example number. Re-render with `python3 examples/tools/build.py --render-only`, and change the table's lead-in sentence to say the order. Look at the tag tables under "Examples by tag" and each subject system's row too, which list example numbers, so the page reads one way throughout.
- **Tracked in**: nothing else yet. More housekeeping items join this entry as the user names them.
- **Closes when**: the root holds no job output (only `ARCHITECTURE.md`, `CLAUDE.md`, `README.md`, the licences and the five parts), `check` warns on a new stray folder, and the examples page lists the newest example first.

### VF-114: putting an approved value back into a log that is already published: declined, not built

- **Status**: decided, 2026-12-05, by the user: declined. Nothing is built. A published log keeps its markers, and an approval reaches only logs sealed afterwards or sealed and not uploaded yet, as policy 10 does now. The cost below (every touched log read whole again, uploaded and verified again, a second name, a relation carried by later receipts) is not worth the readability it buys. If readability of particular published logs is wanted later, the shape under *If it is wanted* is the starting point, as a new entry. (The brief [`in-the-loop-redact-by-default-brief.md`](../llm-dlc/loops/in-the-loop-redact-by-default-brief.md) left it out: "it is expensive".)
- **Raised**: 2026-12-04 by the redact-by-default work (VF-115).
- **Found**: since redaction policy 10 a value of a review kind is a marker in a log unless a person approved it first. An approval reaches every log sealed afterwards and every log that is sealed and not uploaded yet (it is sealed again before its upload). It does not reach a log that is already published: that log keeps `[REDACTED:kind#id]` where the value stood. Nothing is lost by it but readability, and it is permanent: a log's name is the hash of its bytes, the bucket never writes over a name, the commits of `main` name logs by that hash in their `LLM-Trace` lines, and a promotion's receipt is an annotated tag. So "republishing" can only mean publishing a second log under a second name and recording that the first is to be read as the second, which is the relation a log sealed again before its upload already has (`resealed` in a manifest, a publication fact and a receipt).
- **What it would take**, for one approval after publication:
  1. *Find the logs.* The scan cache holds each stored log's markers by id, so the logs that hold a marker are found without reading them, on a machine that stores them. A workspace that does not store a log takes it from the private archive (ordinary class) or the CDN.
  2. *Put the value back.* `Rules.resealed` does it for any log, given the approval. It needs nothing else for a value approved on any machine, since an approval is of the value and the marker's id is recomputed under this machine's key; a log sealed on a machine whose key is gone cannot be restored at all.
  3. *Read the result again* under the rules in force, whole, before it goes anywhere: a value put back can complete something the redactor removes. This is the expensive step: about as long as sealing the log was.
  4. *Seal it in the private archive, upload it, verify it from the served address*, as a promotion's publication does now.
  5. *Record the relation where a reader looks.* A log published at promotion A and restored after it is named in A's receipt, which cannot change: the relation would go into the publication facts, into a manifest change committed on `develop`, and into the receipt of the next promotion, so a reader holding only A's tag would still be sent to the marked log. The session's summary and the index would link the restored log after a render.
  6. *Decide what happens to the first log.* Left in place, both are public, and the cost is storage. Taken down, it is a withdrawal (`unpublish`), which is a person's, purges the CDN, and breaks every address already cited.
- **What makes it expensive**: one approval can touch many logs (a section number, a registry's address, a tool's cache path recur across the sessions of a campaign), each read whole a second time, each uploaded and verified a second time, each with a second archive record, and the whole repeated at every later approval of another value in the same log, which makes a third name. The promotion of 2026-12-02 named 1,088 traces; a campaign's logs run to several megabytes each.
- **If it is wanted**: build it as a person's command for named logs (`sync.py republish SESSION SHA256`, or `--since DATE`), additive only (the first log stays), batched so that a log is restored once for all the approvals outstanding, and carried by the next promotion's receipt. Not as something an approval sets off by itself.
- **Needs**: nothing.
- **Closes when**: closed: declined here on 2026-12-05.

### VF-111: a review's publication fails to format a queued job that has no status reason

- **Status**: closed 2026-12-09. `project_pr.public_reason()` now accepts `None` (`reason or ""`) so queued jobs without a status reason format cleanly without failing publication, covered by `test_public_reason_accepts_none_and_strips_signed_queries` in `llm-dlc/tools/test_project_routing.py`.
- **Raised**: 2026-12-04 by the brief queue's watcher, from jsoup #2615's domain run (`pr-jsoup-2615-cc9e90192da1-brief`), whose summary says the first publication attempt "exposed a formatter error when a queued job had no status reason" and that publication succeeded once the job was collected. The attempt is kept in the case's `publication-attempts/queued.json`.
- **Needs**: `brief_queue.py project-publish` (or what renders its job lines) to render a job that is still queued and carries no reason, with a unit test of that row.
- **Closes when**: publishing a case with a queued, reasonless job renders the job as queued instead of failing.

### VF-109: an allow-list proposal made inside a Proof Workflow phase cannot land, and the phase holds its slot

- **Status**: closed 2026-12-04: decided by the user (option a, relayed to the brief queue's watcher by the advisor session `in-the-loop-0b`) and done. A landing accepts an `llm-dlc/allowlist.json` change that only adds `proposed` entries, every existing entry and the document's other fields unchanged; approving stays the user's. The advisor's change `wlqwysll` (`assembly_records.only_proposals_added`, with a test of one accepted addition and nine refusals) landed at 09:20Z; the next `brief_queue.py next --finish` landed both refused generates as they were (Commons Collections #731's `ytowlnqu`, jsoup #2595's `rnxxpwrx`) and freed their phases. The user approved the 108 open proposals at their terminal (`xxxunlxl`), these 106 among them. Since redaction policy 10 (the same day, VF-115) the cause is gone: a value of a review kind is redacted at sealing and a phase has nothing to propose; the replay of jsoup #2595's log lands a stand-in phase with 105 markers and no allow-list change.
- **Raised**: 2026-12-04 by the brief queue's watcher: `brief_queue.py next --finish pr-commons-collect-731-1393bc51f5f3-generate …` was refused with "cannot land llm-dlc/allowlist.json directly; keep the source patch and base in verification/projects/apache/commons-collections/731/…/proposals/".
- **Found**: the generate run (Codex, session `28782bf6`) wrote a complete brief (`vmlswonz`, one PR, seven claims) and then proposed a finding in its own log for the allow list, as `CLAUDE.md` asks of any agent: `sync.py allow propose 268019a9` ("long-token", `pr7…st`, 42 characters: the basename of the cached parent test source for PR 731), which commits `llm-dlc/allowlist.json` itself (`ytowlnqu`). `assembly_records.phase_outputs` admits no path outside the case, its setup, its brief files, traces and decisions, so the land is refused as a whole. The phase stays open in the assembly ledger (`pr-commons-collect-731-1393bc51f5f3-generate`, reserved 1200 cents), holding one of the line's session slots while seven entries wait for capacity. The proposal itself decides nothing: it is a `warn` until a person approves it. A second case at 08:26Z: `pr-jsoup-2595-a2efbe9387fa-generate` wrote a complete brief (`vmxtlvso`) and proposed 105 log findings in one commit (`rnxxpwrx`), all `public-ip`, all the dotted section numbers of the HTML Standard's parsing contents (`13.2.5.1` and the like) read as addresses; 105 added `proposed` entries, no approved entry changed; its land is refused the same way. Each such phase stays open: at 08:30Z five phases were open, two of them these refused generates, and the line reported `session capacity`, so every further generate run that proposes its own log findings takes one more slot until none is left.
- **Needs**: a decision on one of: a phase may land an `allowlist.json` change that only adds `proposed` entries (every `approved` entry unchanged, as the merge exception of 2026-11-14 in `CLAUDE.md` allows), checked by the landing; or a phase's proposals go through the case's `proposals/` and the watcher re-proposes them on the line with their reasons; or the generate prompt says to leave allow-list proposals to the watcher. Meanwhile Commons Collections #731 is blocked at its generate landing, which is its first attempt's row in `java-pr-proof-transfer-20`.
- **Since** (2026-12-04, `in-the-loop-proof-workflow-operations`): whatever a landing is refused for, the phase no longer holds its slot. The dispatcher frees it in the same call, closes the phase at what its turns cost, marks it as awaiting a decision and sets the entry aside in the dead-letter list with the refusal's words (`test_wave_operations.BlocksAndRefusals`); `brief_queue.py release NAME`, a person's, or a landing on the line that removes the reason, brings it back.
- **Closes when**: the brief lands and the proposal reaches the line in whichever form is chosen.

### VF-106: a run's new door form fails its own task jobs until it lands, with no traceback to say why

- **Status**: the runner compatibility and diagnostic work is verified. The exact Jackson replay passed. The earlier session-tools replay exited 1 for the independent concurrent-writer finding VF-107. Its repaired guard passed the later strict replay.
- **Replay evidence**: On the old runner, `20261203-224500-proof-campaign-repla-jackson-dataformats-2e36f326` errored before its first step. The level-4 replay `20261204-033040-jackson-dataformats-binary-905-landed-te` passed, with 14 JUnit cases. The first two session-tools receipts, `20261203-234019-proof-campaign-replay-a-run-of-the-sessi-70054e4c6eb0` and `20261203-235342-proof-campaign-replay-a-run-of-the-sessi-70054e4c6eb0`, counted zero. Re-reading those logs and `20261204-033057-proof-campaign-replay-a-test-run-leaves-70054e4c6eb0` gives 47 files, 880 reported cases, 878 executed and two skipped. The last process actually failed its cleanliness assertion. [Compatibility attempts](experiments/pr-consumer-evidence/runner-attempts.json)
- **Raised**: 2026-12-04 by the brief queue's watcher, during `in-the-loop-proof-campaign-fast-follow` (vm-1): task job `20261203-224500-proof-campaign-repla-jackson-dataformats-2e36f326` ended `error` with "the pipeline failed: KeyError: 'path'" and every required output `never-reached`, 34 s after starting, although its resolution `20261204-000632-resolve-49ab5418b7bd-jackson-dataformats` had passed.
- **Found**: the operation `verification/readiness/49ab5418b7bd….json` names a door entry of a form the run added on its own line (`jobs/door.py`, `jobs/readiness.py` in the workspace foundation-domain-streams): `door.held` = `{"layout": "maven", "read": <a produced tree among the reads>, "owns": true}`, a prepared tree beside the base. The resolution passed because its step runs the job's source commit, with the run's code. The task's no-network run is set up by the runner, which runs the default line's code, where `door.held_file` reads `held["path"]`: hence the KeyError. Nothing kept the traceback (not the result, the attempt record or `runner.log`), so the agent sees one line and has to guess. A second case of the same skew: the run taught `jobs/evidence.py` to read the repository's own test runner's lines (`oroqwspo`, `0757e1b09a33`), and `20261203-235342-proof-campaign-replay-a-run-of-the-sessi-70054e4c6eb0`, run at that very commit, still failed with "0 test(s) executed, and the step promised at least 700" although its log shows 47 of 47 test files passed: the runner judged it with the default line's `evidence.py`.
- **Resolution**: A stamped readiness capability or explicitly selected test reader holds work until a compatible runner is available. Results and individual attempts identify the job source and the actual preparation and interpretation code. Unexpected failures retain a stage and a public structural traceback. An old unstamped job keeps its original requirements.
- **Remaining**: VF-107 closed with a clean strict session-tools replay and independent-writer controls. The historical receipts retain their original status.

### VF-099: restore proof inputs by key and budget disk through collection

- **Status**: verified on the current-drive pilot, 2026-12-09. A cold archive restore reproduced the Spring Boot T05.4 parent and fix. Missing and corrupt objects withheld publication. The runner kept attempt, scratch and collection holds, and the disposable capacity controls deferred and resumed on byte and inode budgets. Production admission stays report-only. [Evaluation](../llm-dlc/loops/in-the-loop-proof-storage-current-drive-brief-results.md) · [Lifecycle receipt](storage/current-drive/final-lifecycle.json)
- **Raised**: 2026-12-01 from the proof VM storage review. VF-097 item 1 records the drops in free space during two setup waves. VF-070 item 10 records how later replays depend on older campaign caches.
- **Found**: The VM had 100 locally present readiness bundles. Their receipts listed 20.4 GiB of files comprising 4.6 GiB of distinct content by SHA-256. The readiness store checks bundles at a local path. The private originals archive already supports verified restores by occurrence. The assembly scheduler can reserve spool space, with a default request of 1 GiB per job. That allowance does not describe the peak space needed to restore inputs, unpack them, build, seal outputs and collect a result. [Readiness store](../jobs/readiness.py) · [Original outputs](../llm-dlc/specification.md#original-outputs) · [Assembly capacity](../jobs/assembly_capacity.py)
- **Needs**: Map a pinned operation to a private archive receipt and a manifest covering the source, toolchain, dependencies and declared inputs outside the bundle. Verify the upload by reading it back. Restore by key and check the manifest before the offline job starts. Share identical bytes within each access class and evict only verified, unpinned cache entries. Measure disk use through collection, including outstanding reservations, actual peak use and bytes retained. Trial a free-space floor and recovery target in report-only mode before enforcing admission. The proposed 64 GiB floor and 96 GiB recovery target are calibration points for this VM. A hard ceiling would also require an enforced limit on proof writes.
- **Closes when**: In a fresh workspace with an empty cache and the old campaign paths unavailable, a real Spring proof restores by key and reproduces its registered observation offline. A missing or corrupt object identifies the input that blocks replay. On a mixed concurrent run, the runner accounts for overlapping allocations, defers work before the floor is breached and resumes after space recovers. Active jobs, uncollected evidence and scratch awaiting VF-098 review stay pinned.

### VF-098: review proof scratch for reusable lessons before releasing it

- **Status**: verified on the current-drive pilot, 2026-12-09. The producer and reviewer kept the failed and successful T05 records as review groups. The T06 case found their lesson by symptom and opened the supporting evidence. The two reviewed groups each had 8,192 exclusive bytes eligible for release. Unreviewed scratch stayed held in the headroom trial. [Evaluation](../llm-dlc/loops/in-the-loop-proof-storage-current-drive-brief-results.md) · [Lifecycle receipt](storage/current-drive/final-lifecycle.json)
- **Raised**: 2026-12-01 from the proof VM storage review. Readiness work held 70.4 GiB in scratch. Separately, three session scratch roots held 49,672 equivalence and 7,801 property work directories. VF-036 records how implicit verifier directories accumulate. VF-058 records a cleanup that broke 1,025 classpath references.
- **Found**: A one-off harness, a failed probe or a workaround can explain how to approach another case. A directory name and byte count tell the reviewer little about that use. Spring Boot T05.4 illustrates the distinction. The parent printed 31 bytes, threw an exception and left the destination absent. A caller that caught only the exception lost the diagnostic. Capturing all three observations in the same invocation was useful beyond that case. Project hints already give a later proof somewhere to look for such lessons. [T05 measurements](merged-pr-links/t01-t10/measurements/T05.json) · [Project hints](../llm-dlc/project-proof.md#worker-handoff)
- **Needs**: At the end of a proof, have the agent record what failed, what worked and when another case should try it, with the smallest supporting diff, probe or receipt. Before cleanup, have the watcher review the inventory. Put a case-specific lesson in the example notes or project hints and carry a general one into a product finding or regression test. Review generated files as a group. For anything unexplained or still referenced, record an owner and reason to keep it.
- **Closes when**: Pilot the review on one successful proof and one failed or retried proof. A reviewer of an adjacent case can find a recorded lesson by symptom, open its evidence and judge where it applies. For both proofs, a cleanup dry run shows the reviewed groups eligible for release, their estimated bytes and the reason each remaining group stays. Unreviewed scratch stays pinned even under disk pressure.

### VF-074: the README's table of sessions shows finished sessions as open, and long-running sessions under their first topic

- **Retired (2026-11-27, change `kkkqupww`):** this entry names `run-brief`, which is no longer in the repository. See [`llm-dlc/retired.md#multi-agent-brief`](../llm-dlc/retired.md#multi-agent-brief) for what replaced it and the last commit that has it.
- **Status**: settled 2026-11-27 by `qlssntwx`, merged at the user's request: a rendering sync ends idle sessions, and standing sessions have their own table (both shown after the merge). Earlier: open (the user, 2026-11-27).
  - **The scope:** both problems, plus cleaning up the rows already affected.
  - **Numbering:** VF-073 stays reserved for the user's reopening of VF-058.
- **Raised**: 2026-11-27 by the advisor session, at the user's request, on develop `a380879e6426`.
- **Found**:
  - **Finished sessions marked open:** the generated table in `llm-dlc/README.md` (between the `index:begin` and `index:end` lines) marks 15 sessions `open`. Two of them really are still running. The other 13 ended between 2026-11-06 and 2026-11-27.
  - **Why the status sticks:**
    - **The rule:** `sync.py` sets a session's status when it syncs it. A transcript written less than `LIVE_SECONDS` (600 s) before is `open`; anything older is `ended`.
    - **How a session's last sync happens:** a session that ran in another jj workspace is last synced by that workspace's commits. Its final commit comes while it is still running, so its manifest says `open`, and that is the manifest the merge brings to develop.
    - **Why nothing corrects it:** the default workspace syncs only the transcripts of its own Claude Code project folder (`claude_project_dir()`, `session_transcripts()`; `transcript_of()` looks nowhere else) and its Codex rollouts. It never reads those sessions again, so nothing marks them `ended`.
  - **The 13 stale rows, by where their transcripts are:**

    | Session | Folder | Last written |
    |---|---|---|
    | `e73cfdaf`, the S01-S50 setup run | foundation-domain-streams | 11-27 12:45 |
    | `b9b56f5e` | dlc-plumbing | 11-21 22:19 |
    | `f28025bc` | domain-advances-preservation | 11-18 03:22 |
    | `f8bc7b54` | domain-advances-challenge | 11-18 02:06 |
    | `9896d870` | domain-advances-state | 11-18 00:13 |
    | `7ece8184` | domain-advances-evidence | 11-17 17:07 |
    | `4a47a539` "Recent sessions summary" | stream-conductor | 11-14 21:50 |
    | `3bb5a1f4` "Application-core feature streams exiting early" | example-targets-runtime | 11-14 18:25 |
    | `aa238023` "Multi agent feature stream run" | application-core-reuse | 11-08 11:57 |
    | `a8cc612f` | cleanup-jbmc | 11-07 21:29 |
    | `750c8a36` "Next multi-stream loop draft" | heap | 11-07 12:21 |
    | `7b8a1d3b` "Feature loop run review actions" | jbmc | 11-07 00:11 |
    | `0e86a358` "setup-repo-on-ryzen-machine" | none on this machine: it came from another one | 11-06 |

    Several of those workspaces no longer exist, but their transcripts are still under `~/.claude/projects/`.
  - **Long-running sessions under their first topic:** the two sessions that really are open are standing sessions, continued for days.
    - **The advisor** (`e61d882b`) is titled "/run-brief invocation options". It started 2026-11-17.
    - **The queue's watcher** (`6c5c7798`) is titled "Moonshot loop status". It started 2026-11-15.

    A row's title comes from the session's start, so a reader can't tell what these sessions are now, or that they are meant to stay open.
- **Needs**:
  1. **A status that stays true.** When syncing, find sessions whose manifest says `open` but whose last activity is older than `LIVE_SECONDS`, and mark them `ended`. Do this for every Claude Code project folder of this repository's workspaces, not only the current one.
     - **Where the transcript still exists:** re-render the session from it, through `sync.py` as any session is rendered, never by editing `llm-dlc/traces/` by hand.
     - **Where it doesn't (`0e86a358`):** go by the stored log and the manifest's own last activity.
  2. **Clean up the 13 rows above** with that same code, in one commit through `sync.py commit`. The README table and those sessions' generated files are rewritten. Report any redaction finding the re-render raises, as for any log.
  3. **Show the standing sessions apart from the ordinary rows (the user's direction).** The advisor and the queue's watcher belong in a list of their own beside the table, under their roles, rather than among the ordinary rows with first-topic titles. That list shows each one's role, when it started, and that it is meant to stay open.
     - **Recording a role:** either an explicit role, recorded by a command a person or watcher runs, or one derived from the run records (the queue's watcher session, `brief_queue.py` defaults).
     - **Ending a role:** a session that stops holding its role returns to the ordinary table.
  4. **A test for each:**
     - a session synced while live in another workspace's folder is shown `ended` once it is idle;
     - a standing session is listed under its role and not as an ordinary row.
- **Tracked in**: the advisor's backlog (item 11).
- **Closes when**: no session idle for longer than `LIVE_SECONDS` is `open` in the table, the 13 rows above read `ended`, and the advisor and the watcher appear under their roles.

### VF-032: the default test run at `76862913606e` failed one test, `test_runtime.py` (the environment of a verifier run), because `JVMCONTRACT_JBMC_MEMORY_MB` is passed through

- **Status**: closed by job `20261116-232054-default-test-run-at-qnmttuprxxym` (at `73542e073f35`, 2026-11-16, `vm-1`): the default run passed under the runner, 49 of 49 files, 14m32s
- **Raised**: 2026-11-16 on `vm-1`, job `20261116-224337-default-test-run-at-yooukqwllnmu` at `76862913606e`. A first
  attempt of the same job was cancelled at 10 min when my own background command hit its time limit; the rerun is the
  one recorded.
- **Found**: 48 of 49 default-tier files passed (all Rust suites and the other Python tests ok). `examples/tools/targets/test_runtime.py`
  failed 1 of 73 tests, `VerifierTest.test_a_property_runs_on_the_original_artifact_alone_with_the_plans_engine_gaps_and_bounds`
  (line 1276): the verifier's environment holds `JVMCONTRACT_JBMC_MEMORY_MB`, which the test's expected set
  `{LANG, LC_ALL, TZ, JAVA_HOME, PATH, JVMCONTRACT_JAVA_OPTS}` does not list. `runtime.py:1421` has
  `VERIFIER_PASS = ("JVMCONTRACT_JBMC_MEMORY_MB", "JVMCONTRACT_JAVA_OPTS")`, so the variable is passed through when the
  caller's environment has it; the runner's job environment sets it, a plain shell evidently does not. Either the test
  should exclude it as it does `LC_CTYPE`, or clear it from the environment. I did not change the test.
- **Needs**: the owner of `examples/tools/targets/` (the prove-examples loop) to make the test independent of the
  caller's `JVMCONTRACT_JBMC_MEMORY_MB`.
- **Tracked in**: `verification/results/20261116-224337-default-test-run-at-yooukqwllnmu/logs/1-default-tests.log`.
- **Closes when**: the default test run job passes unchanged under the runner.

### VF-030: the proof-tier job after example 286's engine changes stopped at `heap.rs`, so the tests after it and every Python proof test never ran

- **Status**: closed by job `20261117-152112-the-rust-proof-tier-after-the-domain-adv` (at `9ec6e448674f`, passed 2026-11-17 on `vm-1`, 42m14s, peak 4.2 GiB): every ignored Rust test passed, none hidden by a failure; the Python half has no tests (Update 2026-11-17)
- **Raised**: 2026-11-16 on `vm-1`, job `20261115-234440-the-proof-tier-after-example-286-s-engin` at `8594e6b7adb1`
  (`lib/tools/test_costs.py run --tier proof`, 1h34m, peak 3.3 GiB).
- **Found**: `cargo test` stops at the first failing test binary. `heap.rs` failed (VF-018's three JBMC
  timeouts), and the binaries after it alphabetically and the Python proof-tier tests did not run. What ran and
  passed: `conformance.rs` (2 passed, 1228 s) and every earlier binary (nothing ignored in them). So the job's
  question, whether the engine changes made a proof-tier check that explores over 1024 paths slow or out of time,
  is answered only for `conformance` and `heap` (the heap failures are VF-018's, unchanged), not for the rest.
  The three example-286 jobs of the same commit passed as expected.
- **Needs**: the submitter (prove-examples loop) to resubmit the proof tier so that a failure doesn't hide the rest
  (cargo's `--no-fail-fast`, or one job per test file, with the three VF-018 tests excluded or expected to fail),
  and the Python proof tests as their own job. I did not change the job's steps myself.
- **Tracked in**: VF-018.
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): used as a control for the result's new blocks, and nothing was backfilled. A step skipped after a failing one is in `execution.skipped` with its reason and leaves the job `unfulfilled` (`skipped`); for a receipt of before, the blocks are computed by the reader and marked `derived`, and no receipt's status was rewritten, so a test after the failing step has no passing result it did not have.
- **Closes when**: a proof-tier job covering the binaries after `heap` and the Python proof tests passes at a commit
  with these engine changes.
- **Update 2026-11-16** (job `20261116-053833-the-proof-tier-after-example-287-s-engin`, at `26a42d401510`, passed on
  `vm-1`, 1h07m, peak 3.3 GiB): the Rust half is settled. Run with `--no-fail-fast` and VF-018's three tests skipped, every
  ignored Rust test passed (`conformance` 2, `heap` 6, `preparation` 1; no binary after `heap` has an ignored test left), none
  hidden by a failure, with example 287's engine changes. The Python proof-tier tests are still not covered: that job
  ran `cargo test` only. The entry stays open for them; the submitter should queue them as a job of their own.
- **Update 2026-11-17** (the domain-advances evidence stream, step 6): **the Python half was empty, and is settled.** No
  Python test is tagged `@cost("proof")`, now or at this entry's job (`8594e6b7adb1`: 787 unit and 70 tool rows in
  `lib/tests/costs.json`, none proof; today 1019 unit, 176 tool). The tag appears only in `test_costs.py`, `cost_tier.py`
  and the lint's own fixtures. That is why the estimate counts 0 Python proof tests, and
  `test_costs.py run --tier proof --only python` prints "python: no proof-tier tests" and runs nothing, so it was not
  queued. Every Python test, those that reach the verifier included, is in the default run. That run passed inline at
  the evidence line's head after the foundation's checker changes (tree `bc1caa8a8827`, 54 of 54). Python files tagged
  unit that start processes the inventory does not see are VF-035's. **The Rust half** is queued again for the checker
  changes since the last proof-tier jobs: the foundation's (`qkqpsmqk`: `bmc/mod.rs`, `bmc/strings.rs`, `property.rs`,
  `summary.rs`) and the evidence line's (`pairing.rs`, `statement.rs`, `observed.rs`, `classpath.rs`, `equivalence.rs`).
  Job `20261117-152112-the-rust-proof-tier-after-the-domain-adv` runs the whole tier with `--no-fail-fast`. It includes
  VF-018's three, since VF-018 is closed and they run the own checker under `auto --confirm`, and the seven tests
  `wvvtwkos` moved. **Closes when** that job passes. A failure there is a new finding about these changes, not this entry.
- **Closed** 2026-11-17 on `vm-1`: job `20261117-152112-the-rust-proof-tier-after-the-domain-adv` (at `9ec6e448674f`,
  the evidence line after the foundation's checker changes and its own pair and observation checks) passed in 42m14s, peak
  4.2 GiB (estimated 55 min, 8 GiB). `cargo test --release --no-fail-fast -- --ignored` ran 19 tests and all passed: the
  19 Rust rows `lib/tests/costs.json` marks ignored, none left out, VF-018's three heap tests and the seven `wvvtwkos`
  moved among them (`conformance` 2 in 1228 s, `heap` 9 in 370 s, `application_core` 2, `application_core_joint` 1, the
  TLC, compare and own-checker tests). So no proof-tier check got slower than its limit or changed its verdict with these
  changes, and with the Python half empty nothing is left.

### VF-023: under `--engine auto --confirm`, the own checker proves `listSizes` and `listChange` and JBMC refutes them with a witness the interpreter says holds

- **Status**: closed by job `20261108-141443-vf-023-rerun-the-conformance-corpus-unde` (at `13f3e9a0dac8`, passed 2026-11-08 on `vm-1`, 23m18s, peak 1.8 GiB: the `auto --confirm` conformance corpus step, after a JBMC refutation through a stub that doesn't reproduce was made no verdict under `--confirm`). Its one output, `lib/target/conformance-confirm.log`, was not applied (the file changed since the commit); it is a build log, so nothing is lost.
- **Raised**: 2026-11-08 on `vm-1`, job `20261108-070211-application-core-values-v2-step-1-the-co` (at `1fd394556a7c`).
- **Found**: step 1 (`conformance` corpus under `--engine jbmc` and `auto`) passed (661 s). Step 2
  (`cargo test --test conformance the_corpus_agrees_with_the_jvm_under_auto_confirm`, 1249 s, peak 1.7 GiB) failed at
  `lib/tests/conformance.rs:902` with 8 disagreements with the JVM, all on the two immutable-list models, each under
  `--gaps Strict` and `--gaps Assume`: `listSizes [assume n >= 1 && n <= 3; assert result == n * 10]` and
  `listChange [assume n == 0 || n == 8; assert result == 1]`. In both, the own checker (CaDiCaL) proves the property in
  0.0 s, while JBMC 6.11.0 refutes it with `listSizes(n=1)` / `listChange(n=0)`; the interpreter replay gives 10 and 1,
  where the property holds, so the witness is spurious (JBMC's list model disagrees with the interpreter and the own
  checker), not a real violation. The `auto` run reports "a violation the JVM does not reproduce: the harness holds"
  and `--confirm` reports "the engines disagree, neither verdict stands". The other 82 cases were fine.
- **Update 2026-11-08** (job `20261108-082244-vf-023-s-diagnosis-why-jbmc-refutes-that`, at `8ddb0f7417c6`, passed): the
  diagnosis probes (`one`, `oneAfterInit`, `two`: a one- and two-element `List.of` and the same after the model's
  static initializer) all verified under JBMC 6.11.0 in about 0.2 s each, as the JVM says (1 1 2). So the minimal
  probe does not reproduce the refutation; the cause is something the `listSizes`/`listChange` harnesses add (their
  `assume` over `n`, or the loop over the list). The job passing only means the probes ran; it does not close this entry.
- **Update 2026-11-08** (job `20261108-091002-vf-023-s-second-probe-which-ingredient-o`, at `ec45c5dd40a2`, passed in
  5.8 s: it only runs probes, so it does not close this entry): the cause is located. Every probe that calls
  `List.size()` or `List.isEmpty()` on the list is refuted under JBMC 6.11.0 with a witness the interpreter replays as
  holding: the corpus's `listSizes(n=1)` and `listChange(n=0)`, and the minimal `oneOrTwo`, `oneOrThree`, `emptyOrOne`
  and `changeNoSwitch`. Each reports a `jbmc gap`: `java.util.List.size()` (and `isEmpty()`) is JBMC's stub, "returns any
  int" / "either boolean", so the refutation is the stub's free value, not the list model (the list is built correctly,
  `List12` with its elements). Probes that never call `size()` (`oneAssumed`, `oneMadeFirst`, `oneThenSwitch`) are
  proved in 0.1-0.2 s. So the disagreement is the stub, not a wrong list model; the tool already notes the gap, but under
  `--engine auto --confirm` it still reports "the engines disagree, neither verdict stands" for the own checker's proof.
- **Update 2026-11-08** (job `20261108-093809-vf-023-s-third-probe-does-the-model-java`, at `b5fd6e150444`, passed in
  6.4 s: it only runs probes, so it does not close this entry): re-declaring `size()`/`isEmpty()`/`iterator()` in the
  model `java.util.List` (the "declared" variant) does **not** fix it. Outcomes are identical to the as-is model:
  `corpusSizes`, `corpusChange`, `oneOrTwo`, `oneOrThree`, `emptyOrOne` are each still refuted (0 proved, 1 not) and
  `oneAssumed` still proved, in both variants. The refuted ones still dispatch through the `List.size()` stub (call to
  `java.util.List.size` as a fallback branch beside the `ListN` and `List12` branches), so JBMC's stub free value remains
  the cause. Next idea for the values stream: make the stub unreachable (an exhaustive dispatch with no fallback branch),
  or treat a gap-only refutation that the interpreter replays as holding as "not a verdict" under `--confirm` instead of
  a disagreement.
- **Needs**: the values stream (application-core-values V2) decides whether the JBMC list model (or the witness
  replay) is at fault and fixes it, or marks these two cases as expected disagreements with a stated reason; then
  resubmits the job. I did not change the job.
- **Tracked in**: `llm-dlc/loops/application-core-values.md` (not edited by me).
- **Closes when**: the job's step 2 passes in a rerun unchanged.

### VF-022: `a_method_of_a_record_is_proved_on_its_components` asserts a harness text the O2 constructor-admission change replaced

- **Status**: closed by job `20261108-072230-application-core-objects-o2-lib-tests-in` (at `ac38d9c636f9`, passed 2026-11-08 on `vm-1`: `cargo test --test integration` with the assertion updated)
- **Raised**: 2026-11-08 on `vm-1`, jobs `20261108-063512-application-core-objects-o2-the-regressi` (at `d7330651d821`)
  and `20261108-064305-application-core-objects-o2-a-shrunk-wit` (at `ddf265db0e43`).
- **Found**: `cd lib && cargo test --test integration` gives 64 passed, 1 failed in both jobs (110 s and 119 s). The
  failing test is `a_method_of_a_record_is_proved_on_its_components`, at `lib/tests/integration.rs:1961`. Its verdict
  (`Verified`), domain and "behaves as before" assertions passed; the assertion that failed is on the generated
  statement text, which must contain `try { this_before = new before.fixtures.Backoff(...); this_after = new fixtures.Backoff(...); } catch (Throwable t) { return; }`.
  The statement now has two separate construction regions (`rejectedAfter` / `rejectedBefore`, `throw new AssertionError()`
  when only one rejects), so that string is no longer there. This looks like a stale test expectation from the
  `d7330651d821` change, not a wrong verdict. In the first job the 20 example steps (126-196) all passed with their
  expected verdicts. The shrinker job's other tests, and its stricter-oracle witnesses, were not reached as a failure:
  only this test failed, so the job's check on the shrunk witnesses held. I did not edit the test or the job.
- **Needs**: the objects stream updates the assertion at `integration.rs:1961` to the new construction text (or states
  it by what it must mean), and resubmits the integration-tests job.
- **Tracked in**: `llm-dlc/loops/application-core-acceptance.md` row O2 (not edited by me).
- **Closes when**: `cargo test --test integration` passes in a rerun of the O2 jobs' integration step.

### VF-018: JBMC doesn't finish within 600 s on four of H5's regression proofs over objects under a correspondence

- **Status**: closed by job `20261116-144006-vf-018-the-heap-proof-tier-under-jbmc-an` (see **Closed** below)
- **Raised**: 2026-11-07 on `vm-1`. Four of the heap stream's H5 jobs, each one ignored test of `lib/tests/heap.rs`
  under `--engine jbmc` and `auto --confirm`, each failed after about 22 minutes:
  - `20261107-080218-output-relations-under-a-correspondence` at `9b9c3a34`: `objects.Kernel#price` (`heap.rs:986`);
  - `20261107-083358-computed-input-equations-under-a-corresp` at `a405b89a`: `prices.Prices#total` (`heap.rs:1172`);
  - `20261107-092158-input-equations-that-read-a-primitive-pa` at `e7e61dbd`: `lines.Lines#reprice` (`heap.rs:1472`);
  - `20261107-115201-input-equations-that-read-another-object` at `0348f57c`: `orders.Orders#reprice` (`heap.rs:1685`).
- **Found**: each fails on its first JBMC run, with `Jbmc confirm=false after …: Unverifiable (expected Verified, on
  a JVM false)` and "JBMC did not finish within 600 s". The own checker proves each claim. JBMC gives no verdict,
  which is sound but not what the tests expect. The other four H5 jobs, over the same harness machinery, passed in
  2 to 6 minutes: `-085410`, `-104658`, `-112033` and `-121516`. Not read further: the harness JBMC is given (its
  size, the unwinding, how the correspondence's equations are encoded for it), or whether these proofs are simply
  beyond JBMC in 600 s.
- **Needs**: triage of one of the four as a quick job: JBMC on the generated harness with its statistics, and
  whether a smaller encoding (fewer objects, a tighter unwind, the equations as assumptions) lets it finish.
  - If the harness can be made tractable, do it, with the tests unchanged.
  - If not, the tests' expectation that JBMC agrees is the question. Accepting JBMC's timeout as no verdict would
    relax a check, so it is for the user to decide.

  For the cleanup loop's jbmc stream.
- **Tracked in**: [`llm-dlc/loops/cleanup-jbmc.md`](../llm-dlc/loops/cleanup-jbmc.md) (J3).
- **Closes when**: the four jobs, resubmitted unchanged at a fixing commit, pass; or the user decides the
  expectation, and the jobs pass under it.
- **Rerun with an 1800 s JBMC limit** 2026-11-07 on `vm-1`, at `cf2205fc56a3` (the four jobs
  `20261107-164356-vf-018-*`, 6 GiB limit each, peak 1.5 GiB): one passed, three failed alike.
  - `prices.Prices#total` passed: its test finished in 3185 s, so JBMC gave a verdict inside 1800 s (it is
    tractable, about 5 times slower than the 600 s default suggested).
  - `objects.Kernel#price` (`heap.rs:1070`), `lines.Lines#reprice` (`heap.rs:1570`) and `orders.Orders#reprice`
    (`heap.rs:1746`) failed after 3606 to 3688 s with "JBMC did not finish within 1800 s", `Unverifiable (expected
    Verified, on a JVM false)`. Tripling the limit did not help them, so a longer limit is not the way out for these
    three: the harness or its encoding needs triage, or the expectation is the user's decision, as above.
  - Memory was never the limit (peak 1.6 GiB of 6).
- **Decided** by the user on 2026-11-07: triage the harness, with the tests' expectation unchanged. A quick job runs
  JBMC on one of the three generated harnesses with its statistics, then on smaller encodings (fewer objects, a
  tighter unwind, the equations as assumptions). If one finishes, the harness generator adopts it and the three jobs
  are resubmitted unchanged.
- **Triage queued** 2026-11-07: job `20261107-224523-vf-018-triage-what-jbmc-is-given-for-h5` runs
  `verification/triage/vf018.sh` on `objects.Kernel#price`. It records the commands the test gives JBMC, measures the
  harness and goto program, and reruns the first proof with JBMC's statistics, as given and at `--unwind` 8, 4 and 2
  and with `--slice-formula`, 900 s each. The encoding to try next (fewer objects, the equations as assumptions)
  follows from where its time goes.
- **Triage ran** 2026-11-08 on `vm-1`: `20261107-224523-vf-018-triage-what-jbmc-is-given-for-h5` (at `8aac19618c9d`)
  passed (1h21m; its outputs `lib/target/vf018/summary.txt` and `proof-command.txt` were applied). What it shows for
  `objects.Kernel#price`: the harness is small (211 bytecode instructions over 2 methods, 12 KiB; goto program of
  3186 lines), symex takes 0.009 s and produces 518 steps and 1 VCC, and the formula is 18358 variables and 77108
  clauses. The solver, not the encoding of the program, is where the time goes: as given (`--unwind 16`), at
  `--unwind` 8, 4 and 2, and with `--slice-formula` (15753 variables, 76395 clauses), JBMC did not finish within
  900 s in any of the five runs, and the formula is the same size at every unwind, so the unwinding is not what
  makes it hard. **Needs**: the next triage is on what the 77k clauses are (JBMC's output with `--show-vcc`, or
  which equations of the correspondence are arithmetic that a SAT solver finds hard), and then fewer objects or
  the equations as assumptions, as the entry's plan says; the cleanup loop's jbmc stream. Still open.
- **Rerun** 2026-11-15 on `vm-1`: job `20261115-173209-object-comparisons-under-jbmc-and-auto-c` (at `18cfa9e637ef`,
  the proof tier of `lib/tests/heap.rs` under `--engine jbmc` and `auto --confirm`, 600 s JBMC limit) failed again in
  50m12s (peak 1.9 GiB): 5 passed, 4 failed (`the_computed_equations_…`, `the_other_object_reads_…`,
  `the_output_relations_…`, `the_parameter_reads_have_the_same_verdicts_under_jbmc_and_auto_confirm`), e.g.
  `objects.Kernel#price` and `lines.Lines#reprice` with "JBMC did not finish within 600 s". The same four as before,
  so nothing from the harness changes since has made them tractable. Log:
  `verification/results/20261115-173209-object-comparisons-under-jbmc-and-auto-c/logs/1-heap-proof-tier.log`. The
  moonshot (prove-examples loop) plans to diagnose it. Still open.
- **Rerun** 2026-11-16 on `vm-1`: job `20261115-234440-the-proof-tier-after-example-286-s-engin` (at `8594e6b7adb1`, the
  whole proof tier, 1800 s JBMC limit) failed in 1h34m at `lib/tests/heap.rs`: 6 passed, 3 failed, namely
  `the_output_relations_…` (`objects.Kernel#price`, `heap.rs:1178`), `the_parameter_reads_…` (`lines.Lines#reprice`,
  `heap.rs:1691`) and `the_other_object_reads_have_the_same_verdicts_under_jbmc_and_auto_confirm`
  (`orders.Orders#reprice`, `heap.rs:1871`), each "JBMC did not finish within 1800 s". The same three that failed at
  1800 s on 2026-11-07; `the_computed_equations_…` (`prices.Prices#total`) passed. Not caused by example 286's engine
  changes. Still open. See VF-030 for what this job did not run.
- **Diagnosed and changed** 2026-11-16 on `vm-1`, with the user. What the 77k clauses are: multiplications. Each
  of the three obligations relates products whose operands are equal only under the correspondence or a branch
  (`cents * quantity` in the old `price` against `quantity * cents` in the new; in `reprice`, the product of a
  conditional against the conditional of two products). JBMC's SAT backend builds every multiplication as a
  circuit of its own, so CaDiCaL has to rediscover each equality through two 64-bit multipliers. Probes on the
  retained harnesses (capped at 4 GiB and minutes, JBMC 6.11.0, Z3 5.3.3):
  - JBMC's formula for `lines.Lines#reprice`, written as SMT-LIB, has 4 products. Z3 gives no answer on it in 60 s.
    With a congruence lemma for every two of them (equal operands, in either order, give equal products: valid for
    any fixed-width multiplication), Z3 answers `unsat` at once.
  - With JBMC driving Z3 on that formula (`--external-smt2-solver`), JBMC reports every property of
    `objects.Kernel#price`, `lines.Lines#reprice` and `orders.Orders#reprice` proved, in 0.11 to 0.14 s each.
  - On their defect twins the same route makes JBMC stop on an invariant of its own
    (`json_goto_trace.cpp:122`): it can't write a trace as JSON from an SMT model. So the route can give proofs
    only, and a counterexample stays with JBMC's own solver, which finds these in 0.1 s.

  The change, in the tool and not in the tests or the harness: `lib/src/congruence.rs` and `jbmc::run`
  ([`lib/README.md`](../lib/README.md), "A second attempt for a JBMC run that has no verdict yet"). A run without
  a verdict after 30 s is held still, its formula is given to Z3 with the lemmas, and only a proof is taken; else
  the run goes on with the time it had. Through `jbmc::run`, `lines.Lines#reprice` was proved in 30.2 s (the
  attempt itself 0.2 s, 6 lemmas over 4 products), and its defect twin was refuted as before. No claim, bound or
  expectation changed. The prices test has proofs that are harder for Z3 too (`raise` 21 s with the lemmas,
  `raised` and `raise-relation` more than 30 s), so it may still need the longer limit. Job
  `20261116-144006-vf-018-the-heap-proof-tier-under-jbmc-an` runs the nine tests unchanged at the 600 s limit:
  the closing condition. Still open until it is in.
- **Closed** 2026-11-16 on `vm-1`: job `20261116-144006-vf-018-the-heap-proof-tier-under-jbmc-an` (at `d3db6d8bd8d2`,
  `cargo test --release --test heap -- --ignored`, nine tests unchanged at the default 600 s JBMC limit) passed:
  9 passed, 0 failed in 536 s of tests (job 11m52s, peak 2.0 GiB, estimated 1h30m and 4 GiB). That includes the
  three that failed at 1800 s (`objects.Kernel#price`, `lines.Lines#reprice`, `orders.Orders#reprice`) and the prices
  test. The second attempt on Z3 with congruence lemmas settles it. The estimate was about 7 times too long.

### VF-129: two published logs of session `2e359813…` hold a GitHub release download's Azure SAS signature, printed by curl's `%{url_effective}`

- **Status**: closed by user decision on 2026-12-08. The user accepted the expired download link in both published snapshots, which stay up: their prefixes are in `ACCEPTED_LOGS` in `sync.py`, and `check` now counts them as a note needing no action.
- **Raised**: 2026-12-08 on `claude-vm`, by the advisor session at the user's word. The user traced the origin. The watcher's check of the landing `ktwzrnls` (log adoption, which audits published inputs under the rules in force) showed two new warnings:
  `published log 4e63b53eff6e has unredacted ['signed-url'] and is not reviewed: withdraw it with unpublish --reason, or add it to ACCEPTED_LOGS in sync.py`, and the same for `762be10c5e09`.
- **Found**:
  - **What ran.** Session `2e359813-25c2-4259-888b-42d3a5f0eee6` ("JVM contract bytecode verification skill", 2026-11-01 21:47 to 11-02 00:48 UTC) ran a Bash command at 2026-11-01 23:50 UTC that ended with `curl -sIL -o /dev/null -w '%{http_code} %{url_effective}\n' https://github.com/tlaplus/tlaplus/releases/latest/download/tla2tools.jar`.
    - `%{url_effective}` prints the final URL after redirects.
    - GitHub sends a release download to `release-assets.githubusercontent.com` with a short-lived Azure SAS query attached, so the tool output held that URL, `sig=` and `jwt=` included.
    - The `sig=` value is what the `signed-url` rule catches.
  - **What it grants.** The link was GitHub's anonymous download credential for a public release asset, the TLA+ tools jar. GitHub issues it for a single redirect, and it expires shortly after. This is the same class as [VF-088](#vf-088-s3-presigned-urls-pass-the-redaction-rules-with-their-security-token-and-two-transcripts-hold-them): a storage host's short-lived download credential handed out on a redirect. VF-088's was S3 through `repo.spring.io`; this one is Azure through GitHub.
  - **Where.** Two published snapshots of that session's log are on the CDN: `4e63b53eff6e` (the one its summary links) and `762be10c5e09` (an earlier one).
  - **Why only now.** The snapshots were sealed and published on 2026-11-01/02, before the `signed-url` rule existed (added for VF-088 on 2026-11-29; it names Azure SAS `sig`). Log adoption, landed 2026-12-08, reads published inputs again under current rules, and `check` then began warning.
  - **Going forward.** A log sealed since 2026-11-29 has the `sig` value masked at sealing (`[REDACTED:signed-url]`, the parameter's name kept). The `jwt` rule matches a JWT value. So the same command run today leaves a marker, not a credential, and no rule or tool change is needed.
- **Decision**: the user's, on 2026-12-08, as for VF-088's links: keep the expired download credential of a public artifact rather than withdraw the logs. The other way `check` names, `sync.py unpublish --reason` for each, was not taken.

### VF-107: "a test run leaves nothing" counts another live session's transcript as the tests' doing

- **Status**: closed on 2026-12-08 by the private mount controls and the 73-suite strict replay.
- **Raised**: 2026-12-04 by the brief queue's watcher (vm-1): job `20261204-033057-proof-campaign-replay-a-test-run-leaves-70054e4c6eb0`, the fast follow's third submission of that replay and the first on a runner that reads its test runner's lines, failed with "step 1 ... exited 1" although every test passed ("default tier: 47 of 47 passed").
- **Found**: `lib/tools/tests_leave_nothing.py` reported "the test run left 2 file(s) changed where a commit looks": `~/.codex/sessions/2026/12/04/rollout-2026-12-04T05-16-03-01a23f7b-1faf-….jsonl` and `…-1fcb-….jsonl`. Both were created at 05:16:03, one second after the Proof Workflow's Codex run `pr-jackson-core-1698-e733eae1f0cd-generate` started (05:16:02), and that run was writing to them while the job ran (05:25:11 to 05:28:41). The tests did not touch them; the check compares the session folders before and after, so on a machine where other agents work it fails whenever one of them writes. With the assembly line running sessions beside the queue's jobs, that is most of the time.
- **Needs**: the check to tell the tests' writes from other sessions': for instance to leave out a transcript whose session was already live when the run began or belongs to a process outside the test run's tree, or to look at the tests' own home and the repository's trace files rather than the shared client folders. With a test of a concurrent writer.
- **Closes when**: the replay passes on a machine with a live session beside it.
- **Resolution**: The guard observes its process tree’s private client/state roots and the upper layer of its repository trace mount. A concurrent host transcript write and an externally adopted sealed log pass. A client write by the test or a deliberate manifest rewrite is reported. The real session-tools replay passed all 73 suites and left zero monitored writes after the Codex stand-ins were given fixture-owned directories. See the [measurement and regression controls](../lib/tests/feedback-study.md).

### VF-128: Maven cases use the newest Maven on the machine by a name sort, never the project's wrapper, so Flink and Ratis are withheld from transfer-10

- **Status**: closed 2026-12-07. In a separate setup on the original revisions, both projects reached the readiness level transfer-10 requested. Its historical withholds and Ratis's parent-side released-input judgment remain on record.
- **Verification**: Ratis built both sides offline with Maven 3.9.16. Flink ran 21 tests offline with zero failures, errors or skips on Maven 3.9.16. Each passed in one offline round. Flink first reproduced a second dependency failure with the original repository list; both pinned POMs explicitly name Red Hat GA for that Jackson artifact. Adding the repository to Flink's acceptance operation resolved it. [Ratis receipt](readiness/receipts/4c3f979915840ea3229a85a7fe0f2454bc3846fc7208d41eb9e8d5ad58498c62.json) · [Flink receipt](readiness/receipts/28d4f596937a08d33d14dff2351f124f22f19683be6b4e02f883c424ea837061.json)
- **Implementation**: `yyxwuskykszl` selects each revision's wrapper and sorts installed versions numerically for wrapperless projects. Re-expanding the ten original cases kept all ten JDK selections. Hadoop also declares a wrapper and selects its Maven 3.9.15 when newly expanded. The separate acceptance setup records the Maven distributions and their checksum sources. [Input lock](setups/vf128-wrapper-readiness/input-lock.json)
- **Raised**: 2026-12-07 on `claude-vm`, by the brief queue's watcher at the user's word, from the setup of [`in-the-loop-concurrency-transfer-10-brief.md`](../llm-dlc/loops/in-the-loop-concurrency-transfer-10-brief.md) (setup session 5b875a0a, judgment J13 in [its setup page](../llm-dlc/loops/in-the-loop-concurrency-transfer-10-brief-setup.md)).
- **Found**:
  1. **Two cases withheld.** The readiness resolutions of X1 Flink #29386 (`20261207-173201-resolve-cbd4a2699cf0-x1-flink-29386-buil`) and X3 Ratis #1617 (`20261207-173201-resolve-9e0bd7cbd53e-x3-ratis-1617-build`) failed while Maven 3.10.0 read the projects' build files, before anything compiled:
     - Flink: `'build.plugins.plugin.(groupId:artifactId)' must be unique but found duplicate declaration of plugin org.apache.maven.plugins:maven-dependency-plugin` in `flink-python/pom.xml`. Older Maven accepted it.
     - Ratis: the Develocity Maven extension fails in `afterProjectsRead` with `Guice/NullInjectedIntoNonNullable` (`pluginDescriptorCache`).

     Both projects name Maven 3.9.16 in their Maven wrapper. Flink's wrapper states its `distributionSha256Sum`.
  2. **Maven cases cannot follow a wrapper.** Gradle cases are given the distribution their revision's wrapper names (`gradle_tool` in `jobs/template.py`). Maven cases are given one Maven tree from the machine (`maven_tree`, `jobs/template.py:367`), and no profile can change it.
  3. **The tree is chosen by a name sort.** `maven_tree` takes the last of `sorted(folder.glob("*"))`. As text, `3.9.16` sorts after `3.10.0`, so putting a 3.9.16 tree on the machine would quietly switch every Maven case to it, not only these two.
- **Needs**:
  1. Maven cases take the Maven their revision's wrapper names, laid in the view with the publisher's checksum, as Gradle cases do. The machine's tree stays the fallback for a project without a wrapper.
  2. Versions compared as versions wherever the template picks the newest tool.
  3. A cheap test for each: a wrapper naming 3.9.16 beside a machine tree of 3.10.0, and the sort of `3.9.16` against `3.10.0`.
  4. Then Flink #29386 and Ratis #1617 set up again. They can join a later transfer round, or a resumption of the library (VF-127).
- **Tracked in**: the transfer-10 setup page (J13); the product backlog (#29).
- **Closes when**: a Maven case builds with the Maven its wrapper names, and the two cases reach readiness, or the user retires them.

### VF-095: show which build bytes changed, where missing traces live, and what a throwing call produced

- **Retired (2026-12-07, change `npoznkpt`):** this entry names `promote.py`, which is no longer in the repository. See [`llm-dlc/retired.md#The earlier promotion writer`](../llm-dlc/retired.md#The earlier promotion writer) for what replaced it and the last commit that has it.
- **Status**: closed 2026-12-01. The three changes are `wznknxkolyuo`, `yvqvyrrvmozn` and `ntuvlyxzvnmt`. The T05.4 verification passed on `1ee50f71190e`, and the watcher collected its result in jj change `yvwkllpyztkl`.
- **Raised**: 2026-12-01, from the JUnit #5839 PR review, the promotion dry run for `086f91cab058`, and the Spring Boot T05 comparison. In each case the run had evidence that the shared tool left a reviewer to recover separately.

**1. Explain differences between setup JARs and the JARs actually executed.** JUnit #5839's first repeat stopped on a whole-JAR hash mismatch. Its retry recorded 16 differing JARs across the two revisions. Fourteen had empty `changedClasses` maps. The executed digests identify the bytes used, but the record cannot say whether the differences were ZIP metadata, class bytes, or resources. Start with the setup artifact inventory and the comparison in `project_worker.rebuilt`. Retain both whole-JAR digests and compare member names and content digests, including added and removed entries. [Build correspondence](projects/junit-team/junit-framework/5839/f8686f1e6482e41bd40548fd08c5340f414b968f-7e7183fe2989400b98c8ef06981ab0ae3e62d6d8/runs/20261130-001446-pr-junit-framework-5-review-256113fe/fresh-builds.json) · [Worker](../llm-dlc/tools/project_worker.py)

Verify this by rebuilding a fixture with different ZIP timestamps and checking that the report identifies identical member contents. Changing a service descriptor with identical class files identifies the descriptor by path. Changing a class identifies that class. Where the earlier member inventory is unavailable, the review says what can still be compared.

Implemented in the project worker, setup producer and PR review. The JAR regression covers timestamp-only repacks, changed classes and service descriptors, added and removed names, legacy inventories and a disputed executed inventory. [Regression test](../llm-dlc/tools/test_project_pr.py)

**2. Locate the evidence behind a missing promotion reference.** The dry run reported three missing references: `01a20c2d/2859b635287e`, `e7e03e5e/ac561921f7fb`, and `01a20c2d/e5cf5761e486`. All three had hash-valid local copies. For the last, the default checkout had the bytes and another workspace had a manifest listing the digest. The original preview stopped at the missing candidate manifest entry and reported no workspace locations. [Promotion planner](../llm-dlc/tools/promote.py)

Exercise the dry run with a candidate missing the entry, a workspace holding the correct bytes, and a different workspace holding the matching manifest. It should name both locations and explain what must land. A damaged copy fails the hash check. If no copy is found, the report says so. Discovery alone leaves the candidate blocked and the workspaces untouched.

Implemented in the promotion preview. The promotion regression exercises separate manifest and byte holders, a damaged gzip payload, and the absence of a verified copy while the candidate stays blocked. Replaying the three original references against frozen revision `086f91cab058` found hash-valid copies for all three and identified a separate manifest workspace for `e5cf5761e486`. [Promotion test](../llm-dlc/tools/test_promote.py)

**3. Preserve caller-visible effects when a public call throws.** In T05.4 the parent printed a 31-byte diagnostic, threw `IllegalStateException` with an `UnknownOptionException` cause, and left the destination file absent. An early caller lost the diagnostic on the exceptional path. The campaign recovered the three facts with a case-specific observer and audit. Allow a public comparison to opt into exact stdout bytes and the post-call state of a named file alongside its return or exception. [T05 measurements](merged-pr-links/t01-t10/measurements/T05.json) · [Campaign audit](merged-pr-links/t01-t10/audit.py) · [Shared observation launcher](../examples/tools/targets/java/UpgradeObservation.java)

Use one registered observation to check all three T05.4 facts from the same invocation. A changed diagnostic or an unexpected destination file independently refutes the claim even when the exception and cause match. Existing return-only and exception-only comparisons continue to work.

Implemented in the shared comparison. The regression runs a throwing Java caller in a fresh JVM and independently changes its diagnostic bytes and destination state. Both changes refute the original prediction with its exception chain intact. The offline T05.4 job rebuilt both pins and checked the subject class digests against the original measurement. On the parent the shared observer recorded the 31 diagnostic bytes, the outer exception and its cause, and an absent destination in one invocation. On the fix it recorded a normal return, zero stdout bytes and a destination matching the expected SBOM digest. Both predictions matched. The collector recorded receipt SHA-256 `d57a5ee1046556e998046fa4cff2af4ab6692ac346ffccc3a4d38a61692d5b6a`. [Regression](../examples/tools/targets/test_upgrade_review.py) · [Registered predictions](merged-pr-links/t01-t10/t05-effects/comparison.json) · [Verification job](jobs/2026/12/01/20261201-023714-replay-the-t05-4-stdout-exception-and-fi.json)

The tests selected for the three changes passed (10, 21 and 70 suites respectively). The historical JUnit receipt lacked a complete member inventory, so the cause of those earlier archive differences remains unknown.

### VF-094: `brief_queue.py prove` queues a PR in the copy of the queue of whatever checkout runs it, which the watcher may never read

- **Retired (2026-12-22, changes `lkvtvkxt` and `zqpnmsmw`):** this entry names `brief_queue.py prove`, which is no longer in the repository. See [`llm-dlc/retired.md#assembly-line`](../llm-dlc/retired.md#assembly-line) for what replaced it and the last commit that has it.
- **Status**: Closed 2026-12-01. Project intake resolves the default jj workspace and records the queue and input position. A second-workspace submission is visible to the default watcher's status and reaches its generation handoff. [Workspace regression](../llm-dlc/tools/test_workspaces.py)
- **Raised**: 2026-12-01 by the advisor session, from what the watcher found after entry 35 (in-the-loop-project-pr-proof-workflow) ended.
- **Found**:
  - **What happens:** the queue file, `llm-dlc/loop-summaries/queue.json`, is gitignored, so every checkout and workspace keeps its own. `brief_queue.py prove` (and `add` given a URL) writes to the one beside its own copy of the script (`REPO`, unless `--root` is given). The watcher runs the queue of the default checkout.
  - **The case:** entry 35's agent tested `prove` from its run workspace, `in-the-loop-foundation-domain-streams`, on 2026-11-30 at about 00:13. Three Proof Workflow entries were written there: `pr-commons-cli-443-4dde07de0306`, `pr-commons-io-879-0f0080995bae` and `pr-junit-framework-5839-1c0bc5216158`, each set to generate on Astra. `brief_queue.py status` in the default checkout listed none of them, and nothing would ever have run them. They were test submissions, and the run had produced fresh evidence for the three PRs anyway, so the user decided they are not to run.
  - **The committed log disagrees with the live queue:** the three `add` lines did reach `llm-dlc/loops/queue.jsonl`, through entry 35's landing. The watcher resolved a conflict there as an append-only merge. `brief_queue.py` never rebuilds `queue.json` from the log, so the entries cannot run. But the log now records adds that the live queue never had, and a reader of the log alone would count three Proof Workflow entries that do not exist.
  - **Why it matters:** the Proof Workflow's promise is that a maintainer submits a URL and it runs. Run from anywhere but the default checkout, a submission is accepted and then silently goes nowhere.
- **Needs**: one queue for the machine, whichever checkout `prove` or `add` runs from. For example, the queue file lives in the machine's state folder, as the fetch queue does, or a workspace's `brief_queue.py` writes to the default checkout's queue. Failing that, `prove` should refuse, or warn, when its queue is not the one the watcher reads. `status` could also say which file it read, and the log should record which queue an add went to.
- **Tracked in**: this entry; the Proof Workflow brief (the watcher's note "After the run: submissions made from a workspace").
- **Closes when**: a `prove` run from a workspace other than the default checkout puts its entry where the watcher's `status` lists it and `next` reaches it, or is refused with that reason.

### VF-091: `single_run.py land` committed a merge with conflicted job outputs and reported it as an ordinary merge

- **Retired (2026-12-22, changes `lkvtvkxt` and `zqpnmsmw`):** this entry names `proof_line.py`, which is no longer in the repository. See [`llm-dlc/retired.md#assembly-line`](../llm-dlc/retired.md#assembly-line) for what replaced it and the last commit that has it.
- **Status**: Closed 2026-12-01. Landing and collection share the integration lock. The landing writer checks incoming revisions and the landed tree for real conflicts. An input with a conflicted job output names the path, leaves the line in place, and an independent producer lands. [Landing regression](../llm-dlc/tools/test_landing.py) The second case below (a clean tip above a conflicted ancestor, added on the line on 2026-12-01) is refused by the same check: the landing refuses any conflicted revision in the incoming range (`(@-..incoming) & conflicts()` in `llm-dlc/tools/landing.py`).
- **Raised**: 2026-11-29 by the watcher, landing the T01-T10 domain run (`tqlnmtrn`).
- **Found**:
  - **What happened.** `land` answered `"landed": "merged: the line had moved since the workspace was made"` and named the merge commit, with no word of a conflict. The commit held 2-sided conflicts in `verification/merged-pr-links/t01-t10/measurements/T05.json` and `T06.json`: conflict markers in place of JSON. `land` is meant to take back a merge that conflicts in real work and say where.
  - **How the two sides came apart.** The domain agent ran several jobs a case that write the same measurement file. The collector in the default checkout applied an earlier job's output to the line. When the newest jobs (`…-t05-e1f4d165`, `…-t06-2bdc5ebd`) came back, the collector found the file changed since their commit and kept their outputs in the results only ("output not applied"). The agent's workspace held the newest versions. So the line and the workspace each changed the same file.
  - **How it was settled.** The watcher took both files from the agent's line (`jj restore --from foundation-domain-streams@- --into tqlnmtrn`). Each now matches the newest passing job's output byte for byte (T05 `1a039bd3fe79`, T06 `cb21d0679107`), parses as JSON, and `check` gives 0 errors.
- **Second case, 2026-12-01, proof assembly line.** The agent resubmitted the Commons Lang, Eclipse Collections and Spring Boot pin jobs with `source.revision` set to the clean commit `87dd6c80b4cd`. Three successive revisions above it carried the same two-sided conflict in `llm-dlc/tools/proof_line.py`, with one side deleting the file: `rlqpxrkr` (`6b590cde1457`), `kumtukum` (`c2a6c5bd3aeb`), and `ypzvnllo` (`7823102dbfec`). The watcher caught this before landing. Re-pinning selected clean job inputs while leaving the conflicted revisions in the proposed landing history.
- **Where the checks differ.** Landing inspects the resulting working copy. A later revision can resolve a conflict and leave a clean tip while still bringing the conflicted ancestor onto the integration line. Checkpoint scans every newly exposed revision and would refuse that history. [Landing](../llm-dlc/tools/landing.py) · [Checkpoint](../llm-dlc/tools/checkpoint.py)
- **Needs**:
  - Before moving the integration line, inspect every revision the landing would introduce, including ancestors brought in through a merge. If any is conflicted, refuse and report its revision and conflicted paths. This gives the author the information needed to repair the unpublished line.
  - `land` should treat any conflicted path the merge leaves, outside the generated trace files it regenerates, as a conflict in real work. It should take the merge back and name the paths, as its contract says.
  - Separately, the collector could leave a run's own outputs to the run when the run's workspace will bring a newer version, or `land` could prefer the workspace's side for job outputs that the line only has from an older result.
- **Closes when**: regression tests cover both cases. A merge that creates a conflict in a job output must report the path and take back the merge. A clean tip above a conflicted parent must be refused on both fast-forward and merge landings, with the offending revision and path reported and the integration line still at its original commit. A clean incoming history must still land.

### VF-068: merging a promotion's record back conflicts in the manifest of a session that kept working after the freeze

- **Status**: Closed 2026-12-01. The trace writer recognizes a freeze that changed only canonical publication URLs and preserves the continuing session and its other logs. A real two-parent jj merge retained the published digest and the newer log. A content or withdrawal change still requires its existing review. [Freeze regression](../llm-dlc/tools/test_workspaces.py)
- **Raised**: 2026-11-25 by the watcher, from the advisor's draft, at the user's request, after promotion `20261125T102804Z-6994ae80fc8f` (`main` 867fa025 → be470ab3, 360 commits).
- **What happened.**
  - The promotion froze `develop` at 6994ae80, uploaded the frozen commits' logs, and put its publication record commit `C` on top. The record adds the logs' URLs in their sessions' manifests (`llm-dlc/specification.md`, *Promotions*: "The publication record").
  - Meanwhile the default line moved on. `develop` had moved too, so `C` had to be merged into the working line; the spec says "the generated files are regenerated".
  - The merge conflicted in one session's `llm-dlc/traces/01a2115c-9513-7e00-92f4-2bec1d881ba5/manifest.json`. That is the trace of the **persistent brief-generation session** (Codex `ea63c5f6`), which the frozen commits of entry 6 reference. After the freeze it continued with entry 8 and committed again.
    - **The promotion's side:** status `ended`, 6 logs, all with `url`, current log `04da…`.
    - **The line's side:** status `open`, 10 logs (the same 5 older ones with `url: null`, 4 newer, `04da…` dropped), current log `b1ca…`.
  - `sync.py regenerate` refuses while a session file is conflicted, by design. Agents may not edit `llm-dlc/traces/` (CLAUDE.md). A scripted field merge by the watcher was rightly refused.
  - The queue paused at entry 8's checkpoint, since that revision is not a descendant of `develop`, until the user decided (2026-11-25: take the line's side).
- **Why it recurs.**
  - `cmd_regenerate` assumes that "every input (a session's manifest and metrics.json) is in a directory of its own, so it merges cleanly". That holds only when one line writes a session's files.
  - A session that spans a promotion is written on both sides: the promotion adds URLs, and the line adds logs, commits and status.
  - The queue's sessions are persistent by design: the domain session (`session=previous`) and the generation session (`generateSession=previous`). So almost every promotion taken while the queue runs will meet this, and so will any long watcher or advisor session that commits.
- **The safe manual resolution, this time.**
  - Take the **line's** side whole (`jj restore --from <line parent> <manifest>`), then `sync.py regenerate`, commit and checkpoint.
  - Checked by the advisor: no commit's `LLM-Trace` names the dropped log `04da…`. So only the URLs of the 5 already-published logs are missing on `develop`, and the next promotion re-fills them from the store (`remote_matches`). `main` keeps its copy with the URLs.
  - The promotion's side would be wrong: it drops 4 logs that entry 8's commits name, which `check` would report.
- **The fix (to build).** When a session's `manifest.json` conflicts in this merge (or any merge), resolve it in the tool, field by field:
  - the **union** of `logs`, keyed by SHA-256;
  - each log's `url` from whichever side has one;
  - the line's side for the session's live fields (`status`, `ended`, `log`, `commits`, `stats`, `context_windows`, …);
  - then regenerate.

  Do it in `promote`'s merge into `develop` and in `regenerate` (or `sync.py sync`), with a test of a session committed on both sides. Keep refusing a conflict in anything else under a session's folder.
- **When it closes**: a promotion taken while a persistent session keeps committing merges back without a person.


### VF-090: two door gaps in jobs/readiness.py that an older Gradle build meets: the first source's version list, and an init script buildSrc never reads
- **Status**: closed 2026-11-30 in the project PR workflow implementation.
- **Resolution**: The shared door selects a configured upstream version index before a partial filesystem mirror, while fixed coordinates and snapshot build metadata retain repository order. A regression fetched the verified upstream index with the partial mirror listed first. A real Gradle 7.6.1 run loaded its buildSrc plugin through the shared init script without the T08 init-placement workaround. Five adapter tests and one properties test passed on the pinned Boot fix. That build used the previously verified offline bundle. [Original Gradle test counts](gates/project-pr-workflow/gradle7/tests-fix.json)
- **Raised**: 2026-11-29 by the T01-T10 setup agent, for the owner of `jobs/readiness.py`, from T08 (Spring Boot #34958, Gradle 7.6.1; judgments J14, J19 and J20 in `verification/setups/spring-boot-t01-t10/judgments.json`).
- **Found**:
  - **The first source's version list wins.** The door answers a version-list request (`maven-metadata.xml`) from the first repository in the operation's order that has one. When that is a partial local mirror, it hides versions the build needs. T08's `spring-boot-autoconfigure` asked for `net.minidev:json-smart` in `[1.3.3,2.4.8]`; the S cache's full mirror, first in the batch's `resolveFrom`, listed none in range, and both revisions were withheld (readiness `87f8abf9ac95`). The workaround: T08's task carries its own repository order, with Maven Central first and the mirror last (J20, operation `3060f30da933`).
  - **The init script doesn't reach buildSrc before Gradle 8.** The door's Gradle init script, named with `-I`, applies to the main build. Under Gradle 7, `buildSrc` is built on its own and searched only its own repositories, never the door, so its plugin (`io.spring.javaformat` 0.0.38) was not found (readiness `f869b164bf21`, no-progress). The workaround: `CASE_INIT_IN_HOME` lays the init script in the step's Gradle home (`init.d/`), which buildSrc does read (J14); J19 also turns buildSrc's checks off for this task.
- **Needs**: both fixed in `jobs/readiness.py`, so that a case doesn't rediscover them. Merge or order version lists across sources instead of taking the first one found, or ask the outside sources' lists when a local mirror's is partial. Lay the init script where every build of a Gradle invocation reads it (the Gradle home's `init.d/`), or say in the readiness docs that `-I` misses buildSrc before Gradle 8.
- **Tracked in**: this entry; the Proof Workflow brief (queue entry 35), whose project-knowledge section names it.
- **Closes when**: a Gradle 7 build with a buildSrc plugin, and a version range that a partial mirror lists only in part, both resolve through the door with no per-case repository order or init placement.

### VF-089: a setup's resolution can be admitted before the setup's own commits land, and then runs on an outdated tree
- **Status**: closed 2026-11-30 in the project PR workflow implementation.
- **Resolution**: The admission now sets the resolution job’s source to the requesting revision after verifying that the revision holds the operation of that key. The integration test removes the case script from the admitting tree and the resolution still builds on the requesting commit. The first Commons CLI setup attempt preserves the original missing-script failure. [Admission regression](../jobs/test_delayed_setup.py)
- **Raised**: 2026-11-29 by the watcher, from the T01-T10 setup (entry 34; landed qxswnxur). It had already hit the preservation setup the night before.
- **Found**:
  - **What happens:** the watcher's wait admits a resolution for a setup's job before that setup run's commits are on the line. A job runs the code of the commit it was submitted on, not what is on disk, so it resolves a task with an outdated task script.
  - **The T01-T10 case:** T10's resolution (job `20261129-152734-resolve-2346e8f94aa8-t10-spring-boot-508`) ran on `d9d25b3872`, which did not yet have `case_task.sh`'s `CASE_LEAVE_OUT` filter (`9088e0384b`). Its steps set the filter, the script ignored it, and the tests it should have left out ran and held the resolution back. The setup agent recorded J15: resolve again, unchanged. T08's corrected task needed the same.
  - **How it was worked round:** the watcher landed the setup, then re-admitted T08 and T10, each committed with its readiness operation, so both ran on a tree holding their corrected script (`20261129-202654-resolve-2346e8f94aa8-…` and T08's job).
- **Needs**: a small fix, by one of two routes. Either the wait admits a setup's resolution only once the run's commits are on the line it runs from, or the setup run stops, and lands, before its resolutions are admitted. Until then the watcher checks the commit each re-admitted resolution runs on.
- **Tracked in**: this entry; the proof-assembly-line brief (queue entry 36), whose admission rules name it.
- **Closes when**: a setup's resolution can no longer run on a tree without that setup's own commits, shown by a test or by a setup that changes its task script mid-run and needs no hand re-admission.


### VF-087: the T01-T10 Spring Boot brief can't be set up: its 20 pinned commits aren't on this machine, and GitHub isn't an allowed source

- **Status**: closed 2026-11-29. The user allowed GitHub's `spring-projects` organisation and 13 others as sources; the next pin (`20261129-142200`) fetched the 20 commits into the machine's mirror and passed with 26 entries, and the setup completed with all ten tasks ready at `tests-run` (`nkmqzmnk`). The redirect risks noted below were met by the fetch-judgment change (VF-088's fix line), and T08's two door gaps are VF-090. The brief's domain run started 2026-11-29 21:41 UTC.
- **Raised**: 2026-11-29 by the watcher, from the setup of `spring-boot-merged-pr-links-t01-t10-brief` (session `3c31f380…`, request `nkzlzlzu`, pin job `20261129-063000-spring-boot-t01-t10-pin-07b807ed`).
- **Found**:
  - **The pin job is blocked on 26 entries:** the source itself, and each fix and parent revision of T01–T10. Each one "is not in the mirror ~/.cache/in-the-loop/git-mirrors/spring-boot.git".
  - **Why the local copies fall short:**
    - the usual mirror is shallow, and holds only the earlier S batch's commits;
    - `example-targets-negative/spring-boot.git` has all 20 commits, but 8,000 to 11,000 files are missing at each pin, so it can't make a complete pin. The setup agent read it with automatic fetching off, so nothing was downloaded.
  - **What would fix it:** fetching the commits from `https://github.com/spring-projects/spring-boot.git`, which is not in `fetch_allow` (`jobs/pipeline.py sources`).
  - **Risks after that:** most pins date from March to September 2026 and were built against snapshot versions, which may be neither in the local mirror nor still on `repo.spring.io`. On 2026-11-29 `repo.spring.io/milestone` also redirected to a storage host that is not allowed (`jfrog-prod-use1-shared-virginia-main.s3.amazonaws.com`, the door-online run's case 2). A case caught by either is withheld, and set up from released inputs instead, from evidence.
- **Needs**:
  - **The user:** decide whether to allow the source, with `python3 jobs/pipeline.py sources allow https://github.com/spring-projects/spring-boot.git` in their own terminal, then `brief_queue.py resume`.
  - **The watcher:** continue the setup run (`single_run.py setup spring-boot-merged-pr-links-t01-t10-brief-setup`), which pins again from its committed request.
  - **Product, separately:** a source for git history is the first need of every PR-list brief. Generation could check that a list's revisions are reachable before the brief is queued.
- **Closes when**: the source is allowed and the pin passes, or the user drops or changes the brief.

### VF-088: S3 presigned URLs pass the redaction rules with their security token, and two transcripts hold them

- **Status**: closed by user decision on 2026-11-29. The user accepted the expired download links in the published history and chose to move forward with the redaction and fetcher fixes. If the current tree needs a cleanup for a scanner, use an ordinary follow-up commit limited to the affected job results. The history-rewrite rehearsal was set aside.
- **Raised**: 2026-11-29 by the watcher, after the T01-T10 setup agent (session `3c31f380…`) said `jobs/pipeline.py status` had printed T01's old withheld S3 address in full and `sync.py check` had not flagged it.
- **Exposure.** JFrog issued 15 presigned S3 URLs for anonymous downloads of Spring JARs through `repo.spring.io`. Six were for T01, six for T02 and three for T07. Their signatures and temporary credentials belonged to JFrog. Each URL authorized its object download for 600 seconds. The last expired at 15:07:31 UTC on November 29. The user judged these specific credentials benign to retain after expiry.
- **Where the URLs appeared.** At checkpoint `40e5b877c870`, the 15 URLs appeared 78 times in 12 files. Each job recorded them in `changes.diff`, `logs/1-resolve.log`, the output copy of its readiness receipt, and `result.json`. The rehearsal identified precisely these 12 files under `verification/results/`. Its edits were still unapplied at that checkpoint.
- **Session logs.** Printing a redirect in pipeline status carried it into session tool output. The first report found four token values in setup session `3c31f380…` and two in watcher session `6c5c7798…`. The subsequent review inventoried 29 historical snapshots across three sessions. The watcher restored **all 29** from restricted storage and verified each against its original uncompressed SHA-256. All 520,521,001 gzip bytes are accounted for. The user withheld 24 from public upload and kept five eligible for publication after verifying that their only signed-URL matches were redaction markers. All original snapshot contents were preserved. [Snapshot inventory](vf-088/snapshots.tsv) · [Restore procedure](vf-088/README.md)
- **Closure evidence.** The fetcher now removes URL queries from its diagnostics and receipts, and the redactor masks signed-URL credentials. Its regression test covers a real-shaped value adjacent to an existing marker. The user stamped the rules and recorded the publication decisions. The resulting check reported zero errors and zero warnings, and the watcher checkpointed the fixes and decisions to `develop` at `40e5b877c870`. [Fetcher](../jobs/readiness.py) · [Redaction regression test](../llm-dlc/tools/test_performance.py)

### VF-080: all 947 kept outputs verified in the private archive

- **Status**: closed on 2026-11-28. All 947 paths from the original audit match files in 19 remotely verified archive occurrences.
- **Raised**: 2026-11-27, by the run on the generic jobs pipeline (`llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief.md`), from the first run of its reconciliation, `python3 jobs/audit.py --rev b52a084f5d11`. Machine `vm-1`; no job ran for it.
- **Found**:
  - **What the receipts say.** A job that did not pass keeps its outputs under `results/ID/outputs/`, and its receipt lists them in `collected.kept`. 19 receipts of 2026-11-06 to 2026-11-20 list 947 such files that the pinned revision does not hold.
  - **Why the commit left them out.** 945 have a path the repository's ignore rules match: 655 are compiled classes (`*.class`, most under `outputs/verification/.work-NNN/`), 288 are under a `target/` folder (`outputs/lib/target/...`), and 2 are in a `__pycache__/`. 2 are over the 1 MiB a commit takes (`lib/target/benchmark-native.json`, twice; the limit is VF-020's and VF-025's). The collect commits succeeded and said nothing: an ignored file is not an error to a commit.
  - **At the November 27 audit.** No original of them was sealed: the 19 jobs ran before originals were captured, or kept them with a collector that had no capture. 944 of the files, 10 MB, were present in the default checkout as ignored files of that one working copy. The three November 6 files had no loose copies in the checkouts examined.
  - **By day:** 2026-11-06, 186 files; 11-07, 101; 11-08, 651; 11-14, 2; 11-20, 7.
- **Actions requested when raised**:
  - **The watcher or the user, in the default checkout:** hand the 944 files to the private archive while they exist. `python3 jobs/audit.py --json` there lists each under `gaps` with the kind `artifact-not-committed`.
  - **The pipeline** (this run): a collect that keeps an output says so when the commit will not take its path, and the audit keeps counting what is still outside.
- **Tracked in**: this entry; [`jobs/README.md`](../jobs/README.md#the-baseline) for the baseline; the run's [results page](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md).
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): the tool to seal them exists and has not been run where the files are: `python3 jobs/pipeline.py recover --kept-outputs`, for the watcher or the user to run in the default checkout once this line lands (a run's agent changes nothing there). The audit goes on listing them as a gap until then.
- **Update 2026-11-28, 15:45** (the watcher, at the user's request): the 944 are sealed.
  - **When:** `python3 jobs/pipeline.py recover --kept-outputs` had already run in the default checkout, at 13:36Z. No commit records the session that ran it. It left a marker for each of 17 jobs under `verification/.state/recovered-outputs/`, holding 944 files in all.
  - **What I checked:** a dry run now finds nothing left to seal. Each of the 17 occurrences (`job-outputs`, `20261128T133637Z-...`) is `remote_verified` in `artifacts.py list --job`, and `artifacts.py status` says no sealed original is exposed to the loss of the machine. A restore of one occurrence (`20261128T133637Z-50377252ffed5630`, 2 files) gave back its files with every byte verified.
  - **Still missing at 15:45:** the watcher found no standalone copy or archive occurrence for three outputs from November 6:
    - `20261106-073804-jbmc-read-through-json-ui-agrees-with-th`: `lib/target/jobs/4b-differential/differential.jsonl` and `build.txt`;
    - `20261106-082917-jbmc-s-own-approximations-as-gaps-every`: `lib/target/jobs/4c-jbmc-gaps/build.txt`.
- **Recovery on 2026-11-28 at 16:04 UTC.** Both November 6 result commits included a full addition from `/dev/null` for each missing file in `changes.diff`. The `target/` ignore rule excluded the loose files. We reconstructed the bytes from those commits, checked each size and SHA-256 against the original job receipt, and sealed them with `jobs/pipeline.py recover --kept-outputs`.

  | Job | Result commit | Files recovered | Private archive occurrence |
  |---|---|---|---|
  | [20261106-073804](results/20261106-073804-jbmc-read-through-json-ui-agrees-with-th/result.json) | `9797451c7d` | `differential.jsonl` (43,722 bytes) and `build.txt` (21,857 bytes) | `20261128T160425Z-351179cdc63c1d05` |
  | [20261106-082917](results/20261106-082917-jbmc-s-own-approximations-as-gaps-every/result.json) | `ba5305bc64` | `build.txt` (21,368 bytes) | `20261128T160425Z-3773378f580f2a6a` |

- **Closure check.** Starting with an empty archive-reader cache, we fetched both occurrences and verified all 86,947 restored bytes against the original job receipts. We also reconciled all 947 kept-output paths flagged at `b52a084f5d11` with the 19 remote archive inventories. Every path, byte count and SHA-256 matched, and every occurrence reported `remote_verified`. A revision-only audit still reports the paths absent from that tree. The archive receipts account for each one.

### VF-071: stock JBMC requires qualification for an active versioned application class

- **Status**: closed for the recorded subject, helper and deployment controls by `20261127-062828-check-stock-physical-input-reads-and-typ`.
- **Raised**: 2026-11-26 on vm-1. Job `20261126-203730-verify-multi-release-entry-binding-acros` at `9a2aa43232d1` ran both assertions on JDKs 8, 17 and 21.
- **Found**: the JDK 21 application returned 5 from its versioned Gate class. The unguarded direct JBMC-backed property command verified `result == 3`. The native engine refuted that assertion. Both engines agreed on 3 on the two profiles where only the base member was eligible.
- **Guard verified**: the direct property and equivalence commands now return unverifiable for an active versioned subject or helper. They still accept an ordinary earlier winner. The JDK 8 and 17 base controls retained both their matching proof and their counterexample. [Guarded subject](classpath-entry-discovery/mr-guard.json) · [Guarded helper and paired route](classpath-entry-discovery/stock-helper-guard.json)
- **Resolution**: the managed `build.py --stock-property` route binds the original JVM-selected entries for a closed integral subject and its static callees. A fresh private projection records which physical class files the deciding stock JBMC 6.11.0 command opened and read. The qualified JDK 21 subject and helper each verified 5 and refuted 3. JDK 8 and 17 used 3, and the earlier helper returned 7. Four negative controls cover absent read evidence, a different binding and the unqualified raw property and paired routes. [Sixteen checks and raw stock evidence](blind-caller/stock-profiles.zip)
- **Scope**: the raw property and paired/equivalence commands continue to refuse active versioned members without evidence from the deciding invocation. Broader application and initialization behavior needs its own backend binding.
- **Tracked in**: [Original assertions and physical bindings](classpath-entry-discovery/mr-proofs.json) and the [classpath discovery report](../llm-dlc/loops/in-the-loop-classpath-and-entry-discovery-brief-results.md).

### VF-062: the checker's before/after renaming was visible to the program, in both directions

- **Status**: closed for the reported namespace and cache errors on 2026-11-25 by `689388178a8d`, the original release JVM controls, and the final historical, blind and calibration remeasurements.
- **Raised**: 2026-11-24 by the watcher, from the advisor's reading of the queued run `beyond-jbmc-java-change-verification-cam` (Astra 6.2 at max effort, session `c3caedf3`, 3 cycles).
- **Found**:
  - **A false counterexample.** On the blind panel, the native checker refuted equality on a generated Sisu Plexus caller. The old version's `toString()` carried the checker's synthetic `before.` package in its class name, although both unmodified releases return the same string for both Boolean inputs, the witness included. It counts in the frozen blind result as an incorrect native decision (`lib/benchmark/beyond-jbmc/blind_report.py`).
  - **A false proof.** The same renaming could also hide a real difference: on a constructed control, the frozen checker proved equality although the original JVMs returned different strings for both inputs.
  - **So the bug is two-sided.** It produced accepted results the JVM refutes in both directions, the kind of failure VF-055 is about. Any frozen native proof or refutation that involves an observed class name (`toString`, `getName`, `getSuperclass`) or reflective lookup is suspect until it is re-measured.
  - **A stale proof cache.** A separate regression showed `Class.forName("lookup.Optional")`: equality held while neither release had the class. After the class was added to the new release only, the JVMs answered false and true, but the cache reused the earlier proof.
- **Fixed in the run (cycle 2, `mrnrzoyr`, `yopsvwqk`, `yptnxvlp`)**:
  - The checker preserves original names in equivalence.
  - The proof cache's key binds the ordered class providers and their contents.
  - The constructed control is now refuted with the strings both JVMs return, and the Plexus caller is proved unchanged.
  - Eight post-freeze cold and warm decisions on Plexus and Commons Codec matched the JVMs.
  - Cycle 3 re-ran all 187 historical claims on the final checker: no disposition changed (94 proved, 85 refuted, 8 open; `verification/beyond-jbmc/followup/historical-native/`, job 20261124-124601).
- **What remained after the first run**:
  1. **Resource lookup.** Batik and dom4j hit the same isolation problem when the renamed old definitions look up XML resources (`verification/beyond-jbmc/blind/04/assisted/report.json`, `blind/16/assisted/report.json`).
  2. **The blind panel.** Its decisions, and the calibration's, are not yet re-measured with the fixed checker. The frozen 0/16 stands as recorded, but the per-project dispositions that involve class names or resources should be repeated.
- **Additional original-JVM witness, 2026-11-25.** Ordinary strict native equivalence on checker `a03d514a66aa` proved that a public reader returned the same integer on both releases for every Boolean input. The original applications returned −1 on a missing key, then 65 and 66 on the present key. The proof's own assumption listed only the repaired deployment's byte digest for `META-INF/paint`. The generated loader represented both releases with the same object and looked up both keys on the combined classpath. The real application's finite two-JVM comparison and this native symbolic proof are distinct routes.
- **The converse and replay.** On the compensating reader, both original deployments returned 65. The old checker reported 66 versus 65 and marked its replay as reproduced on a JVM. That JVM had run both calls on the repaired deployment's resource path. The strict checker now keeps a distinct loader and original classpath for each side, records the ordered resource digests, and confirms public static integral return differences on two fresh, unmodified deployments. It refuted the first equality at `true` with 65 versus 66 and proved the compensating equality. A paired counterexample requiring an arbitrary postcondition remains open when its original isolated replay is unavailable. [Original false proof and raw inputs](beyond-jbmc/scaffold-first/native-resource/pre-repair.json) · [Original false counterexample and oracle](beyond-jbmc/scaffold-first/native-resource/pre-repair-compensation.json)
- **Closing evidence.** Batik and dom4j ran on unrenamed original classpaths with recorded resource and factory origins. The corrected native binary preserved all 187 historical dispositions, including 179 decisions. It remeasured the 64 original generated blind candidates, four calibration candidates and the full supplied questions for all 16 pairs. The earlier false Sisu counterexample became a verified equality. Every other generated disposition held and no measured native decision contradicted the original JVMs. The corrected symbolic resource job preserved the compensating equality and reproduced the real changed byte, including after a same-path replacement. [Original deployment and proof comparison](beyond-jbmc/scaffold-first/RESULTS.md) · [Final machine-readable audit](beyond-jbmc/scaffold-first/audit.json)
- **Paired resource replay, 2026-11-25.** Public static integral methods now replay both original calls and check the input guard and scalar postcondition. The annotation indexer's changing byte and two other previously open paired witnesses reproduced. A declared inequality also refuted at two equal missing-key returns. The 30 preregistered comparisons and 187 historical controls passed on the same executable. Object results, exceptional paired outcomes and guards outside the scalar evaluator can still require a more general original-deployment replay. [Complete predicate and historical results](beyond-jbmc/resource-postconditions/RESULTS.md)
- **Closes when**: both open items are done, with a control that renames nothing the program can observe, and no native decision changes against the JVMs.
- **Related**: VF-055 (an accepted result the JVM refutes); VF-063 (scaffolding, of which the resource isolation is a part); VF-064 (why the run stopped before these were done).

### VF-058: ordinary Configuration startup and the remaining receiver frontiers

- **Status**: decided for this campaign on 2026-11-24. A physical JVM refuted all four original JSON and YAML caller-side guarantees at a permitted process prestate. The recovery report assigns the remaining strict-native and unrestricted-overload questions to their respective models. [Receiver evidence](../lib/benchmark/receiver-discovery/recovery.md)
- **Raised**: 2026-11-24 by the watcher, at the user's request (relayed by the advisor), after the single-agent run `receiver-construction` (Astra 6.2 at max effort, session `3394e768`).
- **Found**:
  - **Why it is open:**
    - At 00:49 UTC the watcher decided to continue (decision single-receiver-construction-D001), for "one more cycle" on the frontiers below.
    - The filter refused cycle 2 at 00:54, 2.8 minutes in, with nothing committed. This is the second stop in VF-046.
    - The watcher then handed the run over as finished after cycle 1, merged as `oqmtltol`, rather than retry in a fresh session.
  - **What cycle 1 decided:**
    - JavaParser: 2 of 8 (the empty-root counterexamples).
    - Guava: 8 of 8, including the complete 137,257-string client language.
    - Commons Lang: 6 of 6.
    - JGraphT: its 25-graph, 150-transition audit.
    - The three-worker schedule enumeration.
    - Commons CSV: kept 4 of 4.
    - Native kept 57/60 and integrated JBMC 24/60 on the preceding comparison.
  - **The named frontiers** (from the decision and "Comparator coverage and next investigation" in `llm-dlc/loops/receiver-construction-and-property-discovery-results.md`):
    1. **Commons Configuration #565 and #601:** both upgrades stop at `System.getProperties()`. The page names the next experiment:
       - start at the actual `Properties` object it returns;
       - check consistent per-key presence, value and identity through a public caller;
       - rerun JSON and YAML at their four frozen observations, and isolate the two live trees.

       The frontier's measurement is `verification/receiver-discovery/qualification/commons-configuration-565/measurement.json`.
    2. **JavaParser:** 6 of its 8 ordinary strict-native claims are open. The page names the controls that separate a property-state witness from a proof over every process state: JavaParser's missing and arbitrary separator values, and XZ's cache-selection states.
    3. **The historical receiver cohort:** all 34 unrestricted overloads are open. Two caller pairs were proved on both versions.
    4. **Native scheduling:** the first remaining instruction is the worker's `Thread` constructor. That is VF-056's gap, tracked there.
- **A hazard found on 2026-11-24.** The receiver campaign's Maven cache lives under an old Codex session's scratch folder, `~/.cache/in-the-loop/agent-tmp/0cea9d0e-…/external-upgrade-shared-maven/repository`. The area's `prepared.json` files name it by absolute path. On 2026-11-23 the watcher deleted most of that folder as a cleanup, judging by its top-level date, and 1,025 classpath entries went missing. The trusted-kernel-and-receiver-recovery setup restored it by hard links from the receiver setup's snapshot (586 files, 0 missing, no new disk). Until it moves, no `agent-tmp` folder may be cleaned without first checking that nothing names it, for example `rg -l 'agent-tmp/<id>' examples verification lib llm-dlc`. The lasting fix is to move the cache to a stable path under `~/.cache/in-the-loop/` and update the references.
- **Configuration decision**: the ordinary predicate admits setting a property before first use. An invalid name on the installed table made selector 0 return false on all four deployments. The stock setting produced all sixteen expected values, and two fresh configuration trees remained independent in both read orders. Strict native proved the explicit install, replace, inherit and remove sequence. Its ordinary caller still needs a model for the pre-existing system table. [Original caller measurements and clean-source jobs](receiver-discovery/recovery/results.json)
- **Remaining owners**: the native JVM startup model owns arbitrary separator values and their exceptional initialization in JavaParser. The XZ frame path needs the security-provider lookup in `MessageDigest.getInstance` after the stream and map constructors. The receiver campaign owns the validated domains for the 34 unrestricted overload pairs. The three ordinary thread claims remain with VF-056.
- **Cohort**: strict native decides 4/46 sides and 2/23 pairs. Adding original JVM witnesses at admitted process states raises the count to 10/46 and 5/23, including the earlier XZ pair. All 34 unrestricted paired overloads remain open. [Recovery report](../llm-dlc/loops/trusted-kernel-and-receiver-recovery-results.md)

### VF-057: historical induction can accept a false heap frame

- **Status**: decided. Advance the opt-in independent check for the qualified first-match family. The historical producer's choice of the frame formula has lost the power to establish that theorem at the independent entry. The Rust bytecode semantics, initialized-class execution model and caller's artifact and theorem binding remain trusted.
- **Measured on 2026-11-24 by change-verification:** job `20261124-014943-replay-the-guava-change-plan-nodes-and-i`, step 6 (`lib/benchmark/trusted-kernel/historical_frame_control.py`), record `lib/benchmark/trusted-kernel/historical-frame-control.json`. The job injected one wrong conclusion into a private copy of the recorded historical Python/Z3 rule, with the rule digests checked against `baseline/336.json`, and ran it on the heap-writing Guava `indexOf` control:
  - **The genuine historical producer** leaves the frame obligation "preserve the input heap" `unresolved` (sat where unsat was expected).
  - **The faulted producer** marks it `established`: a false acceptance.
  - **The independent checker** `refuted` the faulted result with a checked witness: on `[7]` with target 7, the method returns 0 and leaves `[0]`, and the original JVM reproduces it.

  So a producer error that causes acceptance in the historical route has lost that ability at the independent checker, which is the brief's criterion. trusted-kernel-and-receiver-recovery should start from this receipt.
- **Raised**: 2026-11-23 by the watcher, at the end of the trusted-kernel run (Astra, 2 cycles; decision single-trusted-kernel-D001; the run's second cycle ended on a stale working copy after its turn had finished, with its work committed and landed as `kpkqomum`).
- **Found**:
  - **What the run established, all checked from original class bytes by the independent Rust checker in a fresh process:**
    - Guava `Ints.indexOf` and `Longs.indexOf`, for every legal length and signed target: each terminates, returns the first match or -1, and preserves the heap. Certificates are about 1.1 KB, with a median check of about 1.2 ms. The `Longs` transfer took 49 net lines on the frozen int checker.
    - Temurin 21 `Arrays.fill` writes exactly the requested interval for every valid `int[]` range (37 obligations, 1,197 bytes, 1.24 ms).
    - Example 337's caller is correct under aliasing (51 obligations).
  - **What else held:**
    - The extra-write caller is refuted (shared `[11]`, empty range: it returns 7), and the JVM confirms it.
    - All six behavioural mutants gave checked counterexamples.
    - Lean proved the scalar identity.
    - LRAT certified all 18 observed UNSAT calls.
    - Both genuine historical solver failures reproduced at their witnessed inputs.
  - **The gap.** The brief makes "advance the semantic checker" conditional on, among other things, "the team can identify a producer error that has lost the ability to cause acceptance". Fault injection was run only on the experimental issuer. How the historical producer and its replay respond to a deliberately corrupted producer was never measured, and the run's own report names it as the one open experiment.
  - **The run's recommendation:** advance the semantic checker, measuring reuse next on the JDK `long[]` overload of `Arrays.fill`. Because of the gap, that recommendation rests on the issuer's fault injection, not on the historical producer.
- **Decision evidence**: the case table now includes the historical false acceptance and the independent refutation as two routes for the same external request. Z3 correctly answered the submitted formula. A retained pristine receipt detected drift in the status, obligations and formula digest. Regeneration under the same producer repeated the erroneous result. The independent detector was the frame rule at helper store PC 25, corroborated by a physical JVM. [Managed comparison](../lib/benchmark/trusted-kernel/historical-frame-control.json) · [Case table](../lib/benchmark/trusted-kernel/evidence/cases.json)
- **Tracked in**: this finding and the [kernel decision and replay commands](../lib/benchmark/trusted-kernel/README.md).
- **Resolution**: the decision and the fresh original-adapter comparisons are recorded in the [recovery report](../llm-dlc/loops/trusted-kernel-and-receiver-recovery-results.md). The omitted-exit experiment has a separate evidence scope in that report.

### VF-034: the default test run at `xunroyyopkuq` (the prove-setup merge) failed three Rust tests, twice

- **Retired (2026-11-27, change `kkkqupww`):** this entry names `run-brief`, which is no longer in the repository. See [`llm-dlc/retired.md#multi-agent-brief`](../llm-dlc/retired.md#multi-agent-brief) for what replaced it and the last commit that has it.
- **Status**: closed, by the user's decision on 2026-11-17: the likely cause is known and fixed for this case, and
  the pipeline's handling of jobs will be refactored as a whole later, so this is not worth investigating further.
  The default run at the merge of prove-setup's finished line, job
  `20261117-015957-default-test-run-at-ksyktoyyrtyn` (at `ksyktoyyrtyn`, which contains `9c48697e070a`), passed 49 of
  49 with the lock in.
- **Likely cause**: two default test runs at once in one warm cargo target directory. Job `005759` was started a
  second time at 01:07 while job `010456` ran; the tests' work folders and proof caches live in that directory's
  `tmp/`, and all three failures are a test finding another run's files there (a stored result for a build it had not
  checked, a changed claim answered from the cache). Job `010456` itself had eight Rust tests fail and pass only on
  their second run, so its "passed" was no evidence either way. Not reproduced on purpose. Since change `kzwsnszx` a
  default-run step holds a lock for its whole run, so two runs at commits that have it no longer overlap. A job at a
  commit without the lock can still overlap (the run-brief line's job `20261117-020349` ran beside `015957` from
  02:04, which had one cache test fail and pass on its retry). Later on 2026-11-17 the user removed the default run
  as a job altogether: it runs inline again, and `lib/tools/test_costs.py run` holds a lock in the workspace's cargo
  target directory, so two inline runs in one workspace take turns.
- **Why the passed job ran again**: the first pass was committed in the default workspace at 01:06:45 (change
  `slquqtpy`), and in the same second the watcher's `jj new lzvyqmsy` there moved the working copy off that commit
  before it had a child, so the runner found the result neither in its state folder nor in the working copy and
  started the job again. `slquqtpy` is merged into the main line (`ksyktoyy`), and the runner now counts a result
  recorded on any visible head as done.
- **Raised**: 2026-11-17 on `vm-1`. Job `20261117-005759-default-test-run-at-xunroyyopkuq` (at `9c48697e070a`) failed in
  6m28s on its second run, in three tests, and again on their retry:
  `application_core_joint::j1_the_quote_family_composes_the_four_streams`,
  `environment::a_per_call_choice_proves_a_rewrite_and_refutes_a_wrong_key` and
  `effects::an_effect_proof_is_reused_exactly_when_its_claim_is_unchanged`; all Python suites passed.
- **Not pursued, by the same decision**: the remaining sharp edges (a commit made in the default workspace while
  another process moves its working copy is left off the main line; the flaky retry counts a run with many
  second-run passes as passed; overlap with a job at a commit without the lock) go to the refactoring of pipeline jobs
  rather than to fixes here.
- **Tracked in**: the job's `logs/1-default-tests.log`; the lock in `verification/default_tests.py` (`kzwsnszx`).

### VF-029: job `20261115-181435-object-comparisons-under-jbmc-and-auto-c` cancelled, not recorded

- **Status**: decided
- **Raised**: 2026-11-15 on `vm-1`. The runner started the job (at `4dc3c5d1b982`) at 18:25; the prove-examples
  moonshot then withdrew it (deleted its job file) because the harness classes are byte for byte the same as in
  `20261115-173209-object-comparisons-under-jbmc-and-auto-c`, which already runs that proof tier. It ran on, and its
  scope was stopped at the user's request (about 33 minutes in).
- **Decision**: its leftover result was moved to `verification/.state/set-aside/20261115-181435-object-comparisons-cancelled`
  and not collected or triaged. It says nothing about the change. Nothing to rerun: VF-018 is the open entry for the
  same tests.
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): used as a control for the lifecycle view. A cancelled job is still eligible to run again and is still not collected unless named; the view now shows it in the state it is waiting in, with the stopped attempt in its `attempts` and a `cancelled` block, so an intentionally uncollected cancellation is visible without being a result.

### VF-028: example 307 Phase 5 step 1: `BCrypt.hashpw(String,String)` preservation and mutant-preservation refused at `--nullable password`, so neither is as expected

- **Status**: closed 2026-11-15 by jobs `20261115-013518-example-307-preservation-vf-028-rerun-st` and `20261115-013518-example-307-mutant-preservation-vf-028-r` (at `45fd8612b5d1`, passed on `vm-1`, 5.6 s and 5.8 s, both with `example:task-refused-as-predicted`, outputs applied): the refusal at `--nullable password` is the recorded, expected result. Neither task ran as `task-as-expected`; that needs the checker to accept nullable `String`s in a regression check. Originally: recorded 2026-11-15 by the example-targets loop by "Closes when"'s second branch, as VF-027 was (the user's decision of 2026-11-15: recorded, not restated). Each task has an observed blocker and a packet under example 307's `records/refusals/`, its readiness is blocked, and its claim and expected conclusion are unchanged. The reruns predicting the refusal are queued: `20261115-013518-example-307-preservation-vf-028-rerun-st` and `20261115-013518-example-307-mutant-preservation-vf-028-r`. It closes when both pass with `task-refused-as-predicted`.
- **Raised**: 2026-11-15 on `vm-1` (one-loop row: 80G, 26 CPUs, 13 workers), jobs `20261115-011448-example-307-preservation-phase-5-step-1` and `20261115-011448-example-307-mutant-preservation-phase-5` (at `3ec935ff400b`; 5.6 s each, peak 185 MiB, estimated 30 min).
- **Found**: each job's one step, `build.py 307 --task <T>` (native strict), exited 1 with the task `unresolved (completed; NOT AS EXPECTED)` (expected `established` and `refuted`). The receipts' `records/verifier-output.txt` give the same refusal for both: `BCrypt#hashpw(String, String) cannot be verified: --nullable password: password is a java.lang.String, and in a regression check only an object parameter made by its constructor may be null or the same as another`. It is cause 3 of VF-027 (a `String` parameter with `--nullable`), not a verdict on the change and not a pipeline error. Outputs kept in each job's `outputs/`, not applied.
- **Needs**: the example-targets loop to either restate the tasks without `--nullable password` (if null is not meant to be in scope, the claim changes and the example's notes should say so), or record 307's two tasks as unprovable by this route, as it did for VF-027's 23, and resubmit predicting the refusal; or the checker to accept nullable `String`s in a regression check (a different loop). Jobs not resubmitted by this run: the result will not differ until the subject or checker does.
- **Tracked in**: example 307's notes and the example-targets brief's Progress (to be recorded by the loop).
- **Closes when**: each task's job passes with `task-as-expected`, or the example records it as unprovable by this route and a job predicting the refusal passes.

### VF-027: example-targets Phase 5 step 1: 23 of the 24 native strict proof jobs give "cannot be verified" (no verdict), because the task's subject is outside what the checker can build, so none is as expected

- **Status**: closed 2026-11-15 by the example-targets loop, by the second branch of **Closes when**, as the user decided on 2026-11-15 (`llm-dlc/loops/example-targets.md`, Progress): each of the 23 tasks is recorded as unprovable by this route (an observed blocker with finding `VF-027` and its gap packet `records/refusals/<task>.json`, readiness `blocked`, its claim and `expected` unchanged), and each job was resubmitted unchanged in its claim, predicting the recorded refusal: the 23 reruns `20261115-005926..28-*-vf-027-rerun*` (at `6e9a99ee0d85`, collected in `kqpykqpp`) all passed with `example:task-refused-as-predicted`, so the expectation matches. No task ran with `task-as-expected`, and none can until the checker gains the semantics each packet names: the five causes are the observed gaps of the brief's v1 gap inventory (Phase 5 step 4), each closed only by rerunning the original claim, never by a restatement.
- **Raised**: 2026-11-14/15 on `vm-1` (streams row: 38G, 18 CPUs, 9 workers), jobs `20261114-2342{11..14}-example-{285,286,287,305,306,105}-*` (24 jobs queued at `72a1337a1529`; each ran 1 step in 7 s to 6 min). Only `20261114-234214-example-105-regression-phase-5-step-1-ar` passed (`refuted`, as expected). Results are in `verification/results/`; their outputs were kept, not applied (nothing refuted or established, and the receipts are "unresolved").
- **Found**: every failing job's `build.py <N> --task <T>` exited 1 with the task `unresolved (completed; NOT AS EXPECTED)` or `not-executed`, and the receipt's `records/verifier-output.txt` says why. Five causes:
  1. *An interface parameter* (285 vulnerable/fixed/mutant-security: `WebMvcTags#method(HttpServletRequest)`; 305 finite-outcome-before/after, preservation, mutant-preservation: `WebMvcTags#outcome(HttpServletResponse)`): "javax.servlet.http.HttpServlet… is an interface; only a concrete class made by its constructor is" in a property or regression check.
  2. *An instance method whose receiver cannot be built* (286 vulnerable/fixed-security `DataBinder#isAllowed(String)`, 286 vulnerable/fixed-protected-state-mutation `DataBinder#bind(PropertyValues)`, 286 mutant-security; 287 vulnerable/fixed/mutant-security `BCryptPasswordEncoder#matches(CharSequence, String)`): "the receiver, an object of … made by its constructor" is outside the objects a property check makes (the classes' constructors take parameters the checker can't supply).
  3. *A `String` parameter* (287 vulnerable-guard and fixed-guard `BCrypt#checkpw(byte[], String)`; 306 mutant-preservation `PatternMatchUtils#simpleMatch(String, String)` with `--nullable pattern`): the symbolic verifier takes primitives, arrays of integral or boolean elements, and application-class objects made by their constructor, and in a regression check only an object parameter may be null.
  4. *Different dependency closures* (285, 286, 287 and 306 `preservation`, `not-executed`): "before and after have different dependency closures, and jvmcontract's equivalence takes one classpath for both" (exit 1; no `receipts/preservation`).
  5. *A construct the checker approximates* (105 `confined-change`): under `--gaps strict`, `jdk-constructor:java.lang.StringBuilder.<init>()V@jdk-25.0.5` (before's `pow` exception path) is refused.
- **Needs**: the example-targets loop (`llm-dlc/loops/example-targets.md`, Phase 5 step 1) to decide, per cause, whether the task is restated over a subject the checker handles (a concrete wrapper or a primitive/array-typed harness method, as the replay and mutant-replay scaffolds do), whether a model or an input kind is added (the checker's, a different loop), or whether the job's expectation is "cannot be verified" and the example's `notes` record it. The jobs' steps and expectations were not changed and not resubmitted: the results won't differ until the subject or the checker does. This is not a pipeline error.
- **Update 2026-11-15 (vm-1)**: the 23 reruns the loop queued at `6e9a99ee0d85` (`20261115-005926..28-*-vf-027-rerun*`) all passed with `example:task-refused-as-predicted`, i.e. each task stops at the refusal recorded above (2 s to 4 min each; 4 output files applied for 18, none for the four preservation jobs). That confirms the observed gaps; it does not close the entry, since no task has yet run with `task-as-expected`.
- **Update 2026-11-15 (the prove-examples moonshot, item 285)**: example 285's four tasks have since run with `task-as-expected`, on their unchanged claims: `20261115-173146-example-285-vulnerable-security-the-boun` (refuted), `20261115-173146-example-285-fixed-security-the-bounded-m` (established), `20261115-173146-example-285-mutant-security-the-bounded` (refuted) and `20261115-181427-example-285-preservation-the-known-metho` (established), collected in `xkplwmyz`. jvmcontract now gives a parameter of an interface type an implementation (cause 1) and takes the previous version's own dependency closure, `equivalence --before-classpath`, which the route passes (cause 4). So 19 of the 23 tasks stay recorded as blocked: cause 1 for 305's four, cause 4 for 286, 287 and 306's `preservation` (the route no longer refuses them, so their rerun checks, `workflow_refusal.py N preservation`, will now fail as not predicted; what else each needs its ordinary attempt will say), and causes 2, 3 and 5 as they were. Example 285's sidecar lists no blocker, and its packets say `closed`.
- **Update 2026-11-16 (the prove-examples moonshot, item 286)**: example 286's decision claim has since been decided beside the route, on the unchanged claim file through the adapter entry its first assumption names (`examples/286-.../proofs/prove.py`, with the lemma `proofs/simple-match.contract`): `20261115-234439-example-286-fixed-security-through-the-a` (established on 5.3.19 at the frozen bound of 8, in 920 s), `20261115-234439-example-286-vulnerable-security-through` (refuted on 5.3.18) and `20261115-234440-example-286-mutant-security-through-the` (refuted on the mutant), each refutation's witness run on a JVM. jvmcontract (`zrzuurtk`) now takes String and `String[]` parameters in a property check, expressions javac compiles, and the String, StringBuilder, stream and regex calls on the way, with `simpleMatch`'s recursion stated by a lemma proved by induction. The route did not change: it runs the verifier on the original artifact alone, so 286's six proof tasks stay recorded as blocked (cause 2 for five, cause 4 for `preservation`), their packets and rerun checks as they were. Tried through the adapter entry, `preservation` stops at the `String[]` parameter in the regression check, and the protected-state tasks at `java.util.ArrayList.<init>(int)` in `MutablePropertyValues.<init>`.
- **Tracked in**: the example-targets brief's Progress and the notes of examples 285, 286, 287, 305, 306 and 105.
- **Closes when**: each task's job passes with `task-as-expected` (resubmit with `pipeline.py resubmit ID`), or the example records the task as unprovable by this route and the expectation matches.

### VF-026: example-targets Phase 5 gate A3: example 286's replay is not executed, its `vulnerable-release` revision failed to prepare

- **Status**: closed by job `20261114-223812-example-286-replay-gate-a3-cve-2022-2296` (at `7cc6964ac0d2`, 2026-11-14, `vm-1`): passed in 4.0 s, `task-as-expected`, receipt `examples/286-*/receipts/replay/20261114T224026Z-eca417ca`.
- **Raised**: 2026-11-14 on `vm-1`, job `20261114-214818-example-286-replay-gate-a3-cve-2022-2296` (at `863e10158f94`; failed in 1.8 s, peak 114 MiB; no verdict, nothing refuted). Its six siblings passed: 285 and 287 replay, 306 replay and mutant-replay, and 105's two gate A5 proofs, each giving `task-as-expected`.
- **Found**: `build.py 286 --task replay` printed `not-executed (task replay: unsupported: prepare (example-targets-runtime): revision vulnerable-release is failed, not artifacts-ready)` and exited 1; no receipt under `examples/286-*/receipts/replay`. The log says only that the revision's prepare state is `failed`, not why (Framework 5.3.18's closure, which 287's and 306's analogous revisions prepared without trouble). The reason is in the runtime's prepare record for that revision, which the job did not keep as an output.
- **Needs**: the example-targets loop (`llm-dlc/loops/example-targets.md`, gate A3) to find why 5.3.18 failed to prepare (a JAR in 286's `sources.lock.json` not fetched or its sha mismatching, or a runtime defect), fix it, and resubmit 286's replay (`pipeline.py resubmit 20261114-214818-example-286-replay-gate-a3-cve-2022-2296`). Not a pipeline problem; the job's steps and expectations were not changed. The cause was not found by running anything by hand.
- **Tracked in**: `llm-dlc/loops/example-targets.md`'s Progress (Phase 5, the seven jobs read), and example 286's notes.
- **Closes when**: the resubmitted job passes with `task-as-expected` and a receipt under `examples/286-*/receipts/replay/`.
- **Cause found and fixed** 2026-11-14 by the example-targets loop. The job's kept work directory has the preparation's record (`.build-py/examples-*/targets/286/replay/prepare/vulnerable-release/prepared.json`): stage `adapter`, "the adapter adapter-vulnerable-release.jar never references org.springframework.validation.DataBinder#isAllowed(Ljava/lang/String;)Z". Acquisition, the shadowing check and both compiles had passed. 286's `ExposedDataBinder extends DataBinder` calls the protected `isAllowed(field)` unqualified, which javac writes as a Methodref owned by `ExposedDataBinder` (`javap`: `invokevirtual isAllowed:(Ljava/lang/String;)Z`); runtime's `_check_classpath` counted only references owned by an original class. So it was not 5.3.18's: 5.3.19 and the mutant would have failed the same way. The fix resolves a reference owned by an adapter class up the superclass chain, as the JVM does (`runtime_jar.resolve_method`); reproducer `test_runtime.py`'s `InheritedCallTest`. Rerun offline on the kept 5.3.18 JARs, the check finds `DataBinder#isAllowed` among the adapter's six original calls. **Resubmitted** as `20261114-223812-example-286-replay-gate-a3-cve-2022-2296`.

### VF-025: example-targets runtime R2: three applied outputs, the 1.4 MiB spring-core 5.3.19 JARs, are over jj's 1 MiB snapshot limit and are not committed

- **Status**: closed 2026-11-14 by the example-targets loop: the three JARs were committed by the collect commit itself (`msotkvrv`), and `jj st` shows no refused file
- **Raised**: 2026-11-14 on `vm-1`, job `20261114-180443-example-targets-runtime-r2-a-constructed` (at `b5e28e2663be`; passed in 6.2 s, peak 197 MiB; both steps passed, nothing refuted).
- **Found**: `collect` applied 54 outputs under `runtime-mutant/attempt/`. Three are JARs of 1,482,575-1,482,592 bytes (`prepare/mutant/lib/org.springframework/spring-core-5.3.19.jar`, `prepare/mutant/mutant/spring-core-5.3.19.jar`, `prepare/r5-3-19/lib/org.springframework/spring-core-5.3.19.jar`), above jj's `snapshot.max-new-file-size` (1 MiB), so every `jj` command warns and the commit leaves them out. The other 51 outputs, the result and its logs are committed. The mutant JAR, the one that is the job's point, is among the missing; its classes' hashes are in the committed `prepared.json`. I did not raise the limit or edit the result.
- **Needs**: the user or the runtime loop to decide: gitignore these JARs (they are acquired by sha256, or rebuilt from the patch), or raise the limit for the repo (same cause as VF-020). The example's notes should say the JARs are not in the history.
- **Tracked in**: [`llm-dlc/loops/example-targets-runtime.md`](../llm-dlc/loops/example-targets-runtime.md) (R2).
- **Update 2026-11-28** (the generic-jobs-pipeline run, [results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md)): used as a control for the audit, which tells the three apart by git's own ids: a file a receipt names is in the commit (a blob id in the manifest), only in a working copy (a gap, with the ignore rule that kept it out), or sealed in the archive (an occurrence id the receipt carries). The audit's first run on the corpus found 947 such files in no commit (VF-080).
- **Closes when**: the JARs are ignored or committed and `jj st` stops warning.
- **Corrected** 2026-11-14 by the example-targets loop (Phase 5 step 1, request 11): contrary to **Found**, the three JARs
  are in the history. `jj file list` at the collect commit `msotkvrv` lists all three, at 1,482,575 and 1,482,592 bytes,
  and `jj st` shows no refused file. `sync.py`'s `jj()` runs every jj command with `snapshot.max-new-file-size=100MiB`
  ("Snapshotting must not skip files"), so a `sync.py commit` takes a file a plain `jj` command refuses. The warning
  lasts only until the next such commit. This also explains how VF-020's two diffs "got past the limit". An ignore rule
  would change nothing, since the files are tracked, and none was added. `msotkvrv` is not pushed yet: whether the
  JARs (two distinct blobs, about 3 MB: Apache-2.0 published artifacts and a rebuildable mutant) stay in the published
  history is on `llm-dlc/loops/example-targets.md`'s for-review list, for the user.


### VF-024: example-targets runtime R3: `run_verifier` on the fixture's five proof tasks gets no expected verdict from any of them

- **Status**: closed (job `20261114-164239-example-targets-runtime-r3-after-vf-024`, 2026-11-14)
- **Raised**: 2026-11-14 on `vm-1`, job `20261114-162937-example-targets-runtime-r3-run-verifier` (at `b397033c198f`, failed in 45 s; build and the integration-contract step passed: 16 tests, 8 skipped on the workflow stream's Phase 0 stubs).
- **Found**: step 2, the calibration, reports `NOT ok`. (1) `vulnerable-security`, `fixed-security` and `mutant-security` (expected refuted, established, refuted) all exit 1 with verdict `unverifiable`: `fixture.Gate#allowed(int) cannot be verified: the property is not well-formed: in the assertion: unknown name "code"; the names are arg0, result`. The property names the parameter `code`, but the compiled fixture has no parameter names (`arg0`): either compile with `-parameters`/debug info, or write the property over `arg0`. (2) `preservation` (expected established): `jvmcontract equivalence --before prepare/before/before.jar --after prepare/after/after.jar ...` exits 2 with `jvmcontract: Not a directory (os error 20)`, so the command is probably given a jar where it wants a directory of classes (or the reverse). Its `--unchanged-unless code == 97` has the same parameter-name problem. (3) `regex-probe` (expected unresolved): `unverifiable`, as `java.lang.String` parameters are not supported by the symbolic verifier ("a value adapter is built for it, but this check doesn't take one yet"); that may be the expected `unresolved` and only the harness's expectation of the verdict word is off.
- **Needs**: the runtime loop (`llm-dlc/loops/example-targets-runtime.md`, R3), which owns the fixture's task arguments and `run_verifier`: fix the parameter names and the `equivalence` inputs, and decide how `regex-probe`'s `unverifiable` maps to `unresolved`. Not a pipeline problem; nothing was changed in the job.
- **Tracked in**: [`llm-dlc/loops/example-targets-runtime.md`](../llm-dlc/loops/example-targets-runtime.md) (R3), not yet recorded in its Progress (the loop is running; edit of its brief left to it).
- **Closed by**: `20261114-164239-example-targets-runtime-r3-after-vf-024` on `vm-1`, passed in 44 s: all five calibration tasks give their expected verdict (`regex-probe` `unverifiable` is accepted as the expected `unresolved`), integration contract 16 tests OK (8 skipped).
- **Closes when**: the job, resubmitted at a fixing commit, passes (calibration `ok`).

### VF-001: JBMC verdicts the JVM contradicts, passed through by `--engine auto`

- **Status**: closed 2026-11-08, by jobs `20261107-222356-conformance-corpus-under-jbmc-and-engine` and
  `20261107-222356-conformance-corpus-under-engine-auto-con` (at `1e430db14391`, `mkdir -p target` added): each ran
  its test (`the_corpus_agrees_with_the_jvm_under_jbmc_and_auto`, `..._under_auto_confirm`) and passed, 1 passed, 0 failed
- **Raised**: 2026-11-06 on `vm-1`. Jobs `20261106-021741-conformance-corpus-under-jbmc-and-engine` and
  `20261106-024336-conformance-corpus-under-engine-auto-con`, both at `470be6c5ff8b`, JBMC 6.11.0.
- **Found**: the conformance corpus (54 methods, 93 claims, the JVM as reference) disagrees with JBMC in both
  directions:
  - **JBMC proves seven claims the JVM refutes**, under `--gaps strict`: `capacity`, `builderCapacity`,
    `mapCapacity`, `setCapacity` and `loadFactor` (JDK constructors that throw on a negative capacity or a load
    factor of 0 or less; JBMC's library models, pinned to 2022, return normally), `nullMonitor`
    (`synchronized ((Object) null)` throws `NullPointerException` on the JVM), `firstByte` (`Random.nextBytes`) and
    `pairsEqual` (a record's `equals` through `invokedynamic`).
  - **JBMC reports violations the JVM does not reproduce** on `caught(n=0)` and `nestedHandler(n=0)`, which catch the
    `ArithmeticException` of an integer division by zero. The tool's own checker proves both and the JVM agrees.
    Either JBMC's semantics or a flag jvmcontract does not pass (such as `--throw-runtime-exceptions`).
  - **`--engine auto` takes JBMC's wrong `Verified`** for `loadFactor` and `pairsEqual`, where the own checker has no
    verdict, under strict and under assume. This part is jvmcontract's, not JBMC's.
- **Needs**: Phase 1 of the sound-verdicts brief is not done, though the brief read as if it were. Its criterion is
  that no engine, nor `--engine auto`, gives `Verified` under strict for a claim the JVM refutes. Closing it means
  treating JBMC's verdicts on JDK calls its models stand in for as gaps under strict, making `synchronized (null)`
  and division by zero behave as on the JVM under JBMC (or refusing them), and not letting auto take a JBMC
  `Verified` unchecked. For the sound-verdicts loop, or a loop of its own; the user is deciding how to take it on.
- **Tracked in**: [`llm-dlc/loops/sound-verdicts.md`](../llm-dlc/loops/sound-verdicts.md#progress) (the entry of
  2026-11-06 on `vm-1`), with every disagreement; the logs in each job's `results/ID/logs/`.
- **Closes when**: both jobs, resubmitted unchanged after the fix, pass.
- **Rerun** 2026-11-07 on `vm-1`: jobs `20261107-172721-conformance-corpus-under-jbmc-and-engine` and `20261107-172721-conformance-corpus-under-engine-auto-con` (at `a1e29ec6a2e7`) both **failed**, for the same reason, none to do with the tests: their step is `cd lib && ... cargo test ... | tee target/conformance-*.log` with no `mkdir -p target`, and in a clean checkout `lib/target` does not exist when `tee` starts. The first job's log says `tee: target/conformance-jbmc.log: No such file or directory` and the step exited 1 although the test output shows `test result: ok. 2 passed; 0 failed`, 1236 s (so both corpus tests pass at this commit); the second was killed with SIGTERM after 22 s: not `tee`, but the runner's scope-name collision with its twin (the ids share 40 characters; see VF-021, fixed). A job that didn't pass doesn't close this entry. **Needs**: resubmit both with `mkdir -p target` before the pipe (as the jbmc-initializers job does), the cleanup loop's jbmc stream; the scope collision no longer applies. Closes then, if they pass.
- **Decided** by the user on 2026-11-07: resubmit both with `mkdir -p target &&` before the pipe, nothing else
  changed. The first job's "2 passed, 0 failed" is not taken as the check.
- **Resubmitted** 2026-11-07 as `20261107-222356-conformance-corpus-under-jbmc-and-engine` and
  `20261107-222356-conformance-corpus-under-engine-auto-con`, with `mkdir -p target &&` before the step's test
  command and nothing else changed. VF-001 closes when both pass.

### VF-013: the loops' run records are never published: they are gitignored, and unredacted

- **Status**: closed 2026-11-07, by `mmrwolwp` (`sync.py` publishes each record redacted under
  `llm-dlc/traces/<session>/runs/`, listed in the session's `summary.md`; `llm-dlc/tools/test_runs.py`, 8 tests, covers
  it) and `lrwynvul`, which published the records with `check` at 0 errors. On 2026-11-07, after the cleanup loop, all
  21 run records in `llm-dlc/loop-summaries/` had a published copy, `test_runs.py` passed and `check` gave 0 errors
  and 0 warnings. The two other files there, `cleanup-integration.md` and `foundations-integration.md`, are the
  integration scripts' notes, not `feature-loop.sh` run records, and are not published.
- **Raised**: 2026-11-07, while deleting the engine-priorities stream workspaces, whose 6 run records existed nowhere
  else (copied into `llm-dlc/loop-summaries/` first). Not a job failure.
- **Found**: `llm-dlc/tools/feature-loop.sh` writes a record of each run to `llm-dlc/loop-summaries/` (gitignored,
  `.gitignore:47`). It holds the start, cycle limit, session, model and effort, the brief's path and sha256, the
  instruction every cycle was given, a line per commit as it landed, the session's closing summary, and how the run
  ended. The summary is also the session's last turn (published, redacted, with its transcript), and the commits are in
  git. But nothing else records which commits belong to which run, or how and when each run stopped. The 7 records
  now are 7 to 18 KB each. Six of the seven hold unredacted local paths (the brief's path in the instruction and
  header), so removing them from `.gitignore` would publish them raw.
- **Needs** (option 1, chosen by the user): `sync.py` publishes each record redacted, beside the session it belongs to.
  - It reads the session id from the record's header.
  - It redacts the record with the same `Redactor` the transcripts use.
  - It writes the copy to `llm-dlc/traces/<session>/runs/<record>.md`, and links it from that session's `summary.md`
    (a list of runs: start, end, cycles, how it ended).
  - `check` scans the published copies like any other published file, and a finding in one is an error as for a log.
  - A record the loop is still writing (no `Ended` line yet) is republished as it grows, or held back until it ends.
  - Reproducer first: a test with made-up paths and a made-up session, which shows a record published unredacted, or
    not at all, before the change.
  - The redaction rules don't change, so no stamp is needed. `traces-readme-template.md` and `llm-dlc/README.md` say
    where the runs are.
  - The 7 existing records are published on the first `sync.py commit` after the change.
  - Option 2, R2 with the logs, was set aside: the records are small and are best read on GitHub next to the summary.
- **Tracked in**: `llm-dlc/loops/engine-priorities.md` (Progress, "Flagged for later").
- **Closes when**: `sync.py`'s tests cover it, and after a commit every record in `llm-dlc/loop-summaries/` has a
  redacted copy under its session's trace, linked from its summary, with `check` at 0 errors.

### VF-011: the own checker counts a loop's unwinding over the whole path, so example 052 is left to JBMC

- **Status**: closed 2026-11-07, by job `20261107-171502-vf-011-example-052-under-strict-on-the-o` (at
  `c6f34f8cb771`, `vm-1`, passed in 3m17s): 052 under strict on the own checker, with unwinding counted per entry of a
  loop, is established with no gap. The fix may turn other "not fully unwound" results into verdicts or timeouts;
  `lib/benchmark/results.json` was regenerated after it (2829 runs).
- **Raised**: 2026-11-07, from job `20261107-000039-the-41-recorded-jbmc-examples-under-stri` (at `98bab485`, `vm-1`) and
  the coverage inventory `examples/coverage.md` (commit `unvpruot`). Not a job failure.
- **Found**: under `--gaps strict`, obligation `052#0` is established by JBMC (with unwinding assertions at 16) and
  unresolved on the own checker: "a loop was not fully unwound with --unwind 16 (PropertyHarness.check at pc 238)".
  As read, not yet reproduced: `Engine::jump` in `lib/src/bmc/mod.rs` counts back edges per path and per
  `(class, method, target)`, and never resets the count when the loop is left. The property's `\max` over `k` of a
  `\sum` over `i < k` is two nested loops in the harness (`harness/expr.rs` compiles each quantifier as a loop), so over
  an array of length 8 one path takes the inner back edge up to 36 times. The count is incomplete, not unsound: a
  path cut short gives no verdict.
- **Needs**: a reproducer first (a nested loop whose inner loop runs fewer than the bound each time but more in total),
  then counting per entry of a loop. Ranked second among the own checker's extensions in `examples/coverage.md`.
- **Tracked in**: `examples/coverage.md` (extension 2), `llm-dlc/loops/engine-priorities.md` (Next, item 9).
- **Closes when**: a job runs 052 under strict on the own checker (`approach.engine` set to native in a copy) and it is
  established with no gap.

### VF-021: two of VF-010's benchmark jobs were killed by SIGTERM, with no output, and no verdict comparison across its fix was made

- **Status**: closed by job `20261107-184603-vf-010-s-benchmark-compared-the-own-chec` (at `df6b1c2e7e1e`, 2026-11-07, `vm-1`): the own checker's 557 runs at the fix and at its parent: 0 new, 0 gone, verdicts changed 0, formulas grown past 10% 0, paths or merges changed 0. The benchmark pair that fed it passed after the runner's scope-name fix.
- **Raised**: 2026-11-07 on `vm-1`. Jobs `20261107-165544-vf-010-s-benchmark-at-the-fix-run-1-of-2` (at `f606b0d80e31`, killed after 2m19s) and `20261107-165544-vf-010-s-benchmark-at-the-fix-s-parent-r` (at `c307e721bdc3`, after 0.2 s).
- **Found**: each step (`cargo build --release -q` then `python3 lib/benchmark/run.py --engines native --out ...`) ended with signal SIGTERM, not a timeout (`timedOut` false, not cancelled, no stop reason), peak 1.5 GiB and 574 MiB against 3 GiB limits, and no output file written. Three other jobs ran at the same time and finished normally (the VF-010 reproducer and integration tests at the fix, and example 109). Cause found (by the submitter, confirmed by me in `verification/pipeline.py`): the runner named each step's systemd scope `vjob-<id[:40]>-<step>`, and the two ids share their first 40 characters, so each job's step stopped the other's as a leftover of the same name. Fixed in the runner: the scope name is now the first 30 characters of the id and a hash of the whole id (`scope_id`). The same collision stopped job `20261107-172721-conformance-corpus-under-engine-auto-con` (VF-001) beside its twin.
- **Seen again, resolved in part** 2026-11-07 on `vm-1`: the resubmitted pair `20261107-183538-vf-010-s-benchmark-at-the-fix-run-1-of-2` (at `f606b0d80e31`) and `20261107-183544-vf-010-s-benchmark-at-the-fix-s-parent-r` (at `c307e721bdc3`), with ids that differ early, both passed (3m11s each) and their outputs are applied.
- **Needs**: the submitter (cleanup loop's native stream) queues the comparison job on the two outputs.
- **Tracked in**: [`llm-dlc/loops/cleanup-native.md`](../llm-dlc/loops/cleanup-native.md) (N1).
- **Closes when**: the two benchmark jobs pass and the comparison shows no recorded own-checker verdict changed with the fix.

### VF-014: H1's benchmark comparison fails on 8 verdicts that changed because `lib/benchmark/results.json` is stale, not because of symbolic references

- **Status**: closed by job `20261107-183328-vf-014-h1-isolated-run-3-of-3-the-benchm` (at `7315cda22a96`, 2026-11-07, `vm-1`): the comparison of H1's own-checker verdicts with H1's parent's passed (0.2 s): 'verdicts changed: 0', the only new runs the 24 of the swaps cases H1 added. The stale `results.json` was the cause, not H1.
- **Raised**: 2026-11-07 on `vm-1` (run with `--memory 8G --workers 2`). Job
  `20261107-041414-symbolic-references-in-the-own-checker-h` at `73c514ad00a7`: step 1 (the whole benchmark on the own
  checker, 557 runs) passed; step 2 (compare with job `20261106-201041`) exited 1.
- **Found**: 8 own-checker verdicts differ from `lib/benchmark/results.json`, all on three conformance cases whose
  recorded verdict was `unverifiable` because of a class-initializer gap: `boom/1` (strict, advised: unverifiable ->
  violation; assume: verified -> violation), `inherited/1` (same three), `quiet/1` (strict, advised: unverifiable ->
  verified). The same cases account for the 4 "clauses grown" (1 -> 230) and the 3 "paths or merges changed" (paths
  None -> 1, merges None -> 0): the recorded runs stopped at the gap and solved nothing. 201 runs are "new" (cases the
  recording predates). The new verdicts agree with JBMC's recorded ones (`boom` violation, `quiet` verified). This reads
  as the own checker having gained class initializers since the recording, not as an effect of H1, but the job does
  not isolate the two: no run in the recording exercises a merge of different references, so H1's "same run as before"
  claim is untested by it, apart from the absence of any other changed run. I did not verify the class-initializer
  attribution against the git history of `lib/src/bmc/`.
- **Needs**: the foundations-heap loop (or whoever owns `lib/benchmark/results.json`) regenerates the recording on the
  current engine, so that the reference includes the 201 new runs and the class-initializer verdicts, then resubmits
  unchanged (`pipeline.py resubmit 20261107-041414-symbolic-references-in-the-own-checker-h`). Alternatively compare
  against a run at H1's parent commit, which isolates H1.
- **Tracked in**: `llm-dlc/loops/foundations-heap.md` step H1 (not yet updated).
- **Closes when**: the resubmitted job passes against a recording made at a commit without H1, or H1's parent.
- **Isolated runs** 2026-11-07 on `vm-1`: jobs `20261107-164450-vf-014-h1-isolated-run-1-of-2-the-benchm` (at H1's parent `b927e5df1be9`) and `-run-2-of-2-` (at H1 `ddbb54bac206`) both passed in 2m42s and 2m45s. Their outputs (`lib/target/benchmark-native.json`) stay in each job's `outputs/` and were not applied to the working copy (the files differ from the jobs' commits). The comparison job the descriptions name is the submitter's to queue; the entry stays open until it passes.
- **Closed** 2026-11-07 on `vm-1`, by the job above, run after runs 1 and 2 (`20261107-164450-…`) passed.
- **Fresh benchmark** 2026-11-07 on `vm-1`: job `20261107-183709-vf-014-a-fresh-lib-benchmark-results-jso` (at `c9995ae17d82`) passed in 1h37m (peak 6.0 GiB against an estimate of 4.5): no false success or alarm on any engine, mode or staging policy. `lib/benchmark/results.json` and `RESULTS.md` were replaced by collect (applied, no conflicts), so the stale file is gone.

### VF-019: under `auto --confirm`, the six nullable and may-alias claims of H2 get "no engine wrote a harness", which the conformance test counts as a disagreement

- **Status**: closed by job `20261107-172721-nullable-and-one-array-parameters-in-pro` (at `a1e29ec6a2e7`, 2026-11-07, `vm-1`): both ignored conformance tests passed.
- **Raised**: 2026-11-07 on `vm-1`. Job `20261107-043420-nullable-and-one-array-parameters-in-pro` at `d404b15cbac6`
  (heap stream, H2's first step).
  - Step 1's `the_corpus_agrees_with_the_jvm_under_jbmc_and_auto` passed.
  - `the_corpus_agrees_with_the_jvm_under_auto_confirm` (`tests/conformance.rs:859`) failed with 20 disagreements.
- **Found**: 84 cases, 166 claims, 332 runs. The 20 disagreements are of two kinds:
  - **8 are VF-009's**: `boomTwice` and `enumBroken` at `n=0`, under strict and assume, unchanged.
  - **12 are new**: the six claims H2 widened, under `--gaps Strict` and `Assume`, each reported as "no engine wrote
    a harness". The claims are `twoArrays` with `may alias a,b` (two claims), `length` with `nullable a` (two), and
    `lengthOrMinusOne` with `nullable a` (two).

  The job's description expected these six to be refused under JBMC and `--confirm` (JBMC can't take a nullable or
  aliased input). So the refusal happens, but `--confirm` reports it as no harness at all, not as a named refusal,
  and the test counts it as a disagreement with the JVM. Not yet read in the code: whether `--confirm` refuses with
  a reason, or fails to make a harness and says nothing.
- **Needs**: `--confirm` refuses these with a named reason (an unverifiable result naming the input JBMC can't
  take). The test then reads a named refusal as no verdict, not a disagreement, as the heap stream's rule says:
  "`--confirm` refuses rather than confirming a different claim". This must not weaken the test: an unnamed "no
  harness" stays a failure. For the cleanup loop's jbmc stream, with VF-009, since the same test closes both.
- **Tracked in**: [`llm-dlc/loops/cleanup-jbmc.md`](../llm-dlc/loops/cleanup-jbmc.md) (J1).
- **Closes when**: job `20261107-043420-nullable-and-one-array-parameters-in-pro`, resubmitted unchanged at a fixing
  commit, passes.
- **Closed** 2026-11-07 on `vm-1`: job `20261107-172721-nullable-and-one-array-parameters-in-pro` (at `a1e29ec6a2e7`), the same job resubmitted after VF-009's fix, passed: both ignored conformance tests, `the_corpus_agrees_with_the_jvm_under_jbmc_and_auto` and `the_corpus_agrees_with_the_jvm_under_auto_confirm`, in 1236 s. The six claims read as refused by name, no verdict, as the job expected.

### VF-017: examples 150, 151 and 152 fail on the result schema, which has no `object` parameter kind

- **Status**: closed by jobs `20261107-164043-example-150-crosscut-retry-throttle-a-re`, `-151-` and `-152-` (at
  `e7270fd85890`, 2026-11-07, `vm-1`): each passed in about 6 s with `example:as-expected`, 5 outputs applied each.
  The schema fix landed, and the three results are recorded.
- **Raised**: 2026-11-07 on `vm-1`. Jobs `20261107-064330-example-150-crosscut-retry-throttle-a-re`,
  `20261107-064331-example-151-…` and `20261107-064331-example-152-…`, at `224431e7bb68` (heap stream).
- **Found**: each fails within 5 s, after `jvmcontract equivalence` exits 0, as `build.py` validates the result:
  `result.json: 'object' is not one of ['primitive', 'array', 'record']`. The path in the schema is
  `$defs/statement/properties/domain/properties/parameters/items/properties/kind` in
  `examples/schema/result.schema.json`. It is unchanged at `main` (`34e1d87b`), so the three examples can't be
  recorded there either. H2's object parameters write `kind: object`, and the schema was never extended for them.
- **Needs**: the schema allows `object`, with whatever else an object parameter's domain entry carries (its
  constructor, nullability, aliasing: check the statement jvmcontract writes). Then a `test_build.py` case
  validating such a result. For the cleanup loop's examples stream.
- **Tracked in**: [`llm-dlc/loops/cleanup-examples.md`](../llm-dlc/loops/cleanup-examples.md) (E1).
- **Closes when**: the three jobs, resubmitted after the fix, pass with each example's expected verdict: 150
  verified; 151 a violation differing only in `result == throttle`; 152 verified within the constructor-made domain.

### VF-016: examples 160 and 161 fail before any proof: their subject is a caller the patch doesn't change

- **Status**: closed by jobs `20261107-165152-example-160-a-changed-refill-helper-prov` and `20261107-165153-example-161-a-refill-helper-aligned-to-t` (at `35a9ea8fadaa`, 2026-11-07, `vm-1`): both passed as expected.
- **Raised**: 2026-11-07 on `vm-1`. Jobs `20261107-053635-example-160-a-changed-refill-helper-prov` and
  `20261107-053635-example-161-a-refill-helper-aligned-to-t`, at `85ee8db14dfb` (summaries stream).
- **Found**: each fails in 0.2 s with "the patch does not change the subject file
  examples/apps/crosscut/src/main/java/net/terminalvalue/crosscut/ratelimit/RetryAfter.java"
  (`examples/tools/build.py:3523`). The examples are about a changed helper, `TokenBucket`, proved on its own and
  then used in its caller's proof. So the subject (`RetryAfter#nanosUntilToken`) is the caller, and the patch only
  touches `TokenBucket.java`. The check is the same one VF-002 trips on, for another reason: there the patch creates
  the subject, here it leaves it alone.
- **Needs**: `build.py` takes a subject the patch doesn't change, when the change is in the subject's code closure.
  Its excerpts then show the changed file. Or the examples name the helper's file and keep the caller as the
  symbol. For the cleanup loop's examples stream, with VF-002.
- **Tracked in**: [`llm-dlc/loops/cleanup-examples.md`](../llm-dlc/loops/cleanup-examples.md) (E1).
- **Closes when**: both jobs, resubmitted after the fix, pass with their expected verdicts: 160 verified with
  `lastAfter` shared, 161 a violation with no helper shared.
- **Seen again** 2026-11-07 on `vm-1`, in jobs `20261107-163050-example-160-a-changed-refill-helper-prov` and
  `20261107-163051-example-161-a-refill-helper-aligned-to-t` (at `d32ddc64d1a4`, resubmitted by the cleanup loop's
  examples stream). The subject check is fixed: the patch applies, the crosscut tests run, and `jvmcontract
  equivalence` runs (0.4 s; it exited 0 for 160 and 1 for 161, which for 161 is the expected violation). Both then
  fail in `build.py` after the proof, validating the result: `result.json: Additional properties are not allowed
  ('proofCache' was unexpected)`. `claim_scope` (`examples/tools/build.py:795`, from `85ee8db`) writes
  `scope.proofCache` for a B9 proof with the proof cache, but `examples/schema/result.schema.json` (statement's
  `scope`, around line 1161) doesn't list it, and is unchanged at the current `main`. **Needs**: the schema allows
  `proofCache` in a claim's scope, with a `test_build.py` case validating such a result; the cleanup loop's examples
  stream. Then resubmit both jobs unchanged.
- **Closed** 2026-11-07 on `vm-1`: jobs `20261107-165152-example-160-a-changed-refill-helper-prov` and `20261107-165153-example-161-a-refill-helper-aligned-to-t` (at `35a9ea8fadaa`) passed in 7 s each, 160 verified and 161 a violation, both `as expected`; the schema now accepts `proofCache`. Results applied.

### VF-010: the own checker's regression proof of `Pricing#total` sometimes runs out of time: its branch probes depend on wall-clock time

- **Status**: closed by jobs `20261107-165544-vf-010-s-reproducer-at-the-fix-pricing-t` and `20261107-165544-vf-010-s-integration-tests-at-the-fix-li` (at `f606b0d80e31`, 2026-11-07, `vm-1`): 8 of 8 alike, 64 integration tests passed. The verdict comparison is still to do (VF-021).
- **Raised**: 2026-11-06 on cvm, inline, while triaging job `20261106-203452`; seen again in full inline suite runs on
  2026-11-06 and 2026-11-07 (commits `xrrxwxny`, `vrkpmtqv`, `pkuyvwwp`).
- **Found**: `the_tools_own_checker_agrees_with_jbmc_on_integer_proofs` (`lib/tests/integration.rs`) fails now and then
  on the own checker's regression proof of `fixtures.Pricing#total` (the rounding refactor) and passes alone. Of 8
  identical runs of `jvmcontract equivalence --target 'fixtures.Pricing#total' --engine native --timeout 40`, 6 found
  the violation in about 4 s (13 solver calls, 2 of 2 divisions built in full) and 2 ran out of time at the 8th solver
  call (0 of 2 built). As read: the branch probes (`bmc/mod.rs`, `probe`) are given as long as the solver calls so far
  took, at least a second, so which side of a branch is left undecided, and with it the path order and the queries,
  depends on the machine's speed. One order leaves a query that doesn't finish.
- **Needs**: probe budgets that don't depend on wall-clock time (a count of conflicts or of solver calls, say), with
  the 8-run reproducer above showing every run alike.
- **Tracked in**: `llm-dlc/loops/engine-priorities-jbmc.md` (step 3's notes), `llm-dlc/loops/engine-priorities.md` (Next,
  item 8).
- **Closes when**: the reproducer gives the same answer in 8 of 8 runs, and a job runs the integration tests with no
  failure.
- **Reproducer before the fix, 2026-11-07 on `vm-1`** (28 CPUs, x86_64), job
  `20261107-163057-vf-010-s-reproducer-before-the-fix-prici` at `c307e721bdc3`: it did **not** reproduce here. All 8
  runs found the violation in 3.1 to 4.8 s with identical numbers (5 paths, 13 solver calls, 120989 variables, 412482
  clauses). The job's step exits 1 when all 8 agree, which it expected to be the other way round, so the job is
  recorded as failed; it is not a verdict on any code. So `vm-1` can't show the problem before the fix, and so can't
  show it gone after: the 2 of 8 runs that timed out were on `cvm` (a slower machine). Whoever fixes it should check
  the fix by the probe budget no longer reading the clock (a code check, or a count of solver calls that is the same
  across the runs), and run the reproducer on `cvm` for the before/after.
- **Closed** 2026-11-07 on `vm-1`: at the fix (`f606b0d80e31`) job `20261107-165544-vf-010-s-reproducer-at-the-fix-pricing-t` passed (8 of 8 runs found the violation, 3.1 s each, the same numbers every time: 6 paths, 12 solver calls) and `20261107-165544-vf-010-s-integration-tests-at-the-fix-li` passed (64 passed, 0 failed). Caveat: `vm-1` did not reproduce the problem before the fix either (see above), so this shows the fix is stable and breaks nothing, not that it cures the timeouts seen on `cvm`. The benchmark pair that compares recorded verdicts across the fix did not run: both jobs were killed by SIGTERM (VF-021).

### VF-009: `auto --confirm` disagrees with the JVM on `boomTwice` and `enumBroken`: JBMC's refutation at `n=0` is spurious, the own checker is right

- **Status**: closed by job `20261107-172721-jbmc-s-extra-initializers-named-and-refu` (at `a1e29ec6a2e7`, 2026-11-07, `vm-1`): the `auto --confirm` and JBMC corpus tests passed.
- **Raised**: 2026-11-07 on `vm-1`. Job `20261107-010728-jbmc-s-extra-initializers-named-and-refu` (at `254f1d7a4893`), step 2 (steps 1 and 3 passed: the corpus under JBMC and auto, and the draft report's example).
- **Found**: `the_corpus_agrees_with_the_jvm_under_auto_confirm` (tests/conformance.rs:792) has 8 disagreements, all on
  `boomTwice [assert result == 2]` and `enumBroken [assert result == 12]`, under `--gaps Strict` and `Assume`: Auto
  reports a violation at `n=0` that the JVM does not reproduce (the interpreter gives 2 and 12, the harness holds), and
  `--confirm` says the engines disagree: the own checker proves the property on every input and JBMC 6.11.0 refutes it
  on `n=0`. The same shape as VF-007 (closed by job `20261106-231317`) but on methods that run an exception handler
  twice and an enum initializer; the job's change (extra initializers named and refused in the preflight) did not
  cover them. Step 3's JBMC output ("1 of 13 failed") is the expected violation of that example.
- **Needs**: the engine-priorities-jbmc loop: why JBMC refutes `boomTwice(n=0)` and `enumBroken(n=0)` (a class
  initializer JBMC runs that the JVM does not? the `--throw-runtime-exceptions` path?), and refuse or model it.
- **Tracked in**: [`llm-dlc/loops/engine-priorities-jbmc.md`](../llm-dlc/loops/engine-priorities-jbmc.md). Deferred by
  the user on 2026-11-07, untriaged, until after the foundations loop; a candidate for the draft brief
  [`llm-dlc/loops/jbmc-upstream.md`](../llm-dlc/loops/jbmc-upstream.md) if JBMC's handling of a throwing initializer
  turns out to be the cause. Both methods are cases the engines-native stream added in Phase 5, step 3 (`ulstzomt`):
  the rest of that stream's cases agree with the JVM under JBMC and `auto` (jobs `20261107-012013`, `20261107-022319`),
  so this finding is all that is left of the engine-priorities brief's "conformance job for the native stream's step 3
  cases" (Next, item 8).
- **Closes when**: the same job, resubmitted unchanged at a fixing commit, has step 2 pass.
- **Triage run** 2026-11-07 on `vm-1`: job `20261107-163056-vf-009-triage-a-class-initializer-that-t` (at
  `2c352d909f21`, passed, 2m25s; it is evidence, it closes nothing). Step 1, the fixture
  `lib/tests/fixtures/jbmc-defects/F.java`: on the JVM `java -ea` prints `all hold, runs 4`. Stock JBMC 6.11.0 gives
  `VERIFICATION FAILED` on `wrapped`, `erroneous`, `once`, `enumWrapped`, `boomTwice` and `enumBroken`, and
  `VERIFICATION SUCCESSFUL` on `error`, alike with no flags, with `--throw-runtime-exceptions`, and with the flags
  jvmcontract passes. So the hypothesis holds: the divergence is in JBMC, not in jvmcontract's adapter. JBMC doesn't
  wrap a throw in a class initializer in `ExceptionInInitializerError` and doesn't mark the class erroneous
  (`NoClassDefFoundError` at its next use). Step 2, the corpus's two methods through `jvmcontract prove`: under
  `--engine jbmc` and `auto --confirm` both report a counterexample at `n=0` that "does not reproduce" in the
  interpreter, and `--confirm` reports the engines disagreeing, as in the entry. The log has the goto listings and each
  run's work directory. **Needs** (now more specific): refuse a target whose reachable code runs a class
  initializer that can throw (the preflight), or model the wrapping; a candidate for `jbmc-upstream.md`.
- **Seen again** 2026-11-07, unchanged (the same 8 disagreements), in job
  `20261107-043420-nullable-and-one-array-parameters-in-pro`, beside VF-019's 12. Taken by the cleanup loop's jbmc
  stream ([`cleanup-jbmc.md`](../llm-dlc/loops/cleanup-jbmc.md), J1).
- **Closed** 2026-11-07 on `vm-1`: job `20261107-172721-jbmc-s-extra-initializers-named-and-refu` (at `a1e29ec6a2e7`) passed all 3 steps: `the_corpus_agrees_with_the_jvm_under_jbmc_and_auto` and `the_corpus_agrees_with_the_jvm_under_auto_confirm` both ok, and the draft report's example gives JBMC's two failures. The resubmitted VF-019 job passed `auto_confirm` as well. A guard job, `20261107-171442-vf-009-s-guard-measured-the-41-recorded` (3 steps passed), shows the fix costs no recorded JBMC example: step 1 is as in `-000039` (only 037 differs, a JBMC defect), and no throwing-initializer line appears.

### VF-012: the own checker raises a false alarm on `conformance/leadingZerosLong/2`, so the benchmark step exits 1 and the encoding-timing check never ran

- **Status**: closed by job `20261107-033320-the-own-checker-s-encoding-timed-whole-p` (at `dc03b87fb961`, `vm-1`, 2026-11-07): both steps passed, so no false alarm and the timing comparison ran and passed
- **Raised**: 2026-11-07 on `vm-1` (run with `--memory 7G --workers 3`). Job
  `20261107-032249-the-own-checker-s-encoding-timed-whole-p` at `58b89dd9ce1c`.
- **Found**: step 1 (`lib/benchmark/run.py --engines native`) ran all 533 own-checker runs in 143 s and exited 1,
  because three runs are classed `false-alarm`: `conformance/leadingZerosLong/2` under strict, assume and advised. The
  own checker reports `violation` with witness `48` in 0.04 s (610 variables, 2114 clauses), and the JVM replay says
  `witnessOnTheJvm: holds`, i.e. the witness is spurious. The case is not in the committed `lib/benchmark/results.json`
  (new since that run, probably from the numberOfLeadingZeros change), so this is not a regression of the encoding
  timing. Step 2 (no run flagged `phasesExcess`; median seconds ratio against job `20261106-201041` at most 1.10) was
  skipped. Read from the saved JSON in the work directory: 0 of 533 runs carry `phasesExcess`, which is promising but
  is not the check the job names, and the ratio was not computed. No other reference disagreement.
- **Needs**: whoever owns the `Long.numberOfLeadingZeros` modelling in the own checker (the engine-priorities loop)
  fixes the encoding behind case `leadingZerosLong/2` or marks the case as expected-unsupported; then the job is
  resubmitted unchanged (`pipeline.py resubmit 20261107-032249-the-own-checker-s-encoding-timed-whole-p`).
- **Update 2026-11-07 (cause found, fixed in the benchmark runner)**: the own checker's witness is right, and the JVM
  replay misread it. Run inline, `jvmcontract prove ... 'conformance.Conformance#leadingZerosLong' --assert
  'result < 64' --engine native --gaps strict` reports `leadingZerosLong(arg0=0)`, outcome 64, which the JVM bears out.
  The tool writes a `long` input as a decimal string (`"0"`), and `lib/benchmark/run.py`'s `token()` took any
  one-character string for a `char` and passed its code unit: `ord('0')`, 48, where `numberOfLeadingZeros(48)` is 58.
  Every single-digit `long`, `float` or `double` witness, alone or in an array, was misread that way. This case is the
  first in the corpus whose witness is one. `witness_arguments` now reads an input as a `char` only if its declared
  type is one. `test_a_long_or_a_double_witness_of_one_digit_is_its_value_not_a_char` failed before the fix
  (`48;[48,-2,55];53`) and passes after it. Step 2's check run by hand on the job's saved
  `lib/target/benchmark-native.json`: 0 of 533 runs flagged, median ratio 0.963 (quartiles 0.871 to 1.006) over the 29
  runs of 0.1 s or more, 31.5 s against 32.0 s over the 356 paired runs. Resubmitted unchanged.
- **Tracked in**: the job's `logs/1-benchmark-own-checker-only.log`.
- **Closes when**: the resubmitted job passes (no false alarm, no `phasesExcess`, median ratio at most 1.10).
- **Result**: 533 own-checker runs, 0 flagged `phasesExcess` (reference job: 1 of 356); median seconds ratio 0.974 over 29 runs of 0.1 s or more (quartiles 0.872 to 1.002).

### VF-008: the conformance corpus under JBMC and auto: JBMC says `Verified` on `declaring`, which the JVM refutes

- **Status**: closed by job `20261107-012013-jbmc-s-stubs-on-no-path-are-no-gaps-exam` (at `8b45798e6417`, 2026-11-07, `vm-1`): step 5 ran `the_corpus_agrees_with_the_jvm_under_jbmc_and_auto` and it passed (646 s). Not the same job resubmitted, but the same test.
- **Raised**: 2026-11-06 on `vm-1`. Job `20261106-203501-examples-071-and-013-under-strict-with-t` (at `7457928f1864`), step 6.
- **Found**: `the_corpus_agrees_with_the_jvm_under_jbmc_and_auto` (tests/conformance.rs:749) reports 1 disagreement out of
  73 cases: `declaring [assert result == n + 107]`, `--gaps strict` on JBMC says Verified ("2 properties proved over
  n: int in 0.2 s; loops unwound 16 times with unwinding assertions") and the JVM refutes it. This is the unsoundness
  VF-001 describes, now on a case the strict policy was meant to cover.
- **Needs**: the engine-priorities-jbmc loop (or whoever owns the JBMC staging policy) to find why strict lets this
  proof through (a model or exception path unmodelled?), and add the case to the brief's Progress.
- **Tracked in**: [`llm-dlc/loops/engine-priorities-jbmc.md`](../llm-dlc/loops/engine-priorities-jbmc.md); see also VF-001.
- **Closes when**: the same job, resubmitted unchanged at a fixing commit, has step 6 pass.

### VF-005: example 071 under strict: the first two proofs are `unverifiable` on JDK 25.0.5 where the job expects `verified` with no gap

- **Status**: closed by job `20261107-024759-jbmc-s-stubs-on-no-path-are-no-gaps-exam` (at `854a0d8f756e`, 2026-11-07, `vm-1`): step 3, `071: the first two proofs stand with no gap`, passed, with obligations 0 and 1 verified and no gaps (the `Collection` stubs reached by JBMC's call graph and never entered), after the preflight's index fix (`xmslpytz`). Not the same job resubmitted, but the same assertion.
- **Raised**: 2026-11-06 on `vm-1`. Job `20261106-203501-examples-071-and-013-under-strict-with-t` (at `7457928f1864`), step 3 (steps 1, 2, 4 and 5 passed: 013 under strict, and the contract library recorded on this JDK).
- **Found**: the assertion that obligations 0 and 1 of example 071's result are `verified` with no gaps fails: they are
  `unverifiable` with gaps `jdk-reference-method:java.util.Collection.toArray()...@jdk-25.0.5` and
  `jdk-primitive-method:java.util.Collection.isEmpty()Z@jdk-25.0.5`. Step 2 ran the example's own build as expected,
  so the example stands and the expectation about the models (Enum and List) is what does not hold: the models were
  not enough on JDK 25.0.5, or the recorded library does not cover `Collection`. (The 41-example job saw 071#0 and 071#1 unresolved on `Enum.<init>`/`List.of`, a different gap set.)
- **Update 2026-11-07**: job `20261107-012013-jbmc-s-stubs-on-no-path-are-no-gaps-exam` (at `8b45798e6417`, `vm-1`) step 3 fails
  in a new way: the stubs on no path are now named as "no gaps" in the output (`note: JBMC's call graph reaches 2 stubs
  ... never enters ... no gaps: Collection.isEmpty(), Collection.toArray()`), but obligations 0 and 1 are still
  `unverifiable` with an empty gap list, where the job expects `verified`. Steps 2 (071 build), 4 (013 under strict) and 5 (corpus) passed.
  So the gap is gone and the verdict is not: something else in the strict path still withholds the proof.
- **Needs**: the submitter to say whether the `Collection` methods should be modelled or the expectation relaxed, and
  why an obligation with no gaps is `unverifiable` (see the verifier-output.txt of the job's 071 output).
- **Tracked in**: [`llm-dlc/loops/engine-priorities.md`](../llm-dlc/loops/engine-priorities.md).
- **Closes when**: the job, resubmitted unchanged at a commit that fixes it, passes step 3.

### VF-007: engine-priorities step 3: escaping exceptions: `auto --confirm` disagrees with the JVM on 12 claims, and an integration test times out

- **Status**: closed by job `20261106-231317-jbmc-s-defects-under-confirm-the-unmaske` (at `14607996bdca`, 2026-11-06, `vm-1`): the same three commands as `20261106-203452`, all three steps passed (33m53s, peak 1.3 GiB). The `Pricing#total` timeout did not recur.
- **Raised**: 2026-11-06 on `vm-1`. Job `20261106-203452-jbmc-s-escaping-exceptions-named-and-ref` (at `ffb68ef59525`), steps 1 and 3. Step 2 (corpus under JBMC and auto) passed.
- **Found**: step 3 (`the_corpus_agrees_with_the_jvm_under_auto_confirm`, tests/conformance.rs:689) has 12
  disagreements, all on methods that catch an exception (`caught`, `caughtAsRuntime`, `nestedHandler`, with `n=0`):
  Auto under `--gaps Strict` and `Assume` reports a violation the JVM does not reproduce (the harness holds), and
  `--confirm` says the engines disagree: the tool's own checker proves `n != 0 || result == -1` and JBMC refutes it on
  `n=0`, while the interpreter gives -1. So JBMC's counterexample is spurious on caught exceptions (not the checker).
  Step 1: integration test `the_tools_own_checker_agrees_with_jbmc_on_integer_proofs` (tests/integration.rs:1431) got
  Unverifiable ("the solver did not finish within the time limit") for `fixtures.Pricing#total`, expected Violation;
  62 other tests passed (703 s). That one may be a time limit on a 2 CPU job rather than a logic fault: not rerun to tell.
- **Needs**: the engine-priorities-jbmc loop: fix the handling of caught exceptions in the JBMC path, and decide whether
  the `Pricing#total` test needs a larger solver limit or a fixed expectation.
- **Tracked in**: [`llm-dlc/loops/engine-priorities-jbmc.md`](../llm-dlc/loops/engine-priorities-jbmc.md).
- **Closes when**: the same job, resubmitted unchanged, passes all three steps.

### VF-006: engine-priorities step 4a: the 41-example gap-table job fails on a schema error, so no table exists

- **Status**: closed by job `20261107-000039-the-41-recorded-jbmc-examples-under-stri` (at `98bab48570e6`, 2026-11-07, `vm-1`): all three steps passed (4m22s, peak 1.1 GiB); 41 examples, 43 obligations in the table on both engines. 5 of 43 obligations differ in status between jbmc and native (013#0, 035#0, 052#0, 071#2, 127#0), as the brief wanted listed; 6 native obligations have no verdict at a gap (013#0, 037#0, 071#0, 071#1, 071#2, 127#0), and 037#0 is refused at a JBMC defect. Those are results for step 4a, not failures of the job.
- **Raised**: 2026-11-06 on `vm-1`. Job `20261106-204220-the-41-recorded-jbmc-examples-under-stri` (at `61f5e48d1abf`).
- **Found**: steps 1 and 2 stop at "result.json: Additional properties are not allowed ('sat' was unexpected)" on
  example 013, in the result schema check of `build.py`'s attempt. Only 9 of the 41 examples reached the table (32 skipped as "not format 2"), so step 3's assertion `9 examples in the table, not 41` also fails. The same schema complaint ('newProblems' unexpected) is in older B12 results, so the result schema may lag the writer.
- **Update 2026-11-06**: rerun `20261106-231837-the-41-recorded-jbmc-examples-under-stri` (at `835d5f28cbfd`, `vm-1`) fails again in a new way: step 2 (own checker) exits 1 at "result.json: Additional properties are not allowed ('phasesExcess' was unexpected)" on a `jvmcontract prove` attempt (attempt 018), so `sat` is fixed but the schema still lags the writer on another field. Steps 1 passed. Only 12 of 41 examples reach the table (29 skipped as "not format 2"), so step 3 again fails with `12 examples in the table, not 41`. Example 013 differs from its expected verdict (013#0 unresolved on `TermOrder.<clinit>`); 071#0 and 071#1 are unresolved on `Enum.<init>`, `List.copyOf`, `List.of` (see VF-005).
- **Needs**: the submitter (engine-priorities step 4a): add `sat` and `phasesExcess` to the result schema (or stop writing them; check every field the writer emits against it), check that the 41 examples carry format-2 results with gaps recorded, then resubmit.
- **Tracked in**: [`llm-dlc/loops/engine-priorities.md`](../llm-dlc/loops/engine-priorities.md).
- **Closes when**: the job, resubmitted, passes with 41 examples in the table.

### VF-004: the CBMC 6.11.0 source-reading job's grep for `run_property_decider` matches nothing

- **Status**: closed (job `20261106-194328-cbmc-6-11-0-s-source-times-runtime-post`, passed 2026-11-06 at `3feadaf0f7a2`: the corrected grep matched and all three checks found their strings)
- **Raised**: 2026-11-06 on `vm-1` (run with `--memory 8G --workers 2`). Job
  `20261106-192959-cbmc-6-11-0-s-source-times-runtime-post` at `b4c0164b852f`.
- **Found**: both files download (sha256 in the log) and step 1 prints the `== bmc_util.cpp: run_property_decider`
  header, then exits 1 after 0.4 s with no further output. Under `set -euo pipefail` the next command,
  `grep -n -A45 "^decision_proceduret::resultt run_property_decider" bmc_util.cpp`, matched nothing: that return type
  and line layout is not how 6.11.0 declares the function (likely a different return type or the name on its own line
  after the type). So the job never reached the `Runtime Solver` / `Runtime Post-process` / `finish_eager_conversion`
  checks. This is a defect in the job's step, not a finding about CBMC. I did not edit the step.
- **Needs**: the submitter resubmits with a pattern that matches (for instance `grep -n -B2 -A45 "run_property_decider("`),
  or drops the `-n -A` display and keeps the three `grep -q` checks.
- **Tracked in**: the job's `logs/1-fetch-and-show-cbmc-6-11-0-s-s.log`.
- **Closes when**: the corrected job passes.

### VF-003: Bitwuzla 0.8.2 builds but the installed binary cannot load `libcadical.so`

- **Status**: closed (job `20261106-194049-bitwuzla-0-8-2-built-from-source-cadical`, passed 2026-11-06 at `66dd857b6891`: CaDiCaL linked static, `bitwuzla --version` 0.8.2, three smoke queries gave the expected sat/unsat, C API through pkg-config works)
- **Raised**: 2026-11-06 on this 24-CPU host (run with `--memory 8G --workers 2`). Job
  `20261106-192008-bitwuzla-0-8-2-built-from-source-for-the` at `3853fcc7e8b7`.
- **Found**: `lib/solvers/bitwuzla/build.sh 0.8.2` downloads, compiles (217 targets, 24 s, peak 1.9 GiB) and installs into
  `~/tools/bitwuzla/bitwuzla-0.8.2`, then its check exits 127: `bitwuzla: error while loading shared libraries:
  libcadical.so: cannot open shared object file`. The shared-library build links CaDiCaL as a shared subproject, but
  no `libcadical.so` exists anywhere under `~/tools/bitwuzla`: meson did not install it (or no rpath points at it).
  Deterministic; not a resource problem. The partial install is left in place.
- **Needs**: whoever owns the solver comparison fixes `build.sh`: install CaDiCaL's library into the prefix with an
  rpath, or build CaDiCaL static, and check with `ldd` before the version smoke test.
- **Tracked in**: the job's `logs/1-build-bitwuzla-0-8-2.log`.
- **Closes when**: the job, resubmitted after the fix, passes.

None yet.
