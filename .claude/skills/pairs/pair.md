# Worker and reviewer

Keep using `python3 factory` before each command below. The [workspace rules](../../../factory/pairs.md#reuse-the-same-workspace) apply on every assignment.

## First slice

After joining, run `pairs sync` on a clean workspace before starting a fresh domain. Record the starting SHA. On an interrupted slice inspect `jj status` first. Never reset, rebase a published candidate or move while another process uses your files. Use the repository's stale-workspace recovery instructions.

Agree on the outcome of the whole assignment, the next review checkpoint, a stable report path and who runs the final series checks. Use `pairs status working PHASE --base SHA`. The first sync of a round already reports you as working. Use waiting, testing, blocked or incomplete when appropriate. Blocked means that the pair can't go on by itself. A review with open faults is still working. Mark working again when the condition ends. Keep the current handoff above the dated history in your report.

For a [bundle](../../../factory/pairs.md#assign-a-stream-to-a-pair), work through the agreed items in order
without a new round or approval for each. Fix small leftovers within scope as you go. Leave optional
improvements for later. If a decision blocks one item, flag it and continue independent authorized work.
Account for each item in the existing report, including any gaps. Aim for one page with links to evidence.

Check `test escapes PATH` for each path you plan to edit or add. Include any relevant replacement, visibility limit or compatibility obligation from `change explain PATH` in your private briefing for your partner. Use `change callers PATH` when planning a migration.

## Work concurrently

**Worker.** Run `pairs mailbox checkpoint --id ID` once your plan stands and before you build, because early notes are about the plan. Check released advice and the reviewer's reported revision before overlapping work, after a completed test batch and at each commit. Expose a prepared commit with `pairs status working PHASE --rev SHA`. Decide each proposal. Check the diff before continuing from a reviewer's direct child. If both sides have advanced, agree which partner combines them. Keep both inputs recoverable. Never assume that a preview accepts a reviewer's proposal. After `handoff`, watch with `pairs mailbox --wait 300` within the assigned window. A held note waits for a genuine break. Decide it there and hand off again if the candidate changes. Report a missing review to the user immediately if the reviewer stops without covering your candidate, or after 30 minutes without review progress after handoff. Keep watching within the assigned limit. A single timeout ends one wait. At the limit report the outstanding revision, missing coverage and next owner, then end the watch. Silence never approves.

**Reviewer.** Review new changes since the last covered revision. Inspect a moving draft read-only. Try an independent example that could disprove the claim. Offer reproducible blockers early through the queue. For confident fixes within scope, use your existing workspace and `pairs sync --partner NAME --rev SHA` to follow an exact reported candidate. If you had reported testing, waiting or blocked, report `working` again first. Prepare and test the smallest fix. For an uncommitted draft offer one patch with input digests, applicability check and clear supersession of previous variants. Leave uncertainties as notes.

Start the authorized foreground watch at join using `pairs mailbox --wait 300`. Check only the partner's revisions, drafts and reports. Inspect the full range with `pairs mailbox --full`. Check held advice at the next real checkpoint. Without an initial worker report, tell the user and stop after one hour unless assigned another window. Once the worker reports `working`, finish on explicit handoff or two unchanged idle checks, marking uncovered work incomplete. Give feedback before reporting `reviewed`. Watch once more afterwards. Recheck any newer handoff within the assigned window. Stop while the covered revision is still the latest or at the limit with the missing coverage, owner and next check reported. Preserve the last revision, pending checks, exact patch and next owner after a crash. Report a filter stop without retrying it or switching clients.

Before asking for a decision, use `pairs status waiting PHASE --report FILE`. Use `blocked` if the pair cannot continue or the assignment requires it. Keep the question current with evidence, options, recommendation, decision owner, next check and what will settle it.

## Converge and return to trunk

For changed factory behavior, check the [strategy for each claim](../../../llm-dlc/regressions/README.md#choose-a-strategy).
Verify a saved case or the stated blocker and named check.

Count escapes from the worker's final `pairs status handoff`. Earlier commit findings stay in the review report. Before fixing a later defect, [record the first failure and head](../../../llm-dlc/regressions/README.md). The worker checks the guards and scope before the last handoff. Worker and reviewer each add **one line** to their existing report, `- Escapes` followed by IDs, exact guards run and gaps, or `- Escapes none`. Use `- Escapes unknown` for an incomplete review.

The worker judges the combined result. The reviewer verifies inclusion or the equivalent fix and names the covered range. Check the delta on any newer revision and re-evaluate a rewrite. Keep run IDs, exact revisions, skipped or pending tests, disagreements, assumptions and next actions.

Group small edits that belong together in one commit. Use focused checks while building and add tests
for concrete failure modes. Keep required checks for each step and commit.
Run the final [quick checks and replays](../../../llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays)
once per delivery from the agreed base, even across several commits. Give one handoff and review for the
whole range. The reviewer reads the changes once, checks the worker's evidence and independently probes
the riskiest points, usually two or three. Avoid repeating covered tests. Send work back for a concrete
fault or a missing requirement. Leave preferences as nonblocking notes.

If the preview of that final run is refused, don't repeat it. Hand over without the run and say so.
The watcher's own quick run on the merged version covers it before the landing.

When a delivery has several commits, the code and its tests load after each one. The reviewer records the
tip and names the earlier commits that can land alone. Under "not run", name the slower test of what changed.

### Check the evidence

Apply the [decision table](../../../llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays) within the assignment. Preview the file, change or series you will actually run. Include `--quick-only` in both steps for quick-only work. Never run the file directly. A named check leaves the series and its replays due. Agree who checks that last series. Reuse valid receipts without repeating a check solely to reconstruct a report. Keep required independent and integrated checks.

**Worker.** Keep the full preview, actual draw, post-draw omissions, skips, attempts and replay results with the run ID and exact range. Cite `RUN_ID COMMIT FILE.py::Class.test`. For several claims use `python3 factory test handoff RUN_ID --rev COMMIT --test FILE.py::Class.test`. Keep runs and trees separate. Use `--full` for excluded names. Count distinct filtered guards separately from their record links. Unmatched names can be inherited. A legacy total settles no identity.

**Reviewer.** Start with `python3 factory test named FILE.py::Class.test --run RUN_ID --rev COMMIT --json`. Follow the [named-test recipe](../../../verification/experiments/tokens-review-test-claims/README.md#check-one-claim). Verify the run, requested revision, tested and ending trees, coverage, tier, selection reason and exact attempts. Distinguish an unreached file, filtered method, skip, first pass, recovered failure and unknown result. Retain the first failure. Open only the referenced evidence needed for a gap. A preview, total, exit code or passing neighbor supplies no pass.

When a number matters, say which operation the author measured and which you independently measured, with inputs, units, timing boundaries and conclusion. For example, the author timed a 2,048-input CLI run including output in milliseconds. I timed its inner loop on 1,024 rows in milliseconds. Decisions agreed on my fixture. End-to-end speedup remains unverified. Keep the existing review order and report. No routine second benchmark. Mark any relied-on unverified claim **taken over unchecked**, naming source, scope and gap.

For mutable fixtures retain permitted inputs or immutable references, versions, digests, expected and actual results and run evidence before the fixture changes. A digest cannot recover missing bytes. Keep private material with its custodian. If Antigravity or another client refuses isolation, record the exact refusal. A partner may check only within their own confirmed authority and isolation. Verify their receipt against the exact revision, distinguish it from your independent work and name any gap and owner. Never switch clients or weaken isolation to bypass a refusal.

### Hand off and close

**Worker.** At the end of the phase, run `pairs mailbox handoff --id ID` on its own. Finish any advice pages with plain `pairs mailbox --after PAGE` checks before reporting handoff.

- For each released note you can read, use `pairs decide` for every ID shown with it. Deferring to `stop` with a reason and a trigger counts as a decision. Leave all notes held for `stop` until then. Don't repeat the check to clear them.
- If the check fails, stops early or shows `private note unavailable or changed`, [inspect the roster and inbox](../../../factory/pairs.md#what-survives-a-retry). Leave unreadable notes undecided and record any remaining gap in the report. Neither an incomplete read nor the message `No released advice.` grants approval.
- If you retry the check, reuse its `--id` to keep the original cutoff. Later arrivals wait for the next eligible break.

If advice changes the candidate, rerun the applicable checks, commit the new revision and update the report to match. Then run `pairs status handoff PHASE --base SHA --rev SHA --report FILE` for the revision you verified. [Watch the reviewer](#work-concurrently) for later advice.

**Reviewer.** Record `pairs status reviewed PHASE --base SHA --rev SHA --report FILE`.

Use matching phases and full Git IDs. Give the watcher the exact candidate and submission through the authorized handoff. At the real stop use `pairs mailbox stop --id ID`. Keep matching final reports through integration, sync and close. Routine closing needs no new work report.

Verify inclusion separately with `change show SHA`. Follow-up work can belong to the admitted merge even when the incoming revision shows none. When instructed to finish an ordinary landed assignment, [check both commits and the original assignment](../../../factory/pairs.md#finish-your-own-landed-assignment) with `pairs finish ASSIGNMENT SHA`. Keep the same IDs after interruption. Use the authorized finish command or the manual procedure of `pairs sync`, settling remaining advice and `pairs close`. Resolve every reported gap before closing.

Never invent a start or repeat a decision. Restore your own exact final status after a temporary interruption only if the conclusion still holds. If a failure changes it, preserve the first failed head, report the changed state, fix it and hand over the checked new range for review. Keep the same workspace for the next domain.
