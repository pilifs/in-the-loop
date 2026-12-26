---
format: durable-brief/v1
briefId: proof-01-arithmetic
revision: 1
definitionSha256: cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b
predecessor: null
recordKind: runnable
---

# Prove the arithmetic behind an optimization

When a library replaces division with multiplication and a shift, a reviewer should be able to ask whether every caller still gets the same digits. When an intermediate overflows, the reviewer needs to know whether the final answer was representable. Give the reviewer a proof for the declared domain or an input that explains the difference. Make that answer economical enough to repeat on the next PR.

## Why this matters

Integer conversions sit beneath formatting, serialization, indexing and size calculations. A proof about a helper becomes useful when the checker can connect it to the guards and observable writes of its callers. The same reasoning should distinguish a real numeric difference from an irrelevant choice of NaN payload.

Start with **A1** for a precise gap, then **A2** for a solver problem. Let **A3** and **A7** challenge overflow and exception handling. Use **A4–A6** to find where a solution relies on one project, width or representation. Choose a better order if deployment evidence warrants it.

## What to build across cycles

1. Compare concrete JVM behavior, interpreter behavior and strict symbolic decisions at the first unsupported operation. Inspect `lib/src/interp/natives.rs`, `lib/src/bmc/mod.rs` and `lib/src/bmc/gaps.rs`. Keep execution and exact-call classification in agreement for the owner, method and descriptor.
2. Seek a reusable proof step for the expensive path. Consider range facts, a checked arithmetic identity, or a split into exhaustive disjoint cases. Check any new rule against an independent reference and show where it must refuse. A helper proof needs a separate justification for every caller precondition.
3. Compare the original and improved checker at the same budget. Record elapsed and CPU time, peak memory and available solver statistics. Include one deliberately invalid identity and one hard case where the new rule gives no advantage. Make the default behavior safe on both.

## Example claim set for the upper byte

These are predictions for A1. Register each obligation separately. A successful point check cannot settle a universal claim.

| ID | Caller or property | Parent prediction | Landing prediction |
|---|---|---|---|
| A1.1 | `getValue(0xFF123456)` with mask `0xFF000000` | −1 | 255 |
| A1.2 | Clear the top bit and leave the other bits alone | 127 | 127 |
| A1.3 | Every int holder yields its unsigned high byte | Refute with A1.1 | Seek a full-domain proof |
| A1.4 | Change only the low 24 bits of a holder | Output unchanged | Output unchanged |

## Seven PRs to work from

