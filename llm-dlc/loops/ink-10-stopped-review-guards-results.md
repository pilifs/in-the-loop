# Results: guards for stopped reviews and run decisions (round ink-10)

Part E of the work on escaped defects, 26 December 2026. INK built it, in-r reviewed it. Only tests, records and text changed.
Everything ran on made-up queues and runs in temporary folders.

## The four guards

Each guard of the [four records](../regressions/README.md) of round door-1 ran alone, as it stands in this change, against the code of
each revision. `3c5af090fe26` is the revision that was handed over.

| Guard in `test_queue_order.EndedReview` | `3c5af090fe26` | `71ae95782d6a` | `3fc4f3c56aa1` | `b1a25c4b6a47` |
|---|---|---|---|---|
| `test_a_round_that_finished_must_have_made_a_commit` | fails: the review counts as one that can be ended | fails | passes | passes |
| `test_an_old_ticket_of_another_run_does_not_start_the_flagged_session` | fails: the start is attempted | fails | passes | passes |
| `test_the_author_gets_the_final_pass_even_if_the_review_only_wrote_notes` | fails: skipped, no start | fails | passes | passes |
| `test_a_trial_run_stores_nothing_with_the_writer_either` | fails: the trial run accepts | fails | **fails** | passes |

So the trial run was repaired by `b1a25c4b6a47`, not by the commit that repaired the other three. Its record had no fix so far.
in-r ran the guards as they were on the line before this change, on every revision of the table but `71ae95782d6a`, with the same result.

### The trial run

A separate script ran `release NAME --end-review --dry-run` with a stand-in writer, once for each gap, and looked at what was left behind:

| Missing | `3fc4f3c56aa1` | `b1a25c4b6a47` |
|---|---|---|
| the brief's text | accepted, one file written | refused, nothing written |
| its approval | accepted, one file written and an approval issued | refused, nothing written or issued |

## What the tests missed

18 deliberate faults were put into copies of the code, one at a time. Of the quick tests for these decisions, 17 on the line before this
change, 4 faults were noticed. The other 14 are noticed now. Without a fault all of them pass in the same copies. The slower tests didn't
run, and may notice some of the 14: one of them checks that a second stop keeps its time.

in-r then asked for two sharper checks, that each ticket gets its own answer and that a question knows of a commit since the last one.
Three more faults, made for these, are noticed too.

| Decision | Faults that are noticed only now |
|---|---|
| a finished round | rounds without a commit are left out of the count |
| an old ticket | a review under a made-up name in the ended work's workspace. A finished ticket of the flagged run is refused |
| the author's final pass | an earlier review's end counts for this one. The pass goes to the reviewer. Base and head are swapped. It is bound before it starts |
| the trial run | an altered text of the brief is accepted |
| a stop and the next compaction | `continue` or silence takes the stop back. A second stop restarts its time. A compaction asks nothing while a stop stands |
| the copy of the scratch | a failed copy isn't said at `stop --now`. The copy comes after the question |

Work that is still allowed goes on: the final pass starts once, with the author's session, and a ticket that has been
carried out is only reported, also for the flagged run. The other brief, the flagged sessions and the earlier history stay as they were.

## VF-157

[VF-157](../../verification/findings.md#vf-157-a-stop-didnt-reach-two-runs-for-hours-and-their-newest-work-was-only-in-scratch) is **no escape**,
and gets no record. Before `495e52b01891` the help said "end the run after the cycle under way", and the guide said that a cycle always
finishes and that only a compaction with no commit is put to the watcher. The runs did that. Reaching the agent during its turn, asking at every
compaction and copying the scratch are new requirements. What the review of the first part found was repaired before its handoff.

One fault is left in what was built for it, [`cycles +0`](#cycles-0-takes-a-stop-from-the-agent). It came with the new behaviour and has a
record of its own. It has nothing to do with the hours that the two runs went on.

Two of the three tests that the plan names take 0.27 and 0.33 seconds, so they belong to the slower set and didn't run here. The new quick
cases cover the next compaction, the later command, the unrelated run and the order of the copy. The user's next slower run covers the rest.
A restarted controller is covered by `ControllerEnd.test_cycle_zero_is_scoped_to_its_controller_even_after_interrupted_delivery`, which is quick.

## Two new defects

Both are recorded and **not fixed**. INK keeps track of them, and the user decides whether and by whom they are repaired.
in-r repeated both, with a made-up stop and a made-up scope.

### An experiment does not start for an agent with a memory limit

[Repaired in round ink-11](ink-11-limit-and-stop-results.md#an-experiment-starts-for-an-agent-with-a-memory-limit). It was:

`python3 lib/tools/experiment.py -- COMMAND` answers "Cannot move an experiment outside its current limits. Queue it as a job." for every
agent that has the limit of [VF-152](../../verification/findings.md#vf-152-an-agents-own-script-without-a-memory-limit-took-down-its-whole-window-and-other-sessions-work).
The limit puts each Python program into a scope of 16 GiB before it begins, and `experiment.py` leaves no scope that has a limit. It knows only
its own scopes and those of jobs, whose limits it keeps.
`replay.py break` and `replay.py save` without a case name ask the same check. Seen on 26 December by INK, for whom the limit is on.
The experiments of this round ran in the form that `CLAUDE.md` gives for a probe, with the limits of `experiment.py`: 1 GiB, no swap, one minute.

To check a repair: a program in a scope of 16 GiB made by the memory limit starts an experiment, which runs under 1 GiB. As a control, a
program in an unrelated scope with a limit is still refused, and a job keeps the limits it has.

### `cycles +0` takes a stop from the agent

[Repaired in round ink-11](ink-11-limit-and-stop-results.md#only-more-work-takes-a-stop-back). It was:

After `single_run.py stop NAME`, `cycles NAME +0` changes no count, but it removes the note that the agent would read after its next tool
call. The stop stays on record, and `status` says "the cycle ends by itself". The run then stops only at the end of its cycle, which can take
hours. sp-r named the case in the review of VF-157 as an unlikely one. It was repeated here on a made-up run.

To check a repair: after a stop and `cycles +0` the note is still there, and `status` says that the agent is told after its next tool call. As a
control, `+1` takes back both the note and the stop, and `-1` leaves both.
