# Turn a maintainer’s question into a check the standard PR review can explain

## Outcome

Given a Java PR URL, the ordinary Proof Workflow should identify whose behavior changed, choose an observation that answers that consumer’s question, and publish what the two pinned revisions actually did. A maintainer reading the standard review should be able to tell which prediction held, what the control established, and what remains open. The operator should be able to tell which runner prepared the inputs and judged the evidence.

Entries 47 and 49 each had nine executable objectives whose caller author saw evaluator notes. They give us development examples. The twelve URL-only first attempts in `java-pr-proof-transfer-20` give us a separate measure of unaided choice. This brief consumes that study’s sealed first-attempt ledger and independent grades. Preserve its original registrations, reports, and denominator. Runner and publisher work can proceed while that ledger is incomplete.

## 1. Choose an observable consumer behavior

Use the transfer study’s positions 1–12 to identify where the ordinary workflow loses the question. For each position, link the worker’s frozen first attempt to the independently sealed expectation. Record the affected consumer, the observation the worker chose, its predicted result on each revision, its independent control, and the earliest point where the evidence stopped. Distinguish choosing the wrong consumer, choosing an observation that cannot discriminate, and failing to execute a sound choice. Count justified source-only dispositions, blocked positions, and missing records explicitly. Report counts out of all twelve and identify which positions were eligible for behavioral measurement.

Implement one reusable improvement in ordinary intake or caller planning, selected from those misses. XTable #906 illustrates the distinction: the edit was in the build, but the affected consumer loaded a provider at runtime. A discriminating caller must load the shipped bundle, identify the provider’s actual class origin, and still load an unchanged provider as a control. A successful build alone answers a different question.

**Acceptance.** Show the original and revised plans on a documented miss, then exercise the same change on a second PR through the ordinary entry. Freeze the revised predictions and control before measuring. Report whether the improvement changed consumer selection, observation choice, or only execution. Label work informed by the study as a reassessment. An open result with a precise blocker stands; a claim of transfer needs evidence from the second PR.

## 2. Make runner compatibility and evidence interpretation visible

Start from **VF-106** and the landed proof-campaign fast follow. Job format level 4 already lets an older runner hold work that needs the new readiness format, and the evidence reader now understands this repository’s test output. Inspect the collected replays first. The two original symptoms were Jackson #905 failing with `KeyError: 'path'` before its first task step, and a successful 880-test run across 47 files being judged as zero tests. The later concurrent-transcript failure has its own finding, VF-107.

Use the existing version and capability checks for both input preparation and result interpretation. Record the job’s source revision, what runner behavior it requires, and the actual runner code identity that performed each role in the attempt record. Make that information visible through the existing status and report commands. For an incompatible runner, show the missing capability and what will let the job proceed. For an unexpected pipeline error, retain the stage and a redacted traceback in the attempt evidence and link it from the result. Preserve the distinction between an infrastructure error, a consumer failure, and a proof verdict.

**Acceptance.** Replay the old-runner/new-job and compatible-runner combinations with stand-ins. The old runner holds incompatible work before executing it. The compatible runner prepares the declared tree and counts the actual tests, with test-file and test-case counts kept distinct. A deliberately failing preparation produces a stage, traceback, and code identity that the operator can retrieve. An older job that already worked still runs. Cite the historical and post-landing job IDs and report any independent failure on its own terms.

## 3. Publish qualified consumer observations in the ordinary PR report

Entry 49’s campaign could explain two results its standard publisher left open. Use the original registrations and archived evidence to teach `project-publish` to qualify these forms of observation. Implement shared evidence rules that another project can use.

| Replay | What the standard review must let a reader establish |
|---|---|
| XTable #906 | The original parent bundle omitted Delta. The landed bundle declared, enumerated, and instantiated it. The unchanged CSV provider loaded on both sides. Verify bundle identity and runtime class origin so a loose dependency cannot satisfy the claim. |
| Maven #12744 | Separate default producer settings from opt-in flattening. Report which profiles the producer wrote and which sentinel dependencies the Maven 3 consumer resolved on each side. Preserve the disagreement between the description and the measured opt-in behavior as a maintainer question. |
| Commons Numbers #225 | Keep the parent counterexample, landed bounded proof, and independent JVM controls visible separately. Explain how those different side verdicts answer the registered change question, with the tested domain intact. |

**Acceptance.** From the normal per-PR report, follow each conclusion to the frozen question, exact revision pair and assessment, original artifact or deployment, observer, control, and collector receipt. Generate the human and machine-readable reviews from the same qualified evidence. In negative tests, swap a revision’s receipt, substitute the wrong provider origin, or remove the independent control. The affected conclusion must stay open with the missing or mismatched fact named. Reopening the report must reproduce the verdicts without running the historical jobs again. Where the existing receipts cannot support a conclusion, keep it open and identify the smallest missing observation.

## Stopping point

Publish one results page linking the 12-position first-attempt accounting, the two consumer-planning replays, the runner compatibility tests and attempt records, and the three ordinary PR reviews. Include the before-and-after outcomes, new jobs and elapsed work, and the first uncovered obligation for each open claim. Keep first-attempt scores separate from assisted replays. Update the owning workflow documentation and VF-106 to reflect what the evidence establishes.

The stopping point is reached when each acceptance check has a reproducible result or a named blocker supported by a receipt. Use the repository’s normal job pipeline for builds and proof work. Reuse the existing transfer batch, setup artifacts, and receipts by key.

Repository starting points (paths from the checkout root):

- `llm-dlc/loops/verification-intake-fast-follow-10-brief-results.md` and `llm-dlc/loops/guided-java-pr-calibration-10-brief-results.md` give the historical cases and link their registrations and evidence.
- `llm-dlc/loops/java-pr-proof-transfer-20-brief.md` defines the blind first attempts and independent grading. Its pre-submitted batch is `ad6115c77bb86fd11ec80cfede8f40e28d18c2b85136911bbda5c0925ae451c4`.
- `llm-dlc/loops/in-the-loop-proof-campaign-fast-follow-brief-results.md`, `verification/findings.md` (VF-106), and `jobs/README.md` describe the runner changes and replays.
- `llm-dlc/project-proof.md` describes project admission, assessment keys, and publication. `verification/experiments/guided-java-pr-calibration-10/results.json` identifies the original case receipts.