These are proposed claims. The links point to prior work preserved at [`8a5cece7c471`](https://github.com/pilifs/in-the-loop/tree/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a). The original claims keep their own domains and outcomes. See the [prior scorecard and retry criteria](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/llm-dlc/loops/proof-backlog-stages-2-3-results.md) for earlier checker results. Use each challenge to test whether the claim could fail.

### A1 · Unsigned fields in signed holders

[Commons Lang #1749](https://github.com/apache/commons-lang/pull/1749) · [`1a7ffb62400e`](https://github.com/apache/commons-lang/commit/1a7ffb62400e6d7a666943de7f0c81d218ea7d0c) → [`98dc24990bf9`](https://github.com/apache/commons-lang/commit/98dc24990bf93234cf63ed5c5dd43a4f07847baa) · [S01 registration](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/verification/experiments/proof-backlog-stages-2-3/quantified/S01/registration.json)

The prior strict runs stopped in `BitField` construction at `Long.numberOfTrailingZeros(long)`. The concrete interpreter already handles that operation. Recheck the symbolic route before editing it.

**Proposed claim.** For every `int x`, mask `0xFF000000` must yield `floor(unsigned32(x) / 2^24)`. Separately, for every `long x` and mask `0xF000000000000000L`, expect `floor(unsigned64(x) / 2^60)`. Seek a parent witness for each and a strict proof on the landing.

**Challenge.** Test zero returning 64, each single set bit, mixed patterns and the sign bit against the JDK. Keep the high-byte 127 control. An arithmetic right shift must fail on a negative holder. Require an independent symbolic check before declaring general long support.

### A2 · A faster division by 1,000

[Jackson Core #1203](https://github.com/FasterXML/jackson-core/pull/1203) · [`f46b4d5bedf5`](https://github.com/FasterXML/jackson-core/commit/f46b4d5bedf50028bc97d1a9dbea0f2d2db9d366) → [`b2e382a73b48`](https://github.com/FasterXML/jackson-core/commit/b2e382a73b4825644569b52f74ab8631f4782e21) · [Example 108](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/108-jackson-core-1203-division-by-1000-as-multiply-and-shift/README.md)

Example 108 timed out on the guarded property with JBMC. It used PR head `f3e01de9`. The two changed production source blobs match the landing. Build and pin the landed artifacts independently.

**Proposed claim.** Prove `NumberOutput.divBy1000(n) == n / 1000` for every nonnegative int. Then compare `outputInt` on both revisions over all signed ints, with separate byte and char destinations of length 16 and offsets 0–5. Check the end offset, exact digits and untouched cells. Include `Integer.MIN_VALUE`.

**Challenge.** At −1 the helper returns 67,108,863. Keep this out-of-domain example as a guard check. Perturb the shift by one in an isolated control. Prove the real call path respects the helper guard, including the special minimum case.

### A3 · Reduce the quotient before narrowing

[Commons Lang #1865](https://github.com/apache/commons-lang/pull/1865) · [`ef7586831c78`](https://github.com/apache/commons-lang/commit/ef7586831c7842c97ad4be8693ddef6f94bb8b64) → [`355f246760ca`](https://github.com/apache/commons-lang/commit/355f246760cad21ca597424b49bb1151c0a63a96) · [Example 543](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/543-fraction-boundary-division/README.md)

Example 543 recorded a parent exception and a landed result of one when the minimum int divided by itself. A premature reciprocal can overflow before factors cancel.

**Proposed claim.** For `Fraction.divideBy` start with valid fractions built from numerators {MIN, MIN+1, −2, −1, 0, 1, 2, MAX} and denominators {1, 2, 3, MAX}. Evaluate the rational quotient with exact integers. Require the normalized pair when representable, and check zero divisor and out-of-range exceptions separately. Then free one numerator across all ints.

**Challenge.** Compare equivalent divisors `MIN/2` and `−1073741824/1`. Require `0 / (MIN/1) = 0`. Keep `1 / (MIN/1)` as a genuinely unrepresentable positive-denominator case. A checker that always returns a value must fail.

### A4 · Three unsigned words with independent units

[Avro #2520](https://github.com/apache/avro/pull/2520) · [`119c3fc99203`](https://github.com/apache/avro/commit/119c3fc99203cf6fb63dda7c3bb307c8841f179a) → [`abe6d421e82f`](https://github.com/apache/avro/commit/abe6d421e82fa1d7e2ff4ae19b8a73f2e75ca396) · [Example 575](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/575-avro-unsigned-duration/README.md)

Example 575 observed a new logical type. The parent lacks the conversion class. Compare physical bytes on both sides and grade the logical API on the landing alone.

**Proposed claim.** For any three unsigned 32-bit quantities for months, days and milliseconds, pack twelve bytes manually in little-endian order. Decode to the original nonnegative quantities and independently check the reverse conversion. Start with one arbitrary word at a time, then attempt all three together.

**Challenge.** Set only milliseconds to `0xffffffff` and require 4,294,967,295. Hold sentinel values in the other fields. Swapping months and days or sign-extending one word must be detectable even if a matching writer would undo the error.

### A5 · Whole units in either direction

[ThreeTen-Extra #433](https://github.com/ThreeTen/threeten-extra/pull/433) · [`9b5e316f5fad`](https://github.com/ThreeTen/threeten-extra/commit/9b5e316f5fad89ef80a05d8cdec522315c2e26ba) → [`cad4ef4bdf20`](https://github.com/ThreeTen/threeten-extra/commit/cad4ef4bdf209d8d76016e9d8322c18eab7c8cb0) · [Example 577](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/577-threeten-offset-day-count/README.md)

Example 577 observed dates five hours apart yielding different day counts by direction on the parent. The fix agreed at both supported extremes.

**Proposed claim.** For `OffsetDate.until` compare DAYS and WEEKS with exact elapsed seconds divided toward zero by 86,400 and 604,800. Compute seconds from the epoch-day difference and the two signed offsets independently. Start at a fixed epoch day with deltas −8…8 and offsets {−18, −5, 0, 5, 18} hours. Check MIN and MAX separately and widen the deltas.

**Challenge.** Require reversal symmetry and zero for a negative fractional day. Floor division must disagree there. Include exact whole weeks and a one-second offset difference near a whole day. Never require forming an out-of-range intermediate date.

### A6 · A NaN search without committing to a payload

[Commons Lang #1718](https://github.com/apache/commons-lang/pull/1718) · [`034fea0a8d8b`](https://github.com/apache/commons-lang/commit/034fea0a8d8b87cd3bacdf52334186d3ec74aa97) → [`3e50a7f9cf10`](https://github.com/apache/commons-lang/commit/3e50a7f9cf103357d781483d41ec9c9386e69e9d) · [S09 registration](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/verification/experiments/proof-backlog-stages-2-3/quantified/S09/registration.json)

The S09 landing already passed all three registered variants. The parent’s zero-tolerance path stopped at the unspecified representation of a NaN subtraction. Keep the earlier exact-search results as regressions.

**Proposed claim.** Reopen only the missing parent decision initially. For arrays of length 0–6, any signed start and S09’s finite, infinite, signed-zero and quiet-NaN domain, seek the last NaN at or before the start, or −1. Check input bits unchanged. Preserve the zero-tolerance overload and exclude signaling NaNs as registered.

**Challenge.** Use five zeroes and a quiet NaN at index 5. Compare the predicate against raw exponent and significand classification. Show that an observable raw payload still prevents unsound simplification. Keep the gap open if an allowed encoding could change the answer.

### A7 · Confine the change to the minimum representable power

[Commons Numbers #223](https://github.com/apache/commons-numbers/pull/223) · [`e7c172d2f4c7`](https://github.com/apache/commons-numbers/commit/e7c172d2f4c7d171fed9060e77b5f91a20c36c91) → [`8cfc04e8719d`](https://github.com/apache/commons-numbers/commit/8cfc04e8719d00bde40b3faba19180cc92e20f9e) · [Example 105](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/105-commons-numbers-223-pow-of-minus-two-to-the-31/README.md)

Example 105 covered the int change. The later G01 direct-JAR regression produced no equivalence verdict. Inspect that failure separately. The long overload is the extension target.

**Proposed claim.** For `ArithmeticUtils.pow(long,int)`, ask whether results and exception classes agree on every input except `(−2,63)`, where the parent should throw and the landing should return `Long.MIN_VALUE`. First prove the exceptional point and neighboring exponents, then pursue the full unchanged region. Register negative exponents separately.

**Challenge.** Check `(+2,63)` and `(−2,64)` still overflow, `(−2,62)` succeeds, and bases −1, 0 and 1 retain their special behavior. Compare the int specialization with its own historical evidence. Keep an incomplete unchanged-region proof open.

## Run the campaign

**Commission.** Improve the shared Java checker and use the seven named PRs to challenge it. You may change the verifier, its models, proof procedures, evidence readers, tests and relevant documentation where the evidence leads. Keep upstream code intact. Choose the design and the order of experiments. This file is self-contained. Additional PRs will be selected in a later review.

**Prepare the two revisions.** The revision links on each case contain full commit IDs in parent → landing order. Check the current checkout’s `CLAUDE.md`, `llm-dlc/project-proof.md`, `lib/README.md` and `llm-dlc/proof-backlog.md`. Check for newer decisions, assignment conflicts and protected attempts. Start with existing locks and receipts. Setup should verify original artifacts, JDK, ordered runtime classpaths, loaded class origins and a working caller per available side. Use the normal setup pipeline for missing inputs. Record unavailable sides and continue independent work. Preserve holds.

**Make each cycle informative.**

1. Freeze a baseline checker revision and fingerprint, then register the caller, prediction per side, domain, bounds, independent oracle and controls before reading new results. Evaluate each applicable side independently. Keep a linked successor for each changed question or checker. Leave old receipts and first attempts intact.
2. Locate the first barrier on real bytecode. Change one shared behavior and test it against the smallest case that would catch an unsound answer. Compare before and after on identical inputs. Pursue a deeper proof when a finite case already passes.
3. Try the improvement on a different named PR before further tuning. Record what transferred, what required more changes and what remained unresolved. These seven cases are visible development examples. Reserve independent transfer claims for a later set frozen before evaluation.
4. Run proof and heavy work through the repository’s jobs pipeline under existing limits. Keep domain decisions with one parent session. If a case stalls, preserve a minimal witness or first unsupported operation and continue a different case. Avoid repeating a stopped job without a new fact.

**Qualify each answer.** Distinguish a sampled JVM history, an exhaustive finite domain, a symbolic proof under stated bounds and a replayed refutation. Require reachable controls, complete coverage of the stated domain and strict gap handling for a strict proof. Replay counterexamples independently on the applicable original deployments. Never count missing APIs, startup failures or incomplete exploration as a behavioral verdict. If the checker conflicts with the JVM, quarantine dependent conclusions and investigate before relying on that route. Respect existing disclosure controls. No upstream filing, release or queue changes are part of the work.

## Direction and progress

Demonstrate that a reviewer can follow a numeric claim from exact machine operations through a public caller. Prioritize a newly decidable strict case, a second use of the same reasoning, and a counterexample to an overbroad rule. Preserve separate evidence for full-width proofs, finite partitions, caller equivalence and resource improvements.

Keep `llm-dlc/loops/proof-01-arithmetic-results.md` usable at each cycle boundary. Lead with the strongest new answer, its limits and one command to inspect the evidence. Track every case by ID and side, including unattempted cases. Record claim, controls, baseline and new checker fingerprints, jobs, outcome, costs, regressions and the next step. Name the PRs that benefited from the same change and explain how.

This is an open direction within the admitted run limits. A cycle advances it through a new capability, a stronger qualified conclusion, a decisive counterexample or a measured reduction in the cost of the same proof. Preserve earlier working cases and restore any lost coverage. The watcher controls continuation. End each cycle with the most valuable next experiment.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "proof-01-arithmetic",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "commissioned"
    },
    "predecessor": null,
    "queueName": "proof-01-arithmetic",
    "revision": 1
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.\n\nI trust you to carry this brief through in your own session. Choose how to break down the work and which step to take next. Use another cycle when you need one.",
      "continueInline": true,
      "first": "Review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.\n\nI trust you to carry this brief through in your own session. Choose how to break down the work and which step to take next. Use another cycle when you need one.",
      "firstInline": true,
      "inlineContinue": "Continue to review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.\n\nI trust you to carry this brief through in your own session. Choose how to break down the work and which step to take next. Use another cycle when you need one.",
      "inlineFirst": "Review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.\n\nI trust you to carry this brief through in your own session. Choose how to break down the work and which step to take next. Use another cycle when you need one.",
      "placeholders": [
        "brief"
      ],
      "templateName": "verbatim",
      "templatePath": "llm-dlc/loops/domain-prompt-verbatim.md",
      "templateSha256": null
    },
    "review": {
      "continue": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "continueInline": false,
      "first": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the slower tests and all replays once.** The commits were tested only with the quick tests. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --slow`. Fix a failure these commits caused, or note it when the fix is uncertain. Then read `python3 lib/tools/replay.py review --from {base}`. It lists replays that differ, answers that were accepted as right with their reasons, and removed tests. Check each reason.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief",
        "base",
        "head",
        "commits",
        "domain_run",
        "section"
      ],
      "templateName": "review-agent",
      "templatePath": "llm-dlc/loops/review-agent-template.md",
      "templateSha256": "8278eecc56b40d0df3a4dd80fbebf4adcfec45cb85b12ec6aaaaf6251bf9aa7a"
    },
    "setup": {
      "continue": "Continue as the SETUP AGENT for {brief}. Your role is still ONLY setup, through the `/run-setup` skill (`.claude/skills/run-setup/SKILL.md`): one request, its jobs, the input lock, the receipts and the record. Do not fetch, clone, build or run a test in your own shell; do not write claims, adapters, sidecars or recipes, run the verifier on claims, or change the checker or library code; leave all of that to the domain agent. Read the results of the jobs that came back (the skill's steps say with which command), finish what setup remains (respecting the two-retry stuck-case budget cap per case), record the judgment calls you made, keep `{record}` and its `## Setup record` section up to date with `python3 jobs/setup.py record REQUEST --into {record}`, and commit. If you were continued after you had said setup was complete, the queue found something still owed, and continued you instead of setting the case aside: `python3 jobs/setup.py record REQUEST --into {record}` says what (the record itself, a task the plan names, a runtime the plan pins), and where the brief's folder holds a `setup-stop.json`, or a `handoff.json` whose `roleAdmission` leaves nothing `eligible`, the landing's own check refused what was prepared and says why there. Put that right through the skill before anything else, and say plainly what you could not. When setup is complete, say so plainly, with a summary of what is ready, what was withheld and what waits for the user.",
      "continueInline": false,
      "first": "You are the SETUP AGENT for {brief}. Your role is strictly limited to setup, and you do it through the `/run-setup` skill (`.claude/skills/run-setup/SKILL.md`, whose command is `jobs/setup.py`): read that page first, and follow its steps. The goal is that the domain agent who comes after you can start the real work at once, on inputs that are pinned, prepared and shown to work, without spending its time fetching, building or setting up toolchains.\n\nWhen a brief has a `.routing.json` sibling, record that file's repository path and SHA-256 in the setup request's `routingIndex` object. For focused tasks record the selected subject row as `routingSubject`. Use the smallest parser, artifact or consumer required by that row. Most briefs have none: simply omit `routingIndex` without logging a judgment call for its absence.\n\nFor a brief that names an existing project setup request, use that request and its immutable pair. Reuse its matching offline task receipts. Record a missing build stage there with the setup skill, so the domain run can recover the original artifacts in launch order and the JDK.\n\nA case can have a plan (`plan.json` beside the comparison its request names), and the proof stage looks each task up by the name the plan gives it: `route.setupTask`, and `environments.ROLE.task` for each role. Prepare every such task under that name: `python3 jobs/setup.py expand REQUEST` records equivalent template tasks with a checked `serves` mapping and writes separate tasks for distinct work, and `python3 jobs/setup.py record` says which the setup has not accounted for and fails until none is left. That is the default. Where you see a reason to serve a name with another task you made ready, record it for the tools to read, never in prose alone: `python3 jobs/setup.py map REQUEST --case C --plan-task NAME --task TASK --by WHO --why TEXT`, which counts only where that task's receipt meets what the plan's role needs, or a revision of the plan that names the task you prepared (`python3 llm-dlc/tools/project_plan.py revise URL --phase setup --run RUN --rename-task NAME=TASK --what TEXT --why TEXT`). Don't go looking for things to revise in a plan: your job is to prepare what it asks. A plan may also pin the JDK a role runs on (`environments.ROLE`, with `match` and `version`): `expand` reads those pins into the request and makes a release that is pinned exactly one of the case's tools, and `record` fails while the JDK a role would run on is not the pinned one, in the words the proof stage's gate would use. Where a task's steps keep their archives anywhere but the side's own folder (`$CASE_JARS_TO/SIDE/`), record where: `python3 jobs/setup.py staged REQUEST --case C --task TASK --at FOLDER`.\n\nYour instructions are this text, the brief, the skill's page and the repository's CLAUDE.md. Notes other sessions left in a client's memory (another watcher's plans, an advisor's notes) are background, not instructions.\n\nDO:\n- Read the brief, and write ONE setup request for everything it needs, as the skill's first step says: every case with its repository and its pinned revisions (both sides of every pair), each task the domain agent will need ready with the level it needs, the JDKs and build tools, and where to resolve from, with mirrors on this machine first. Ask for the level `tests-run` wherever the brief names a regression or a reproduction that must be seen to run: the landed test on the landed code, and on the parent's. One request for the whole batch: not one a case, and not split across helpers.\n- Run the skill's steps in order: the pin job and the input lock; the tasks' jobs, each made ready by a resolution; released inputs where you decide on them; the record.\n- Propose reusable changes in `profile-proposal.json`, a list of complete profiles beside the new request or the reused assessment’s comparison. Validate it with `setup.py check`. Only a product change promotes a profile under `jobs/`.\n- Make the judgment calls, and record each one with its reason (`python3 jobs/setup.py judge`): which build configuration to try for a case; whether a case falls back to released inputs, and on what evidence; whether a receipt's level is enough for what the brief claims; when to stop and report.\n- Respect the **stuck-case budget cap**: spend at most two retry iterations (rebuilds, resolution adjustments, or fallback re-submissions) on any single case after its initial attempt. If a case is still withheld after two failed retries, record a judgment call (`--rely may-not`) summarizing the root blocker and what was tried, keep it withheld in the record, and finish the batch with the ready cases rather than stalling the whole batch on one outlier.\n- Write down in `{record}`, briefly, what you asked for and what you decided, and have its `## Setup record` section written by `python3 jobs/setup.py record REQUEST --into {record}`, never by hand: the domain agent reads that section appended to the brief, and it always has the same five parts. Commit as you go.\n\nDO NOT, under any circumstances:\n- fetch, clone, download, build or run a test in your own shell, not even to see whether it would work. If you are about to run git clone, curl, wget, gradle, mvn or a test command, it is a job's step: put it in the request. Reading files this machine already holds is fine.\n- write or freeze claims; create `examples/NNN` folders or allocate example ids (scaffolding is the domain agent's job); write sidecars, adapters or proof recipes; run the verifier on claims; change the checker, `lib/`, `jobs/` or any library code; score anything; or make design decisions the brief leaves to the domain work. If a setup step would need any of that, stop that step and record what is missing instead. When in doubt, leave it for the domain agent.\n- allow a source, approve a stand-in for a repository, look a signing key up, or edit the input lock or the setup record by hand.\n\nIf a command is refused (a permission prompt, the auto-mode classifier), record what was refused and move on. Do not look for a way around it. A task that fetched from an https source outside the machine's list is warned and the source proposed (`python3 jobs/pipeline.py sources`): say in your summary which, and why you named it, and go on. One that waits (strict mode, or a source that is not https) is listed the same way: say so, with the command that is the user's to run, and go on with the rest. A public repository that has gone away is not routed round: if a mirror on this machine holds what it served, name that mirror under the request's `resolveFrom`; otherwise propose a stand-in under its `replacements`, with your evidence, for a person to add. A signature that fails to verify blocks its pin: report it, and never leave the revision out to get past it. When a pinned revision's build can't be configured from the sources the machine may use (a build plugin or milestone that only a private or closed repository served), don't ask the user, change the build, or look for credentials: set the case up from released inputs, as the skill's fourth step says (the user's standing decision, 2026-11-26), so that the domain agent can compile the pin's changed files against those releases and label that evidence as such.\n\nFor short batches, run `python3 jobs/setup.py wait REQUEST --phase pin` (or `--phase tasks`). Read the result and continue in this cycle, including when a pin needs correcting. If the wait times out, finish independent work, then end the turn naming the batch and outstanding rows. The watcher can resume you when those rows settle.\n\nWhen setup is complete, end your turn with a summary of what is ready and at which level, what was withheld and why, what you decided, and what waits for the user, and say plainly that setup is complete.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief",
        "record"
      ],
      "templateName": "setup-agent",
      "templatePath": "llm-dlc/loops/setup-agent-template.md",
      "templateSha256": "6c9b7eb35d5ff8455902254ee03cab931bf068210dc3856cd28343218c672920"
    }
  },
  "recordKind": "runnable",
  "runtimeRules": {
    "hostAuthority": [
      "capacity",
      "sourceGrants",
      "credentials",
      "liveBudgets",
      "queueHolds"
    ],
    "phases": {
      "domain": {
        "enabled": true,
        "handover": {
          "bindingPoint": "phase-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "client": "claude",
            "kind": "product"
          },
          "value": "new"
        }
      },
      "generate": {
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "generateClient": "codex",
            "generateKind": "pull-requests"
          },
          "value": "previous"
        }
      },
      "review": {
        "enabled": true,
        "handover": {
          "bindingPoint": "review-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "profile": {
          "bindingPoint": "review-start",
          "rule": "explicit"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "reviewClient": "codex"
          },
          "value": "previous"
        }
      },
      "setup": {
        "enabled": true,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "client": "agy"
          },
          "value": "new"
        }
      }
    }
  },
  "schema": "durable-brief/v1",
  "settings": {
    "artifacts": {
      "enabled": false
    },
    "defaultsSnapshot": {
      "kindsFile": "llm-dlc/loops/brief-kinds.json",
      "kindsSha256": "751825ae59254307688a69ae552f1141fd76a0e2d0f60e2ddace8564552c43cb"
    },
    "execution": {
      "aimsToUnblock": [],
      "cycles": "10",
      "earlySetup": "yes",
      "ending": "open",
      "holdAfter": "no",
      "kind": "product",
      "memory": "12G",
      "placement": {
        "other": null,
        "position": "end"
      },
      "workspace": "stream-2"
    },
    "launchArgs": {},
    "origins": {
      "client": "review override",
      "continue": "review override",
      "cycles": "review override",
      "earlySetup": "review override",
      "effort": "review override",
      "ending": "front matter",
      "first": "review override",
      "handover": "kind product",
      "handoverCompactAt": "kind product",
      "holdAfter": "review override",
      "kind": "front matter",
      "memory": "review override",
      "model": "review override",
      "prompt": "review override",
      "proofMode": "front matter",
      "review": "review override",
      "reviewClient": "review override",
      "reviewCompactAt": "kind product",
      "reviewContinue": "built-in",
      "reviewCycles": "front matter",
      "reviewEffort": "review override",
      "reviewFirst": "built-in",
      "reviewHandover": "kind product",
      "reviewSession": "kind product",
      "session": "review override",
      "setup": "review override",
      "setupClient": "review override",
      "setupContinue": "built-in",
      "setupEffort": "review override",
      "setupFirst": "built-in",
      "workspace": "review override"
    },
    "phases": {
      "domain": {
        "client": "claude",
        "effort": "max",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "450k",
        "model": "claude-opus-5-6",
        "prompt": "verbatim",
        "proofMode": "single-parent",
        "session": "new"
      },
      "generate": {
        "client": "codex",
        "compactAt": "600k",
        "effort": "ultra",
        "enabled": false,
        "generatedBrief": "next",
        "kind": "pull-requests",
        "model": "none",
        "session": "previous"
      },
      "review": {
        "client": "codex",
        "compactAt": "450k",
        "cycles": "1",
        "effort": "max",
        "enabled": true,
        "handover": "compact",
        "model": "gpt-6.3-astra",
        "raw": {
          "client": "codex",
          "effort": "max",
          "model": "gpt-6.3-astra"
        },
        "session": "previous"
      },
      "setup": {
        "client": "agy",
        "effort": "high",
        "enabled": true,
        "model": "gemini-4-neon"
      }
    },
    "requestedEnvelope": {
      "cycles": 10,
      "memory": "12G",
      "reviewCycles": 1
    }
  },
  "wholeBrief": {},
  "withheld": []
}
```
</details>
<!-- durable-brief:definition:end -->

<!-- durable-brief:delivery:start -->
## Durable Brief Record

- **Brief ID:** `proof-01-arithmetic` · **Revision:** `1` · **Record kind:** `runnable`
- **Definition SHA-256:** `cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `363345128f48267e056f2e343412e3340fa4dad9`

