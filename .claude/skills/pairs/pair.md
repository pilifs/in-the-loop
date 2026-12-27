# Worker and reviewer

Keep using `python3 factory` before each command below. The [workspace rules](../../../factory/pairs.md#reuse-the-same-workspace) apply on every assignment.

## First slice

After joining, run `pairs sync` on a clean workspace before starting a fresh domain. Record the starting SHA. On an interrupted slice inspect `jj status` first. Never reset, rebase a published candidate or move while another process uses your files. Use the repository's stale-workspace recovery instructions.

Agree on one small outcome, the next review checkpoint, a stable report path and who runs the final series checks. Use `pairs status working PHASE --base SHA`. The first sync of a round already reports you as working. Use waiting, testing, blocked or incomplete when appropriate. Blocked means that the pair can't go on by itself. A review with open faults is still working. Mark working again when the condition ends. Keep the current handoff above the dated history in your report.

## Work concurrently

**Worker.** Run `pairs check checkpoint` once your plan stands and before you build, because early notes are about the plan. Check released advice and the reviewer's reported revision before overlapping work, after a completed test batch and at each commit. Expose a prepared commit with `pairs status working PHASE --rev SHA`. Decide each proposal. Check the diff before continuing from a reviewer's direct child. If both sides have advanced, agree which partner combines them. Keep both inputs recoverable. Never assume that a preview accepts a reviewer's proposal. After `handoff`, watch the reviewer with `pairs REVIEWER --wait 300`. When a note is held for you, run `pairs check checkpoint`, decide it and hand off again if you change the code. Declare a stop or pause for the user only once the reviewer reports `reviewed` for your latest revision. Notes that arrive after your stop stay unseen until the user returns to you. If the reviewer has stopped or reports nothing for half an hour, tell the user that the review is missing.

**Reviewer.** Review new changes since the last covered revision. Inspect a moving draft read-only. Try an independent example that could disprove the claim. Offer reproducible blockers early through the queue. For confident fixes within scope, use your existing workspace and `pairs sync --partner NAME --rev SHA` to follow an exact reported candidate. If you had reported testing, waiting or blocked, report `working` again first. Prepare and test the smallest fix. For an uncommitted draft offer one patch with input digests, applicability check and clear supersession of previous variants. Leave uncertainties as notes.

Use bounded checks during an assigned watch. Start it when you join, without asking to be told that the worker has begun. Wait with `pairs WORKER --wait 300`. A wait also ends when a note is held for you, so run `pairs check checkpoint` then. If the worker reports nothing within an hour of your joining, tell the user and stop. Consult only the partner's revision, draft changes and reports. Never infer success from a timer. Once the worker has reported `working`, finish on explicit handoff or two unchanged idle checks, marking uncovered work incomplete. Leave your last note before you report `reviewed`, because the worker may stop on that report. After it, wait once more with `pairs WORKER --wait 300`. Review a newer handoff if one comes. Stop only while the revision you covered is still the worker's latest. Preserve the last revision, pending checks, exact patch and next owner after a crash. Report a filter stop without retrying it or switching clients.

## Converge and return to trunk

For changed factory behavior, check the [strategy for each claim](../../../llm-dlc/regressions/README.md#choose-a-strategy).
Verify a saved case or the stated blocker and named check.

Count escapes from the worker's final `pairs status handoff`. Earlier commit findings stay in the review report. Before fixing a later defect, [record the first failure and head](../../../llm-dlc/regressions/README.md). The worker checks the guards and scope before the last handoff. Worker and reviewer each add **one line** to their existing report, `- Escapes` followed by IDs, exact guards run and gaps, or `- Escapes none`. Use `- Escapes unknown` for an incomplete review.

The worker judges the combined result. The reviewer verifies inclusion or the equivalent fix and names the covered range. Check the delta on any newer revision and re-evaluate a rewrite. Follow the [series checks](../../../llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays) once for the finished series. Keep run IDs, exact revisions, skipped or pending tests, disagreements, assumptions and next actions.

If the user says "quick tests only", start no slower test, not even a single one by its name. Run the quick tests of a file with `test run FILE`. Starting the file itself runs its slow ones too.

**Worker.** At the end of the phase, run `pairs check handoff --id ID` on its own. Read and act on the result before handing off.

- For each released note you can read, use `pairs decide` for every ID shown with it. Deferring to `stop` with a reason and a trigger counts as a decision. Leave all notes held for `stop` until then. Don't repeat the check to clear them.
- If the check fails, stops early or shows `private note unavailable or changed`, [inspect the roster and inbox](../../../factory/pairs.md#what-survives-a-retry). Leave unreadable notes undecided and record any remaining gap in the report. Neither an incomplete read nor the message `No released advice.` grants approval.
- If you retry the check, reuse its `--id` to keep the original cutoff. Later arrivals wait for the next eligible break.

If advice changes the candidate, rerun the applicable checks, commit the new revision and update the report to match. Then run `pairs status handoff PHASE --base SHA --rev SHA --report FILE` for the revision you verified. [Watch the reviewer](#work-concurrently) for later advice.

**Reviewer.** Record `pairs status reviewed PHASE --base SHA --rev SHA --report FILE`.

Use matching phases and full Git IDs. Give the watcher the exact candidate and submission through the authorized handoff. Run a stop check when the task finishes. After integration, verify `change show SHA`, run `pairs sync`, settle remaining advice and `pairs close`. Keep the same workspace for the next domain.
