# One review and test procedure for pairs

**Historical Q227 edition 1.** The adopted [test decision table](../../llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays),
[participant procedure](../mailbox.md) and [review instructions](../../.claude/skills/pairs/pair.md)
supersede this proposal at the coordinated switch. The original proposal below is retained for comparison.
Its proposed edit and draw exceptions were rejected.

## Procedure at the time of the proposal

Read the assignment first. [The pair procedure](../../.claude/skills/pairs/pair.md)
bars even one named slower test under a quick-only order. The narrower
order wins over the general one-test allowance in [CLAUDE.md](../../CLAUDE.md#tests)
and the [operating notes](../../llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays).
A direction to exclude slower methods still applies to automatic
inclusions. Inspect the selection. If it can exceed permission, run only
a demonstrably permitted subset and identify the gap. A preview, a
partner's success and this proposal cannot widen an assignment.

## Proposed replacements

The quoted passages and table below are the exact proposed text.
Keep other passages, including promotion, proofs, examples, holds, real
breaks, advice decisions and trusted delivery, unchanged. Put the table
in the operating notes once. Both shorter guides point there.

### Operating notes

Replace the opening through the paragraph about the old name of the
slower run under “A commit runs the quick tests and the replays”.
Keep the replay discrepancy procedure and historical rationale.

> **Choose the narrowest authorized scope.** Under the standard quick
> procedure run `python3 lib/tools/test_costs.py run --changed` before
> committing. Add `--from BASE` for a series. Omit it on a hand-resolved
> merge to compare each parent. First preview the same request with
> `--dry-run`. Keep the full preview. Review all selected targets,
> exceptions, discovery gaps and possible redraws. A preview shows one
> selection. It proves neither permission nor execution.
>
> In this procedure “quick tests only” permits the standard quick command
> and its automatic selections within the assigned scope. An explicit
> file, method, runtime or exclusion limit narrows that scope. Never use
> the standard command to override one.

| Situation | Proposed action |
| --- | --- |
| Standard quick change or series | Run the reached quick targets and selected replays. The three repository-wide suites are part of the standard selection when reached. They are `factory/test_borders.py`, `llm-dlc/tools/test_architecture.py` and `verification/test_workflow_replay.py`. Their eligible methods bypass the timing filter. Other tier rules still apply. |
| Edited test or automatic sample | Within the standard command, an edited method or a draw for remeasurement can run despite an earlier high timing. Do not choose the draw, retry to obtain one or invoke the method separately. Use this run's evidence for the actual selection and attempts. |
| Explicit exclusion of slower methods | Exclude high methods even in mandatory suites, edits and possible draws. If the changed command could include one, preview permitted files by name. Omit a whole file if its own selection cannot comply. Name omitted checks and owed replays. Report any unsatisfied requirement to its owner. |
| Permission for one file | Preview and run `python3 lib/tools/test_costs.py run FILE` for that file alone. Named files have no draw. Naming a whole suite retains its whole-suite behavior. This is no authority for the changed series, additional suites or replays. Direct Python or unittest execution can bypass the filter. |
| One named slower check | Only outside quick-only or stricter limits, one slower test may run by name, once, when it tests the exact change. Document why, its selector and outcome. This allowance never overrides tier, resource or queue rules. |
| Full slower run | Only the user chooses when to run `python3 lib/tools/test_costs.py run --changed --from BASE --slow` on the integrated line with full recorded history. BASE is the last covered commit. The old spelling `--indirect` has the same restriction. No agent initiates either, including through delegation. |

> A method is high when all three retained times exceed 0.2 seconds.
> Exactly 0.2 is within the limit. A shorter history can still select a
> method. Missing timings supply no proof of speed. In a fresh isolated
> cache use only the approved timing baseline at
> `in-the-loop/python-case-seconds.json`. Never clear history to admit
> a test. On a timing stop, truncated preview, unresolved identity or
> uncertain selection, recover the permitted inputs and preview again.
> If compliance is still unclear, leave that part out, name the precise
> uncertainty and ask for direction. Continue independent permitted work.
>
> Report the scope, base and candidate, run ID, attempts, passes, skips,
> retries, pending or excluded checks and replay differences. Name the
> slower checks left out, with a list by path when long. Record missing
> evidence explicitly. A draw, a zero exit and an unstarted target
> cannot establish a particular pass.

### CLAUDE.md

Replace the start of the precommit test bullet through the one-test
allowance. Keep the sentences on example checks and shared code.

> Follow [the quick-test decision table](../../llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays)
> before committing. Preview the authorized selection. Run
> `python3 lib/tools/test_costs.py run --changed` within that scope,
> adding `--from BASE` for a series. A stricter assignment controls.
> Explain any replay difference. Report actual coverage and omissions.
> No slower test by name under a quick-only order. The full slower run
> stays with the user.

### pair.md

Replace the quick-only paragraph in “Converge and return to trunk”.

> Apply [the quick-test decision table](../../llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays).
> Agree who checks the final series. For just a file, preview the named
> quick selection and use `python3 factory test run FILE`. Never start
> the file directly under a quick-only order. Identify checks you ran
> yourself. Label any claim accepted without independent verification
> **taken over unchecked**, naming the source, scope and gap.
>
> For mutable fixtures, independently retain the permitted inputs or
> immutable references, relevant versions, digests, expected result,
> actual output and run evidence before the fixture changes. A digest
> alone cannot reproduce missing bytes. Use approved custody and keep
> private material out of reports. If Antigravity cannot run an isolated
> check, record the exact refusal. A partner may run the same check in
> their own permitted isolation only after confirming authority and
> capability. Verify the retained evidence against the exact revision.
> Otherwise report the gap and owner. Never switch clients or weaken
> isolation to get around a refusal.

Replace the worker's last sentence in “Work concurrently” and the
reviewer's paragraph from “Use bounded checks” through “still the
worker's latest”. Keep the recovery and filter-stop sentences.

> Reviewers start the authorized bounded watch when joining. Use
> `python3 factory pairs PARTNER --wait 300` until the mailbox procedure
> is adopted, then use its foreground watch. Check held advice at
> the next checkpoint. Consult only the partner's revisions, drafts
> and reports for their progress. After the worker reports working,
> finish on explicit handoff or two unchanged idle checks, marking
> uncovered work incomplete. Leave your last note before reporting
> reviewed. Stop only while the revision covered is still the latest,
> or at the assigned limit with missing coverage reported.
>
> Workers report a missing
> review to the user immediately if the reviewer stops without covering
> the candidate, or after 30 minutes without review progress after
> handoff. Keep watching within the assigned window. A 300-second timeout
> ends one wait. At the watch limit report the outstanding revision,
> missing coverage and next owner, then end the watch. Silence supplies
> no review. A reviewer with no initial worker report follows the
> one-hour reporting and stopping rule unless the assignment specifies
> another window. After reporting reviewed, watch once more as required
> and review any newer handoff within the assignment.
>
> Before asking a question that needs a decision, record
> `python3 factory pairs status waiting PHASE --report FILE`. Use
> `blocked` when the pair cannot continue or the assignment requires
> it. Put the question, evidence, options, recommendation and decision
> owner in the report. Keep the question current while awaiting its
> answer. For every open issue name one owner, the next check and what
> will settle it.
>
> Keep the matching handoff and review through inclusion, sync and close.
> Never announce routine closing as new work. If a new failure changes
> the conclusion, preserve the first failure and submitted head before
> fixing it. Report the actual changed state, resolve the failure, check
> the delta and hand over the new range for review. If a temporary
> interruption cleared and the original conclusion still holds, restore
> your own exact final report before closing. Verify inclusion separately.

Use each destination's existing relative path for the operating-notes
link. In CLAUDE.md that is `llm-dlc/operating-notes.md`. In pair.md it
is `../../../llm-dlc/operating-notes.md`. Preserve the fragment above.

## Checks on this edition

At `a3b0fa9a25892c00f79756ce026fced15da6d0ee` the [selector](../../lib/tools/quick_tests.py)
uses the minimum of three samples. A changed selection can redraw
previously quick methods within a one-second budget. The [runner](../../lib/tools/test_costs.py)
keeps named files separate. The [Factory command](../commands/tests.py)
for a named file uses that runner. The [preview cases](../../lib/tools/test_quick_history.py)
cover lost timing history and a named whole suite. The [draw cases](../../lib/tools/test_quick_draw.py)
show a later draw after an empty preview and an unstarted target with
a selection record.

- **Silent expansion.** Only one file is permitted. A changed run would
  add other suites. Use the permitted file selection alone and report
  the uncovered series. A second preview cannot guarantee a future draw.
- **Unnecessary omission.** A high method appears only in the exclusion
  list for an ordinary named file. Its quick sibling remains permitted.
  Run the named quick selection after checking it. Keep the high method
  on the omissions list.
- **Review changed.** A failure on a reviewed candidate invalidates the
  conclusion. Follow [first failure recording](../../llm-dlc/regressions/README.md#capture-the-first-failure)
  before correction. An expired watch without coverage leaves the
  reviewer responsible for the missing review. The worker reports the
  gap. Neither participant may infer acceptance.
- **Routine close.** [The closing procedure](../pairs.md#finish-a-round-when-one-member-has-closed)
  needs the final reports intact. A [waiting question](../../build/orchestration/pairs/dispatch_sources.py)
  also needs a current report. A real question can supersede a final
  report. Preserve both records and resolve the question first.

## Original decision request

Decide whether to adopt this single edition, including the definition
that an unqualified quick-only order covers the standard automatic
inclusions. A stricter order still prevails. No selector, delivery,
permission or deployment change is requested.
