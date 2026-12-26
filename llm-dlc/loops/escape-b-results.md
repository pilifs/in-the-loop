# Which guards the quick run leaves out

Part B of the work on escaped defects, 26 December 2026, on `224688f36c1a`. A guard is a test that a
[record of an escaped defect](../regressions/README.md) names. The quick run leaves some of them out, and until now
it didn't say so.

## The inventory matcher

The [check of the action inventory](../../factory/test_commands.py) once refused a listed Rust function because its
pattern knew `pub(crate) fn` only. `26a3d5be5da4` had already corrected the pattern, without a test of its own.
The pattern is now the function `declared`, which the inventory check and a new quick test share.

| Pattern of | Real `run` in `agents/git.rs` | Eight forms of a declaration | Absent name and five look-alikes |
|---|---|---|---|
| `98e7268abd4b`, where the defect was found | not found | misses the three with `super` or `in` | none found |
| `26a3d5be5da4`, the correction | found | all found | none found |
| this round | found | all found | none found |

The look-alikes are a longer name at either end, a comment, an indented call and an import. The Rust forms are `pub(crate)`, `pub(super)` and
`pub(in crate::...)`. A plain `pub fn` isn't among them, and the inventory lists none.
[The record](../regressions/esc-73221f6cd91d47faa80456236431a888.json) stays `pre-existing` and has its guard and fix now.
No second record was needed.

The related control for a finding that nobody has recorded was already isolated in `5984d052974d`. It looks in a temporary
folder before and after adding a record. [That record](../regressions/esc-f8fcbe02fc3a4fa1a7e2269cbabb234b.json) only lacked its fix.

## The power cut guard

The [record](../regressions/esc-0c51c7c1de9b45ee869e31ec913d6162.json) had a comparison for the defect but none for its guard.
The program inside [the guard](../../engine/tools/test_power_cut.py) ran once against the simulator of three revisions,
in a temporary folder under the limits of `experiment.py`. It took about 0.1 s each time.

| Simulator of | Exit | Child collected before the disks go | Guard |
|---|---|---|---|
| `60532d27d239`, before the fix | 143 | no | fails |
| `e464817dca27`, the fix | 143 | yes | passes |
| `224688f36c1a` | 143 | yes | passes |

This compares the program alone. The registered test itself takes over 0.2 s and didn't run. The record keeps that as a gap, which the
user's next integrated run closes.

## Two guards that the selection didn't reach

Both files were named in a record, and a change to one of them alone didn't choose the test that guards it.

**The power cut simulator** is imported only by a program that the guard starts as a string, so no import of the test file shows it.
The guard now names `power_cut.py` in its code, and the existing rule for files that a test names does the rest. A
[fixture](../../lib/tools/test_changed_selection.py) copies the real guard beside a made-up simulator and checks the choice with an empty and a filled cache,
and that another file of the folder doesn't choose it.

| One changed file | Test files before | After |
|---|---|---|
| `engine/tools/power_cut.py` | 5 | 7, the guard and the fixture that names it |
| `engine/tools/crowd.py` | 3 | 3 |
| `llm-dlc/tools/opencode_transcript.py` | 246 | 246 |

Following every program inside a string was the alternative. It would add new files to 17 test files, mostly because a made-up program
imports a name that the repository has too. That is too much noise for one real case.

**The OpenCode transcript** has no real connection to the test that its [record](../regressions/esc-7cdd9a4125c14f88adbe77a7c7e4a98e.json) names.
In a temporary copy the test still passed after the transcript's half of `821bcc8c6522` was undone, and failed after the reader's half was undone. It never
loads the transcript module. So the selection stays as it is. No quick test covers the transcript's half. That guard belongs to the
owner of the offline clients, who has the evidence.

## The run names the guards it leaves out

`test_costs.py run --changed` compares the guards of the related records with its own plan and then with its receipt. It prints a line for
each guard that isn't shown as passed, and keeps all of them as `guardSelection`. The [guide](../../lib/README.md#tests) lists the words.
The [receipt check](../../lib/tools/guard_evidence.py) behind `factory test guards` decides on the results, so both say the same about a run. The slow
policy and the meaning of a pass are unchanged. If the comparison fails before or after the run, or a linked guard can't be found in the test register, the run says
"not compared", leaves the key out and goes on. An empty list only means that nothing is linked.

For each of the 30 production files that an escape's record names, changed alone, as in the assessment of 26 December:

| Of 55 pairs of file and guard | Assessment | Now |
|---|---|---|
| Would run | 32 | 32 |
| Left out by the time filter | 21 | 22 |
| Test file not reached | 2 | 1, the OpenCode transcript |

| Time on this machine, cache filled | Median | Most |
|---|---|---|
| Choosing the tests, before | 1,534 ms | 1,933 ms |
| Choosing the tests, now | 1,475 ms | 1,864 ms |
| Comparing the guards | 13 ms | 94 ms |

All 30 files at once name 33 guards, which takes 249 ms. The comparison reads the small records and the sources of their guards, and goes through the
test register in memory once. It doesn't scan the repository or start a test.

**One price.** The runner now uses `guard_evidence.py`, so a change to that file reaches 245 test files instead of 5. That is as many as for
`guard_links.py` and the runner itself. No other file of the 30 reaches more tests, except the simulator above.

In a temporary copy the comparison was broken in ten places, one at a time, among them an ignored time filter, an ignored tier and a missing result that
counts as a pass. The tests noticed each one.

## An engine test that sometimes fails

`report::a_report_detaches_an_already_unlocked_reader_before_rendering` in [`report.rs`](../../engine/cli/src/report.rs) failed on the first try in quick run
`efdc510588e444929fe1d4533a8259d5` and passed when repeated. Its own lock was refused with `WouldBlock`. Nothing in this round touches the engine.
Of 342 recorded runs of this test on this machine, 4 failed, between 24 and 26 December. The cause isn't known.
[The record](../regressions/esc-f082243f5514459bb2f5136c7f54defc.json) says what to check next. Nothing was changed.

## What stays open

| What | Why it waits | Owner | Next check |
|---|---|---|---|
| Two observations of VF-138, a test that failed because of the terminal colours of Python 3.14, and one that failed with an old local binary | The assignment keeps cases of the environment for a later slice. No record was added, so nothing is counted twice. | LAB, once the user assigns the slice | For the colours, start with and without colour on a controlled stream, then the intended write failure. For the binary, first decide how an unknown, absent or stale build is reported. |
| [The Appendable test](../regressions/esc-7c97847ac4bc405a991e08d6990f386a.json) | Its comparison covers the choice of the JDK only, with stand-ins. That is no proof for the whole test, so its guard stays unproven. The record already said so and wasn't changed. | Integrated test operator | The user's next integrated run |
| The power cut guard | Over 0.2 s | Integrated test operator | The same run |
| A guard for the OpenCode transcript | No quick test covers that half | Offline client maintainers, part H | One small case in the offline transcript tests |