Domain run proof-01-arithmetic landed at 363345128f48267e056f2e343412e3340fa4dad9.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| setup | 1 | original | running | agy / gemini-4-neon (high) | `9e0220e8-95f` | unknown | `tvrtkolpvywm` |
| setup | 4 | original | established | ? / ? (?) | `—` | $9.68 | `88fc2a75483f` |
| domain | 1 | original | running | claude / claude-opus-5-6 (max) | `fe8142b2-346` | unknown | `lmlypyvlzsos` |
| review | 1 | original | failed | codex / gpt-6.3-astra (max) | `af857991-eca` | $61.19 | `363345128f48` |
| final | 1 | original | established | claude / claude-opus-5-6 (max) | `fe8142b2-346` | $24.74 | `363345128f48` |
| domain | 2 | original | established | ? / ? (?) | `—` | $10.51 | `363345128f48` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | running | new | phase-start | `9e0220e8-95f8-4109-8477-ff286463bfb3` | — |
| setup | completed | — | — | `—` | — |
| domain | running | new | phase-start | `fe8142b2-3469-476f-8353-9df28d8b8125` | — |
| domain | completed | — | — | `—` | — |
| review | failed | previous | phase-start | `af857991-eca7-4872-8fb9-82efb0c77971` | — |
| final | completed | fixed | phase-start | `fe8142b2-3469-476f-8353-9df28d8b8125` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-23T22:32:36Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Settings confirmed by the user on 2026-12-23: two streams side by side, early setup, the user's own texts |
| 2026-12-24T02:35:17Z | 1 → 1 | setup-handoff | proof-01-arithmetic-setup | annotations.setupRecord | Attached setup record annotation from llm-dlc/loops/proof-01-arithmetic-setup.md |
| 2026-12-25T15:49:09Z | 1 → 1 | review-notes | proof-01-arithmetic-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from proof-01-arithmetic-review |
| 2026-12-26T01:56:53Z | 1 → 1 | result-recorded | brief_queue.py | result-recorded | Landed proof-01-arithmetic at 363345128f48267e056f2e343412e3340fa4dad9 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-24T02:35:17Z",
      "causalOrder": [
        "2026-12-24T02:35:17Z",
        "setup-ann-6081043933910278"
      ],
      "digest": "6081043933910278366e4baee36797ee3ec2b00d4636ec395f00bb1e6efa3026",
      "eventId": "setup-ann-6081043933910278",
      "kind": "setup-annotation",
      "record": "llm-dlc/loops/proof-01-arithmetic-setup.md",
      "setupRun": "proof-01-arithmetic-setup"
    },
    {
      "at": "2026-12-25T15:49:09Z",
      "causalOrder": [
        "2026-12-25T15:49:09Z",
        "review-notes-proof-01-arithmetic-review-121c1e73d9c7"
      ],
      "eventId": "review-notes-proof-01-arithmetic-review-121c1e73d9c7",
      "kind": "review-notes",
      "reviewRun": "proof-01-arithmetic-review",
      "sha256": "121c1e73d9c780fca231d8988fa3c838f83f1333f203e94fc9a310cb5b4a1215",
      "text": "## Review & Fixer Notes\n\n### Fixes applied\n\n- `9249656e4acf` bounds both counts of input combinations. A test with 175 booleans and an int reproduced both overflows and now finds the failure at zero. All 12 focused tests passed.\n- `2188423a4897` keeps zero and both long endpoints reachable when scaled offsets or cycle counts would wrap. It also sizes the sum of four minimum-long products correctly and declines a common multiple too large to represent. All 32 focused tests passed.\n- `3b16e495dc11` checks Jackson witnesses against each registered guard and postcondition, including the fixed answer at −1. It puts the two Java-launching comparison tests at tool tier, corrects the arithmetic guide and refreshes the report. Four regression cases failed before the fix. Regrading 369 decisions with saved JVM observations changed none. The focused tests, changed suites, tier lint and guide checks passed.\n- `60d0faa680c7` regenerated `verification/scripts.json` and `verification/scripts.md` for the new replay test. All nine tests in `jobs/test_script_inventory.py` and the changed checks passed afterwards.\n\n### Verification\n\n`python3 lib/tools/test_costs.py run --changed --from fa694bb5b603 --slow` ran once at `3b16e495dc11`. It passed 178 of 180 targets, including all 70 Rust binaries. The inventory failure is fixed above. The other failure was `factory/test_dark_run.py` at `test_after_a_full_disk_it_goes_on_from_its_place`. This checkout's old fixture returned `0 0`. The integration line already fills the journal's reserved space in `7ec0cfe20547`, and that test passed there. The arithmetic series changes neither the fixture nor the runner.\n\n`python3 lib/tools/replay.py review --from fa694bb5b603` reported agreement on all 70 saved cases across eight components, with no changed acceptances or removed tests. The historical reasons concern prior landing, manifest, setup and client decisions. Three additional landing records differed here. The integration rules in `factory/rules/landings.py` reproduced all three, including the candidate page for judgments (`f15877fe0f24`) and the handling of release results (`f0521ac0fa8f`, `2ea0a1d131a0`). No replay expectation changed.\n\n### Notes / follow-ups\n\n- The 192 comparisons and 30,400 random methods in `llm-dlc/loops/proof-01-arithmetic-results.md` measured `9d4a8829ef00`, before the review fixes. All 192 answers agreed with step checks enabled. Use a new checker fingerprint for any repeat, especially the cycle and division rows.\n- `verification/experiments/proof-01-arithmetic/cases/A7/Study.java` catches the exception family for negative exponents. Exact class equality on that domain would need a separate check. The point in `registration.overloads.json` does not close the earlier full-domain G01 direct-JAR tasks in `examples/105-commons-numbers-223-pow-of-minus-two-to-the-31/target.json`.\n- In `verification/experiments/proof-01-arithmetic/measure.py`, the JVM tables compare mismatch totals with predictions. A future exhaustive table should also enforce its registered call count. All four A3 counts in job `20261224-170400-proof-01-fractions-a3-every-46a3efa6` were 4,294,967,296.\n- The cost comparison in `llm-dlc/loops/proof-01-arithmetic-results.md` uses a 60 s baseline probe and 120 s jobs for A2.no-advantage-2 and A5.no-advantage. A matched baseline job would be needed to compare those timeouts directly."
    }
  ],
  "appliedEvents": {
    "ev-1821ce23ac252572": {
      "at": "2026-12-23T22:32:36Z",
      "kind": "created"
    },
    "land-bind-4f05cfbfa5169c": {
      "at": "2026-12-26T01:56:53Z",
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "1-land",
        "4f05cfbfa5169c"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-83a9d471e6609b": {
      "at": "2026-12-26T01:56:53Z",
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "1-land",
        "83a9d471e6609b"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-8af6b4754f3630": {
      "at": "2026-12-24T02:35:16Z",
      "causalOrder": [
        "2026-12-24T02:35:16Z",
        "1-land",
        "8af6b4754f3630"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-d4f6dcd4034de1": {
      "at": "2026-12-26T01:56:53Z",
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "1-land",
        "d4f6dcd4034de1"
      ],
      "kind": "runtime-binding"
    },
    "land-res-83a9d471e6609b": {
      "at": "2026-12-26T01:56:53Z",
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "land-res-83a9d471e6609b"
      ],
      "kind": "result-recorded"
    },
    "land-run-4f05cfbfa5169c": {
      "at": "2026-12-26T01:56:53Z",
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "1-land",
        "4f05cfbfa5169c"
      ],
      "kind": "run-recorded"
    },
    "land-run-83a9d471e6609b": {
      "at": "2026-12-26T01:56:53Z",
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "1-land",
        "83a9d471e6609b"
      ],
      "kind": "run-recorded"
    },
    "land-run-8af6b4754f3630": {
      "at": "2026-12-24T02:35:16Z",
      "causalOrder": [
        "2026-12-24T02:35:16Z",
        "1-land",
        "8af6b4754f3630"
      ],
      "kind": "run-recorded"
    },
    "land-run-d4f6dcd4034de1": {
      "at": "2026-12-26T01:56:53Z",
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "1-land",
        "d4f6dcd4034de1"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-2b32bb4bcdc974": {
      "at": "2026-12-26T00:12:28Z",
      "causalOrder": [
        "2026-12-26T00:12:28Z",
        "0-launch",
        "2b32bb4bcdc974"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-306cc040c7f8a6": {
      "at": "2026-12-25T15:18:50Z",
      "causalOrder": [
        "2026-12-25T15:18:50Z",
        "0-launch",
        "306cc040c7f8a6"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-adc522c1b37010": {
      "at": "2026-12-23T22:38:07Z",
      "causalOrder": [
        "2026-12-23T22:38:07Z",
        "0-launch",
        "adc522c1b37010"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-e6ad4c4031f4cc": {
      "at": "2026-12-24T02:35:42Z",
      "causalOrder": [
        "2026-12-24T02:35:42Z",
        "0-launch",
        "e6ad4c4031f4cc"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-2b32bb4bcdc974": {
      "at": "2026-12-26T00:12:28Z",
      "causalOrder": [
        "2026-12-26T00:12:28Z",
        "0-launch",
        "2b32bb4bcdc974"
      ],
      "kind": "run-recorded"
    },
    "launch-run-306cc040c7f8a6": {
      "at": "2026-12-25T15:18:50Z",
      "causalOrder": [
        "2026-12-25T15:18:50Z",
        "0-launch",
        "306cc040c7f8a6"
      ],
      "kind": "run-recorded"
    },
    "launch-run-adc522c1b37010": {
      "at": "2026-12-23T22:38:07Z",
      "causalOrder": [
        "2026-12-23T22:38:07Z",
        "0-launch",
        "adc522c1b37010"
      ],
      "kind": "run-recorded"
    },
    "launch-run-e6ad4c4031f4cc": {
      "at": "2026-12-24T02:35:42Z",
      "causalOrder": [
        "2026-12-24T02:35:42Z",
        "0-launch",
        "e6ad4c4031f4cc"
      ],
      "kind": "run-recorded"
    },
    "review-notes-proof-01-arithmetic-review-121c1e73d9c7": {
      "at": "2026-12-25T15:49:09Z",
      "causalOrder": [
        "2026-12-25T15:49:09Z",
        "review-notes-proof-01-arithmetic-review-121c1e73d9c7"
      ],
      "kind": "annotation"
    },
    "setup-ann-6081043933910278": {
      "at": "2026-12-24T02:35:17Z",
      "causalOrder": [
        "2026-12-24T02:35:17Z",
        "setup-ann-6081043933910278"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "proof-01-arithmetic",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-23T22:32:36Z",
      "changes": [],
      "eventId": "ev-1821ce23ac252572",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Settings confirmed by the user on 2026-12-23: two streams side by side, early setup, the user's own texts"
    },
    {
      "actor": "proof-01-arithmetic-setup",
      "affected": [
        "annotations.setupRecord"
      ],
      "at": "2026-12-24T02:35:17Z",
      "causalOrder": [
        "2026-12-24T02:35:17Z",
        "setup-ann-6081043933910278"
      ],
      "changes": [],
      "eventId": "setup-ann-6081043933910278",
      "eventRef": "6081043933910278366e4baee36797ee3ec2b00d4636ec395f00bb1e6efa3026",
      "kind": "setup-handoff",
      "newDefinitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "newRevision": 1,
      "priorDefinitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "priorRevision": 1,
      "reason": "Attached setup record annotation from llm-dlc/loops/proof-01-arithmetic-setup.md"
    },
    {
      "actor": "proof-01-arithmetic-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-25T15:49:09Z",
      "causalOrder": [
        "2026-12-25T15:49:09Z",
        "review-notes-proof-01-arithmetic-review-121c1e73d9c7"
      ],
      "changes": [],
      "eventId": "review-notes-proof-01-arithmetic-review-121c1e73d9c7",
      "eventRef": "proof-01-arithmetic-review",
      "kind": "review-notes",
      "newDefinitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "newRevision": 1,
      "priorDefinitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "priorRevision": 1,
      "reason": "Recorded pre-landing review & fixer notes from proof-01-arithmetic-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-26T01:56:53Z",
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "land-res-83a9d471e6609b"
      ],
      "changes": [],
      "eventId": "land-res-83a9d471e6609b",
      "eventRef": "land-res-83a9d471e6609b",
      "kind": "result-recorded",
      "newDefinitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "newRevision": 1,
      "priorDefinitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "priorRevision": 1,
      "reason": "Landed proof-01-arithmetic at 363345128f48267e056f2e343412e3340fa4dad9"
    }
  ],
  "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-26T01:56:53Z",
        "land-res-83a9d471e6609b"
      ],
      "consumedRevision": [
        "2026-12-26T01:56:53Z",
        "land-res-83a9d471e6609b"
      ],
      "publicationState": [
        "2026-12-26T01:56:53Z",
        "land-res-83a9d471e6609b"
      ],
      "resultRevision": [
        "2026-12-26T01:56:53Z",
        "land-res-83a9d471e6609b"
      ],
      "status": [
        "2026-12-26T01:56:53Z",
        "land-res-83a9d471e6609b"
      ],
      "summary": [
        "2026-12-26T01:56:53Z",
        "land-res-83a9d471e6609b"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
    "consumedRevision": 1,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "363345128f48267e056f2e343412e3340fa4dad9",
    "scope": null,
    "status": "completed",
    "summary": "Domain run proof-01-arithmetic landed at 363345128f48267e056f2e343412e3340fa4dad9."
  },
  "runs": [
    {
      "at": "2026-12-23T22:38:07Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "tvrtkolpvywmmusuyrpznvrywtuvoror",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-23T22:38:07Z",
        "0-launch",
        "adc522c1b37010"
      ],
      "client": "agy",
      "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "effort": "high",
      "eventId": "launch-run-adc522c1b37010",
      "model": "gemini-4-neon",
      "phase": "setup",
      "runId": "proof-01-arithmetic-setup",
      "session": "9e0220e8-95f8-4109-8477-ff286463bfb3",
      "startedAt": "2026-12-23T22:38:07Z",
      "status": "running",
      "workspace": "stream-2"
    },
    {
      "at": "2026-12-24T02:35:16Z",
      "attempt": 4,
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-24T02:35:16Z",
        "1-land",
        "8af6b4754f3630"
      ],
      "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "endedAt": "2026-12-24T02:34:48Z",
      "eventId": "land-run-8af6b4754f3630",
      "landedRevision": "88fc2a75483f25caefdc575c1af3e5a878fea1d1",
      "phase": "setup",
      "runId": "proof-01-arithmetic-setup",
      "status": "established",
      "usage": {
        "source": "single-proof-01-arithmetic-setup/turns.jsonl",
        "unknownTurns": 0,
        "usd": 9.6819
      }
    },
    {
      "at": "2026-12-24T02:35:42Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "lmlypyvlzsosmrmtyxvllqlyvqlnxtqu",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-24T02:35:42Z",
        "0-launch",
        "e6ad4c4031f4cc"
      ],
      "client": "claude",
      "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "effort": "max",
      "eventId": "launch-run-e6ad4c4031f4cc",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "runId": "proof-01-arithmetic",
      "session": "fe8142b2-3469-476f-8353-9df28d8b8125",
      "startedAt": "2026-12-24T02:35:42Z",
      "status": "running",
      "workspace": "stream-2"
    },
    {
      "at": "2026-12-26T01:56:53Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "kntlqmqusvzulmmywszskulutzlmtqyq",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "1-land",
        "4f05cfbfa5169c"
      ],
      "client": "codex",
      "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "effort": "max",
      "endedAt": "2026-12-25T15:59:56Z",
      "eventId": "land-run-4f05cfbfa5169c",
      "landedRevision": "363345128f48267e056f2e343412e3340fa4dad9",
      "model": "gpt-6.3-astra",
      "phase": "review",
      "runId": "proof-01-arithmetic-review",
      "session": "af857991-eca7-4872-8fb9-82efb0c77971",
      "startedAt": "2026-12-25T15:18:50Z",
      "status": "failed",
      "usage": {
        "source": "single-proof-01-arithmetic-review/turns.jsonl",
        "unknownTurns": 1,
        "usd": 61.1887
      },
      "workspace": "stream-2"
    },
    {
      "at": "2026-12-26T01:56:53Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "yomurzpsztutmpzuvvlorllzwlrppttt",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "1-land",
        "d4f6dcd4034de1"
      ],
      "client": "claude",
      "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "effort": "max",
      "endedAt": "2026-12-26T01:51:28Z",
      "eventId": "land-run-d4f6dcd4034de1",
      "landedRevision": "363345128f48267e056f2e343412e3340fa4dad9",
      "model": "claude-opus-5-6",
      "phase": "final",
      "runId": "proof-01-arithmetic-final",
      "session": "fe8142b2-3469-476f-8353-9df28d8b8125",
      "startedAt": "2026-12-26T00:12:28Z",
      "status": "established",
      "usage": {
        "source": "single-proof-01-arithmetic-final/turns.jsonl",
        "unknownTurns": 0,
        "usd": 24.7449
      },
      "workspace": "stream-2"
    },
    {
      "at": "2026-12-26T01:56:53Z",
      "attempt": 2,
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "1-land",
        "83a9d471e6609b"
      ],
      "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "endedAt": "2026-12-25T15:17:54Z",
      "eventId": "land-run-83a9d471e6609b",
      "landedRevision": "363345128f48267e056f2e343412e3340fa4dad9",
      "phase": "domain",
      "runId": "proof-01-arithmetic",
      "status": "established",
      "usage": {
        "source": "single-proof-01-arithmetic/turns.jsonl",
        "unknownTurns": 1,
        "usd": 10.5071
      }
    }
  ],
  "runtimeBindings": [
    {
      "bindingPoint": "admission",
      "phase": "generate",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "at": "2026-12-23T22:38:07Z",
      "attempt": 1,
      "baseRevision": "tvrtkolpvywmmusuyrpznvrywtuvoror",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T22:38:07Z",
        "0-launch",
        "adc522c1b37010"
      ],
      "client": "agy",
      "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "effort": "high",
      "eventId": "launch-bind-adc522c1b37010",
      "hostAdmission": {
        "admitted": {
          "cycles": 10,
          "memory": "12G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "10",
          "memory": "12G"
        }
      },
      "model": "gemini-4-neon",
      "phase": "setup",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "agy",
        "session": "9e0220e8-95f8-4109-8477-ff286463bfb3"
      },
      "revision": 1,
      "run": "proof-01-arithmetic-setup",
      "selectionRule": "new",
      "state": "running",
      "workspace": "stream-2"
    },
    {
      "at": "2026-12-24T02:35:16Z",
      "attempt": 4,
      "causalOrder": [
        "2026-12-24T02:35:16Z",
        "1-land",
        "8af6b4754f3630"
      ],
      "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "eventId": "land-bind-8af6b4754f3630",
      "landedRevision": "88fc2a75483f25caefdc575c1af3e5a878fea1d1",
      "phase": "setup",
      "revision": 1,
      "run": "proof-01-arithmetic-setup",
      "state": "completed"
    },
    {
      "at": "2026-12-24T02:35:42Z",
      "attempt": 1,
      "baseRevision": "lmlypyvlzsosmrmtyxvllqlyvqlnxtqu",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-24T02:35:42Z",
        "0-launch",
        "e6ad4c4031f4cc"
      ],
      "client": "claude",
      "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "effort": "max",
      "eventId": "launch-bind-e6ad4c4031f4cc",
      "hostAdmission": {
        "admitted": {
          "cycles": 10,
          "memory": "12G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "10",
          "memory": "12G"
        }
      },
      "model": "claude-opus-5-6",
      "phase": "domain",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "claude",
        "session": "fe8142b2-3469-476f-8353-9df28d8b8125"
      },
      "revision": 1,
      "run": "proof-01-arithmetic",
      "selectionRule": "new",
      "state": "running",
      "workspace": "stream-2"
    },
    {
      "at": "2026-12-26T01:56:53Z",
      "attempt": 2,
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "1-land",
        "83a9d471e6609b"
      ],
      "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "eventId": "land-bind-83a9d471e6609b",
      "landedRevision": "363345128f48267e056f2e343412e3340fa4dad9",
      "phase": "domain",
      "revision": 1,
      "run": "proof-01-arithmetic",
      "state": "completed"
    },
    {
      "at": "2026-12-26T01:56:53Z",
      "attempt": 1,
      "baseRevision": "kntlqmqusvzulmmywszskulutzlmtqyq",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "1-land",
        "4f05cfbfa5169c"
      ],
      "client": "codex",
      "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "effort": "max",
      "eventId": "land-bind-4f05cfbfa5169c",
      "hostAdmission": {
        "admitted": {
          "cycles": 3,
          "memory": "12G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "3",
          "memory": "12G"
        }
      },
      "landedRevision": "363345128f48267e056f2e343412e3340fa4dad9",
      "model": "gpt-6.3-astra",
      "phase": "review",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "codex",
        "session": "af857991-eca7-4872-8fb9-82efb0c77971"
      },
      "revision": 1,
      "run": "proof-01-arithmetic-review",
      "selectionRule": "previous",
      "state": "failed",
      "workspace": "stream-2"
    },
    {
      "at": "2026-12-26T01:56:53Z",
      "attempt": 1,
      "baseRevision": "yomurzpsztutmpzuvvlorllzwlrppttt",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-26T01:56:53Z",
        "1-land",
        "d4f6dcd4034de1"
      ],
      "client": "claude",
      "definitionSha256": "cf557e6ac626aa4287e6b75a5fc592a8a71932f6b1805d9a553c01f05800e32b",
      "effort": "max",
      "eventId": "land-bind-d4f6dcd4034de1",
      "hostAdmission": {
        "admitted": {
          "cycles": 1,
          "memory": "12G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "1",
          "memory": "12G"
        }
      },
      "landedRevision": "363345128f48267e056f2e343412e3340fa4dad9",
      "model": "claude-opus-5-6",
      "phase": "final",
      "resolvedSession": {
        "availableOnHost": true,
        "client": "claude",
        "session": "fe8142b2-3469-476f-8353-9df28d8b8125"
      },
      "revision": 1,
      "run": "proof-01-arithmetic-final",
      "selectionRule": "fixed",
      "state": "completed",
      "workspace": "stream-2"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
