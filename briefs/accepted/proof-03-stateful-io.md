---
format: durable-brief/v1
briefId: proof-03-stateful-io
revision: 1
definitionSha256: c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0
predecessor: null
recordKind: runnable
---

# Prove what a reader consumed and what remains

I read a prefix, skip part of the input, and hand the rest to another component. Can that component see exactly the bytes or characters it should? What if the underlying stream makes less progress than requested, a caller reuses a destination, or a buffer exposes only a slice of a larger array?

## Why this matters

I/O failures often surface one call late. A wrapper can report the right count and leave the cursor wrong. An archive can deliver the right bytes and then reject the checksum. A converter can silently read an adjacent object. A reusable way to relate two histories would let us verify buffering optimizations and wrapper composition across Java libraries.

Start with **I1** and **I2** on related reader implementations. Use **I3** to distinguish zero from EOF. **I4–I5** test two directions of the same slice contract. **I6–I7** ask whether the checker can distinguish shared backing storage from shared position.

## What to build across cycles

1. Keep a compact independent account of source contents, legal window, destination sentinels, cursor and expected next result. Generate matched histories over the same logical input. When a probe consumes data, issue it on a fresh twin with the identical prior history.
2. Search for reusable state relationships. Compare one bulk operation with legal smaller operations, a slice with a standalone copy, or two wrappers with independent positions. Compare progress and the eventual suffix according to the API. A stream may allow different individual short-read counts.
3. Target the first blocker shared by several cases, such as constructor effects, delegation, offset arithmetic or aliasing. Prove a bounded prefix first. Try to extend a successful prefix through a checked invariant. A memory-only model or synthetic delegate needs a separate result from the actual public deployment.

## Example claim set for the bounded reader

These are predictions for I1. Register each obligation separately. A successful point check cannot settle a universal claim.

| ID | Caller or property | Parent prediction | Landing prediction |
|---|---|---|---|
| I1.1 | Global limit 3, normal delegate, `skip(5)`, wrapper read, delegate read | 5, EOF, character 5 | 3, EOF, character 3 |
| I1.2 | Limit 3, capped delegate, `skip(1)` and drain | 1, then `12` | 1, then `12` |
| I1.3 | Repeat I1.2 with `skip(3)` | 1, then immediate EOF | 1, then `12` |
| I1.4 | Every nonnegative long request respects the global window and actual progress | Refute with I1.1 or I1.3 | Seek separate proofs for both delegates |

## Seven PRs to work from

These are proposed claims. The links point to prior work preserved at [`8a5cece7c471`](https://github.com/pilifs/in-the-loop/tree/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a). The original claims keep their own domains and outcomes. See the [prior scorecard and retry criteria](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/llm-dlc/loops/proof-backlog-stages-2-3-results.md) for earlier checker results. Use each challenge to test whether the claim could fail.

### I1 · How far did the underlying reader move?

[Commons IO #860](https://github.com/apache/commons-io/pull/860) · [`cfe19ad9dcc9`](https://github.com/apache/commons-io/commit/cfe19ad9dcc9d0c7308e2dc187b2f8b57de21af0) → [`e806e6b59269`](https://github.com/apache/commons-io/commit/e806e6b5926993ec6348a78542b1e1377a765e88) · [Example 549](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/549-commons-bounded-reader-skip/README.md) · [S07 registration](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/verification/experiments/proof-backlog-stages-2-3/quantified/S07/registration.json)

The S07 strict runs stopped at `FilterReader(Reader)` construction. Example 549 also records a disagreement between a marked read window and a skip on the landing. Keep those questions separate.

**Proposed claim.** Over `"012345"`, use every limit `g` from 0–6, prefix `p` from 0–g and nonnegative long request `r`. Require `k = min(r, g − p)` on the full delegate and `k = min(r, g − p, 1)` on the capped delegate. Check the returned count, actual delegate position on a twin, remaining wrapper contents and EOF.

**Challenge.** At limit 3 compare a request of 1 with one of 3 on the capped reader. Charging the request must fail. Separately reproduce `mark(2)` with global limit 5 before `skip(4)`. Keep the observed divergence explicit even if both global properties hold.

### I2 · A filter must count characters that survive

[Commons IO #931](https://github.com/apache/commons-io/pull/931) · [`31cc5e824df9`](https://github.com/apache/commons-io/commit/31cc5e824df9726d08cf5ee8154c1721abc2668d) → [`1af75d36371f`](https://github.com/apache/commons-io/commit/1af75d36371fb56603cccca8bfd8083f5c97d6f2) · [Example 548](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/548-commons-filtered-reader/README.md)

Example 548 observed a positive-length read returning zero on a parent chunk that consisted entirely of discarded characters.

**Proposed claim.** For words of length 0–6 over {x, a, b}, remove x in an independent oracle. Vary positive underlying chunk partitions and caller buffer lengths 1–3. Require progress or EOF on a positive read, and exact retained contents when drained. Ask separately whether skip requests 0–7 count survivors and expose the expected next character on a full-progress delegate.

**Challenge.** Use `xxa` with a two-character destination. Compare `xaxb` with `ab` after skipping one survivor. Include all-discarded and no-discarded words. Track the zero-request contract separately. An extra discarded prefix must leave the retained result unchanged.

### I3 · A zero-length read after EOF

[Jimfs #435](https://github.com/google/jimfs/pull/435) · [`f0dcab50faa6`](https://github.com/google/jimfs/commit/f0dcab50faa6626b9275d6604a89d7debfff3677) → [`0e5725b4d44e`](https://github.com/google/jimfs/commit/0e5725b4d44ec51d54fba15336aa23147c1bedc7) · [Example 550](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/550-jimfs-empty-read/README.md)

Example 550 compared ordinary reads with valid empty slices before and after EOF.

**Proposed claim.** Open files of 0–4 bytes through `Files.newInputStream`. At every reachable cursor, including after a positive read has reported EOF, insert a valid empty read at each legal offset in an eight-byte destination. Require zero, unchanged destination and the same subsequent positive-read trace as a twin without the inserted call.

**Challenge.** Use `off == buffer.length` with length zero, then contrast a valid positive request at EOF returning −1. Include a first read from an empty file. A rule that checks EOF before handling an empty request must be distinguishable.

### I4 · Checksum the bytes actually delivered

[Commons Compress #725](https://github.com/apache/commons-compress/pull/725) · [`a7a749f028a3`](https://github.com/apache/commons-compress/commit/a7a749f028a38a07c6b3765a4b2c3607b1ab6e71) → [`befbfe070270`](https://github.com/apache/commons-compress/commit/befbfe070270f61c29e032b51363dfc8c8ef51f1) · [Example 553](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/553-compress-cpio-offset/README.md)

Example 553 read the payload 1, 128, 3 at a nonzero destination offset and observed a parent checksum failure. Preserve the recorded common Commons IO dependency on both sides.

**Proposed claim.** Independently construct a two-entry CRC-format CPIO archive. Vary first payloads of 1–4 bytes from {0, 1, 128, 255}, valid destination offsets 0–3 and positive chunk partitions. Require the unsigned additive checksum, exact data, intact surrounding bytes, entry EOF and a readable second entry.

**Challenge.** The seed sum is 132. Change only the prefix sentinels from 0 to 255. Then corrupt the declared checksum by one and consume through the validation boundary. The invalid archive must be rejected. Correct payload bytes alone cannot establish validation.

### I5 · Count a write’s length independently of its offset

[Spring Boot #52593](https://github.com/spring-projects/spring-boot/pull/52593) · [`a938beab5f1d`](https://github.com/spring-projects/spring-boot/commit/a938beab5f1d370f63d62ce78f3ab029f868bd03) → [`979ccd4e9ff5`](https://github.com/spring-projects/spring-boot/commit/979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f) · [Example 628](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/628-boot-inspected-content-slice/README.md)

Example 628 recorded declared size −1 for a four-byte slice starting at offset five. The earlier full TAR challenge ran on the landing only.

**Proposed claim.** For `InspectedContent.of`, generate up to three legal slice writes from short buffers, including empty writes. Require declared size to equal the sum of lengths and the resulting contents to equal their concatenation. Compare a single write with equivalent split writes and shifted source windows.

**Challenge.** Hold `test` fixed at offsets 0 and 5. Vary out-of-window bytes. On the landing also check the recorded 4,102-byte TAR case and a second marker entry through an independent reader. Distinguish a proof of size accounting from an archive observation.

### I6 · Two consumers of one multipart upload

[Spring Framework #37531](https://github.com/spring-projects/spring-framework/pull/37531) · [`a38ebf4b7cff`](https://github.com/spring-projects/spring-framework/commit/a38ebf4b7cffe5946e07d0fb8ef2d7dc0ec9bbe3) → [`18860f5732ac`](https://github.com/spring-projects/spring-framework/commit/18860f5732ac4bccdd26bb4254f23ec57f4bd99c) · [Example 487](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/487-spring-multipart-file-cursors/README.md)

Example 487 observed one upload where the first in-memory read consumed content needed by subsequent readers. Disk storage was a useful comparison.

**Proposed claim.** On a single thread, use small upload bodies with lengths on both sides of a configured storage threshold. Open A, read a chosen prefix, open and drain B, transfer to a longer pre-existing destination, then finish A. Require all bytes for B and the destination, only the suffix for A, and no stale output tail.

**Challenge.** Include prefix zero, full consumption, byte values 0 and 255, and the previously observed six-byte body. Record the actual storage route. Deliberately sharing a cursor must fail. If the filesystem blocks proof, keep the in-memory result and the filesystem observation separate.

### I7 · Equal remaining bytes at different backing offsets

[Avro #2282](https://github.com/apache/avro/pull/2282) · [`4ec81bd0cdc8`](https://github.com/apache/avro/commit/4ec81bd0cdc8615e833582f257684cb61c892578) → [`3ea027ac26b4`](https://github.com/apache/avro/commit/3ea027ac26b41edc0f08fd8c042ee918c523bdac) · [Example 574](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/574-avro-big-decimal-slice/README.md)

Example 574 records a landed contradiction. A standalone encoding decoded as 12.30, but an equal heap slice preceded by the encoding of 7 decoded as 7. The new converter is absent on the parent.

**Proposed claim.** For `BigDecimalConversion.fromBytes` on the landing, compare a standalone copy, a positioned heap buffer and a zero-position slice with a nonzero backing offset. Vary valid prefix encodings and values from {7, 0, −1, 12.3, 12.30}. Ask when the visible bytes determine both unscaled value and scale. Seek the smallest counterexample and a separately justified safe region.

**Challenge.** Compare zero and nonzero offsets with fresh inputs. A numeric equality check conflates 12.3 with 12.30. Preserve read-only and direct-buffer exceptions as distinct questions. Never infer the outcome of an unavailable parent API.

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

Make consumption, observable progress and remaining contents verifiable across changes of wrapper and buffer layout. Prefer a reusable relation that exposes both a prior defect and a surviving contradiction. Keep byte and character units, requested and actual progress, wrapper and delegate state, and proof and replay coverage distinct.

Keep `llm-dlc/loops/proof-03-stateful-io-results.md` usable at each cycle boundary. Lead with the strongest new answer, its limits and one command to inspect the evidence. Track every case by ID and side, including unattempted cases. Record claim, controls, baseline and new checker fingerprints, jobs, outcome, costs, regressions and the next step. Name the PRs that benefited from the same change and explain how.

This is an open direction within the admitted run limits. A cycle advances it through a new capability, a stronger qualified conclusion, a decisive counterexample or a measured reduction in the cost of the same proof. Preserve earlier working cases and restore any lost coverage. The watcher controls continuation. End each cycle with the most valuable next experiment.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "proof-03-stateful-io",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "commissioned"
    },
    "predecessor": null,
    "queueName": "proof-03-stateful-io",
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
      "workspace": "stream-3"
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

- **Brief ID:** `proof-03-stateful-io` · **Revision:** `1` · **Record kind:** `runnable`
- **Definition SHA-256:** `c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `a9502fa5cfe72169edaa4bdd3bcceb716e726f99`

Domain run proof-03-stateful-io landed at a9502fa5cfe72169edaa4bdd3bcceb716e726f99.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| setup | 1 | original | running | agy / gemini-4-neon (high) | `057268f4-767` | unknown | `tvrtkolpvywm` |
| setup | 3 | original | established | ? / ? (?) | `—` | $6.02 | `0248f17af32e` |
| domain | 1 | original | running | claude / claude-opus-5-6 (max) | `25d88f00-6f3` | unknown | `nvumpwqqoqws` |
| review | 1 | original | running | codex / gpt-6.3-astra (max) | `f6435dc2-55f` | unknown | `wmwtlnzurlzp` |
| final | 1 | original | established | claude / claude-opus-5-6 (max) | `25d88f00-6f3` | $26.62 | `a9502fa5cfe7` |
| domain | 2 | original | established | ? / ? (?) | `—` | $17.44 | `a9502fa5cfe7` |
| review | 4 | original | established | ? / ? (?) | `—` | $258.72 | `a9502fa5cfe7` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | running | new | phase-start | `057268f4-7677-4f97-b174-33ce7a01df80` | — |
| setup | completed | — | — | `—` | — |
| domain | running | new | phase-start | `25d88f00-6f35-47d4-b509-99811b8a4ca5` | — |
| domain | completed | — | — | `—` | — |
| review | running | previous | phase-start | `f6435dc2-55f8-49e8-8bc5-2530c232d64c` | — |
| review | completed | — | — | `—` | — |
| final | completed | fixed | phase-start | `25d88f00-6f35-47d4-b509-99811b8a4ca5` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-23T22:33:31Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Settings confirmed by the user on 2026-12-23: two streams side by side, early setup, the user's own texts |
| 2026-12-24T02:23:16Z | 1 → 1 | setup-handoff | proof-03-stateful-io-setup | annotations.setupRecord | Attached setup record annotation from llm-dlc/loops/proof-03-stateful-io-setup.md |
| 2026-12-25T16:34:06Z | 1 → 1 | review-notes | proof-03-stateful-io-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from proof-03-stateful-io-review |
| 2026-12-25T17:15:31Z | 1 → 1 | review-notes | proof-03-stateful-io-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from proof-03-stateful-io-review |
| 2026-12-25T17:55:46Z | 1 → 1 | review-notes | proof-03-stateful-io-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from proof-03-stateful-io-review |
| 2026-12-25T19:07:44Z | 1 → 1 | review-notes | proof-03-stateful-io-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from proof-03-stateful-io-review |
| 2026-12-25T20:00:17Z | 1 → 1 | review-notes | proof-03-stateful-io-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from proof-03-stateful-io-review |
| 2026-12-26T15:37:57Z | 1 → 1 | result-recorded | brief_queue.py | result-recorded | Landed proof-03-stateful-io at a9502fa5cfe72169edaa4bdd3bcceb716e726f99 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-24T02:23:16Z",
      "causalOrder": [
        "2026-12-24T02:23:16Z",
        "setup-ann-5f507ca469eaf66f"
      ],
      "digest": "5f507ca469eaf66fb13dbee6ddf3ec3c005bda671e144f73b3a932ecce90f2e7",
      "eventId": "setup-ann-5f507ca469eaf66f",
      "kind": "setup-annotation",
      "record": "llm-dlc/loops/proof-03-stateful-io-setup.md",
      "setupRun": "proof-03-stateful-io-setup"
    },
    {
      "at": "2026-12-25T16:34:06Z",
      "causalOrder": [
        "2026-12-25T16:34:06Z",
        "review-notes-proof-03-stateful-io-review-11b130408c7a"
      ],
      "eventId": "review-notes-proof-03-stateful-io-review-11b130408c7a",
      "kind": "review-notes",
      "reviewRun": "proof-03-stateful-io-review",
      "sha256": "11b130408c7a69846ee34486993816bd428dae63127f9299f5780d5ff3bf4f77",
      "text": "## Review & Fixer Notes\n\n### Fixes applied\n\n- `1d0bdffbeca0` keeps one copy of each array history per loop sample in `lib/src/bmc/fills.rs`. A self-copy previously doubled the work. The new regression failed before the fix and all six array history tests passed afterwards.\n- `0081cdde652c` checks the target, guard, assertion and strict proof mode in `verification/experiments/proof-03-stateful-io/measure.py`. A failed JVM call can no longer refute an inverted control. `report.py` checks incomplete measurements and disagreements across batches before updating a page. Four unit tests passed. The 140 available measurement files matched their frozen registrations and all 611 recorded refutations had matching JVM replays, including repeat measurements.\n- `0ccf911fb68a` corrects the scope, timings, scale controls and transfer counts in `llm-dlc/loops/proof-03-stateful-io-results.md`. `fa443c8414d3` corrects the retry budget in `lib/README.md`. Quick checks, inventory lint, link checks and the frozen registration check passed.\n\n### Notes / follow-ups\n\n- `python3 lib/tools/test_costs.py run --changed --from 0dad3736c209 --slow` passed 181 of 183 suites. All 70 Rust targets passed. The two failures persisted on retry. `factory/test_dark_run.py` passed with the newer full-disk fixture (`7ec0cfe20547`). `jobs/test_script_inventory.py` passed against this workspace with the current guarded writer, which also prepared the review commits. The older writer cannot read the current barrier. Both changes are outside this review.\n- `python3 lib/tools/replay.py review --from 0dad3736c209` found all 70 saved cases in agreement and no changed acceptances or removals. Three historical landing differences concern `judgments.json` and `release.json`. All three matched with the current `factory/rules/landings.py`. No expectations changed.\n- Under `verification/experiments/proof-03-stateful-io/`, I1.4 covers the I1.1 input but lacks a separate point result. Register successors for arbitrary positive chunk partitions in `cases/I2/Study.java` and `cases/I4/Named.java`, and for 12.30 plus separate direct and read-only buffers in `cases/I7/Study.java`. The positive scale control actually uses 1.23. `cases/I6/Study.java` defines `route`, but the measurements do not record it. `shared/Sweep.java` retains only five failure details, so later startup errors can escape classification. Keep the frozen callers intact.\n- Check reference identity in `lib/src/bmc/runtime.rs` before relying on clock-dependent identity proofs. `clock_instant` always allocates. The selected JDK 21 and 25 bytecode returns `Instant.EPOCH` at zero seconds and nanos. In `lib/tests/random_programs.rs`, the refill test can pass with every claim open. Establish a stable minimum for its default seed.\n- H2 stays private."
    },
    {
      "at": "2026-12-25T17:15:31Z",
      "causalOrder": [
        "2026-12-25T17:15:31Z",
        "review-notes-proof-03-stateful-io-review-accc9919dc08"
      ],
      "eventId": "review-notes-proof-03-stateful-io-review-accc9919dc08",
      "kind": "review-notes",
      "reviewRun": "proof-03-stateful-io-review",
      "sha256": "accc9919dc0853f0f517bde711c655eec86f20fc62f76cc3305013cc3655f457",
      "text": "## Review & Fixer Notes\n\n### Answers from the records\n\n- **Assumed return type.** I found no answer that depends on losing a returned object's uncertain class at a join. I matched 140 result files and their raw archives to the job receipts. I checked the per-answer digests and compared each statement with its frozen registration across 12 source revisions. All 2,267 raw outcomes report strict gap mode in both `search` and `stated`, with no assumed gap. They include 982 proofs, 611 refutations repeated on the original JVM side and 674 open results, counting repetitions. I also checked structured results in the benchmark, verification outputs, examples and replays, including packed records. Of the 16 current native or auto benchmark verifications with assumed gaps, ten record zero merges and six omit the count. None assumes a JDK reference return. The eight earlier benchmark verifications with such gaps and the two example runs in assume mode also have zero merges. A strict refusal mentioning the option is no evidence of its use.\n- **Repetition of coupled.** All 96 ID and side pairs from `proof-03-coupled` recur in `proof-03-settled`. The job receipts identify the source and the Git tree of `lib/`. These are `bff78b4223c9` and `2039a18cc4e0` before, `f4440633f5c2` and `82bcafa0e9e0` after. The latter source descends from `7ca240dcf7cb`. The measured checker digests begin `6d1e0d480896` and `6d0da4ffd8f8`. The caller digests, registered rows and deployments agree. All 24 proofs and 30 refutations stand. None is missing or reversed. Of 42 open rows, 38 stayed open. I1.11-any-length, I2.4-prefix and I3.2-memory on the landing became proofs. I3.2-memory on the parent became a refutation. I1.12-late-drift on the parent stayed open in settled and was refuted in renewed. To inspect the first comparison use `python3 verification/experiments/proof-03-stateful-io/report.py --runs DIR --labels coupled settled` with the collected runs directory.\n- **Any length.** `proof-03-any-length` gave 63 proofs, 63 refutations and 39 open rows. `proof-03-any-length-laws` gave 190, 78 and 38. No registered JVM point contradicts a proof and all 141 refutations have matching replays. The two later buffer batches retained all 394 decisions, and settled 15 more. These are historical measurements.\n\n### Fixes applied\n\n- First pass through `c85456b1917f`. `1d0bdffbeca0` shared repeated array histories per sample. `0081cdde652c` rejected incomplete JVM replays, checked registered statements and compared batches. `0ccf911fb68a` corrected scope, timings and transfer counts. `fa443c8414d3` documented retry budgets. The first annotation records their tests.\n- `f7a2b7d25f6a` corrected the assumed-return evidence and added the batch comparison to `llm-dlc/loops/proof-03-stateful-io-results.md`. `f5d809809a49` corrected the induction check, heap joins and arithmetic limits. `6c7153f3e345` corrected epoch identity, added eight counterexamples and required the default refill comparison to decide something. `00369e43a9ee` queued the comparisons on that prepared checker. `e896418f9ade` recorded the result and distinguished historical measurements from this revision.\n\n### Proof rules\n\nEach line names the necessary condition and the check on it. `lo.Limits` is in `lib/tests/fixtures/loop-countermodels/lo/Limits.java`.\n\n- **Moving counters (corrected).** After sign extension to the wider width, a sum or distance must hold modulo that width at entry and after every return to the head. `loops.rs` checks the relations used by `couple` on the back edges. `Candidate::unchanged` now forces a fresh iteration when the entry check weakens a statement without changing the count. `wrap` separates an int from a long.\n- **End of source (justified).** The relation or its precise alternative must hold at entry and after every iteration, including a reset. `Form::Either` checks the disjunction. `reopen` moves back from EOF.\n- **Differences (justified).** `Scalar::Less` computes both operands in the same state at the promoted width. The difference must meet the bound on every back edge, including one that moves the start twice in `distance`.\n- **Strict orders (justified).** `Below` and `Above` use signed strict comparisons. Equality fails in `order`. For termination, `measures` must find one local moving strictly in the same direction on all back edges and structures or the result assumes termination (`lo.H.Endless.turns`).\n- **Arithmetic (made to refuse outside JVM widths).** `linear.rs` allows signed wrap in either direction, checks a contradiction against the original forms and evaluates proposed inputs on the circuits. Arithmetic outside the 64-bit word limit goes back to the bit solver. An unanswered implication cannot remove an obligation.\n- **Array lengths (justified).** The actual length bounds every access and a negative allocation length throws. A nonnegative copy count must fit both lengths after subtracting the count. `large_copy` checks the ranges before writing. The stated HotSpot size and memory assumptions still apply.\n- **Array contents (justified).** A read is the latest covering write or the previous value. `fills.rs` uses the pre-copy snapshot even for `overlap`, and reads of one original array at equal indices must agree. Losing the history permits arbitrary values. A contiguous slice needs `Whole` on each back edge. `overwrite` breaks it.\n- **Replacement objects (corrected).** `loops/heaps.rs` pairs reachable references one-to-one from frames, statics and literals, including pending thread-local initialization. A replacement must retain object metadata and aliases. Changed numbers, lengths and cells must be generalized. `replace` leaves another name for the old array.\n- **Unknown states at joins (corrected).** `alike` keeps assumed and exact classes separate. `align` now rejects two live copies with one allocation number. An absent field gets a default only when declared and all writes are known. `differences` now refuses an unknown first numeric write too. `unset` distinguishes null from no binding. `lib/tests/heap.rs` challenges the assumed return in both join orders.\n- **Clock identity (corrected).** A reading at zero seconds and nanos can be the shared epoch. `runtime.rs` now enters the selected JDK's `Instant.create`. `OneThread.alwaysFresh` must remain open.\n\n### Verification and remaining work\n\n- All eight false assertions in `lo.Limits` failed on the JVM and their controls passed. The epoch and clock controls passed on JDK 21 and 25. Eleven selected Rust unit tests, 87 quick Python checks since the first review, test inventory lint, guide links and all 70 saved replays passed. The frozen registration matched 501 questions.\n- The admitted receipt for `20261225-170400-compare-stateful-i-o-proofs-with-jvm-wit-a1aaf3b1eff6` matches `6c7153f3e345fb8821b4085b77a1405df5167cd5`. All six steps passed, 45 tests executed and none skipped. The checker proved none of the eight false claims. No generated comparison found a wrong answer. The default refill seed gave three refutations, one proof and two open claims. Across 240 arithmetic seeds, 5,689 decisions agreed with the bit solver and 71 were open.\n- No new slow run. The first pass ran 181 of 183 suites successfully, with all Rust targets passing. The full-disk fixture and script inventory failed in that workspace and passed against current integration tooling. The three historical landing differences also agreed there. No expectation changed.\n- **Landing judgment.** The standalone checker passed this review. Both proof-01 runs ended without landing. The watcher still needs to combine the checkers, preserve every refusal, and queue the registered questions and both random comparisons on the merged revision. I cannot certify that combination from separate results.\n- The remaining scope limits still apply. I1.1 lacks a separate point record, I2 and I4 use selected partitions, I6 does not report the storage route, and I7 uses 1.23 in the scale control and lacks separate direct and read-only cases. `shared/Sweep.java` retains only five failure details. Leave broader buffer and text relationships for follow-up. H2 stays private.\n\n<details>\n<summary>54 tests left for the slow selection since the first review at c85456b1917f</summary>\n\nThese are the test runner’s exclusions above 0.2 seconds for this follow-up. The earlier whole-history replay was not repeated.\n\n```text\nexamples/tools/targets/test_gap_inventory.py::DatedPredictionTest.test_each_is_dated_and_points_to_its_observed_blockers_and_the_page\nexamples/tools/targets/test_gap_inventory.py::DatedPredictionTest.test_the_handoff_and_the_page_carry_the_date\nexamples/tools/targets/test_gap_inventory.py::DatedPredictionTest.test_the_readmes_predicted_sections_are_dated_and_point_to_the_page\nexamples/tools/targets/test_gap_inventory.py::DatedPredictionTest.test_the_summaries_keep_their_text\nexamples/tools/targets/test_gap_inventory.py::GapInventoryTest.test_each_observed_gap_has_a_rerunnable_reproducer_an_owner_and_a_closure_test\nexamples/tools/targets/test_gap_inventory.py::GapInventoryTest.test_find_gap_takes_a_gap_id_or_its_part_before_a_colon\nexamples/tools/targets/test_gap_inventory.py::GapInventoryTest.test_index_only_and_render_only_rewrite_the_page_with_the_router\nexamples/tools/targets/test_gap_inventory.py::GapInventoryTest.test_the_committed_page_is_the_rendering_of_the_tree\nexamples/tools/targets/test_gap_inventory.py::GapInventoryTest.test_the_observed_gaps_are_ranked_by_families_then_blocked_obligations\nexamples/tools/targets/test_gap_inventory.py::VerifierInterfaceKindTest.test_no_other_observed_gap_says_dependency_closures_and_the_inventory_groups_the_three\nexamples/tools/targets/test_gap_inventory.py::VerifierInterfaceKindTest.test_the_packets_and_the_sidecars_are_reclassified\nexamples/tools/targets/test_workflow.py::DiscoveryTest.test_a_blocked_target_is_found_by_its_readiness_and_its_gap\nexamples/tools/targets/test_workflow.py::DiscoveryTest.test_a_historical_label_never_becomes_a_claim_status\nexamples/tools/targets/test_workflow.py::DiscoveryTest.test_claim_statuses_come_from_the_latest_current_receipt_and_stale_ones_are_apart\nexamples/tools/targets/test_workflow.py::DiscoveryTest.test_find_reaches_catalogued_and_gap_blocked_targets_and_keeps_predictions_apart\nexamples/tools/targets/test_workflow.py::DiscoveryTest.test_the_fixture_projects_its_readiness_and_no_claim_without_a_receipt\nexamples/tools/targets/test_workflow.py::HandoffTest.test_a_blocker_naming_no_task_is_the_targets\nexamples/tools/targets/test_workflow.py::HandoffTest.test_a_task_that_doesnt_plan_says_so_and_keeps_its_gaps\nexamples/tools/targets/test_workflow.py::HandoffTest.test_a_verifier_record_that_names_its_lib_commit_completes_the_packets_verifier\nexamples/tools/targets/test_workflow.py::HandoffTest.test_an_isolated_copy_of_the_referenced_inputs_resumes_the_task\nexamples/tools/targets/test_workflow.py::HandoffTest.test_observed_predicted_scaffold_and_unevidenced_gaps_stay_apart\nexamples/tools/targets/test_workflow.py::HandoffTest.test_prerequisites_come_first_and_a_stale_receipt_is_apart\nexamples/tools/targets/test_workflow.py::HandoffTest.test_the_command_line_prints_the_packet\nexamples/tools/targets/test_workflow.py::HandoffTest.test_the_inputs_list_the_files_a_claim_cites\nexamples/tools/targets/test_workflow.py::HandoffTest.test_the_inventory_groups_gaps_across_families_by_blocked_obligations\nexamples/tools/targets/test_workflow.py::HandoffTest.test_the_regex_probe_packet_carries_its_observed_gap_packet\nexamples/tools/targets/test_workflow.py::IngestTest.test_a_kill_a_timeout_malformed_output_or_one_side_is_no_result\nexamples/tools/targets/test_workflow.py::IngestTest.test_a_property_checks_receipt_says_how_its_witness_was_replayed\nexamples/tools/targets/test_workflow.py::IngestTest.test_a_receipt_records_the_frozen_claim_key_beside_its_claim_id\nexamples/tools/targets/test_workflow.py::IngestTest.test_a_replay_is_bound_to_its_artifacts_and_reproduced\nexamples/tools/targets/test_workflow.py::IngestTest.test_a_replay_that_shows_the_wrong_outcome_completes_and_does_not_match\nexamples/tools/targets/test_workflow.py::IngestTest.test_a_target_receipt_runs_no_module_tests_and_has_no_patch_excerpt\nexamples/tools/targets/test_workflow.py::IngestTest.test_a_witness_names_the_revision_its_classes_are\nexamples/tools/targets/test_workflow.py::IngestTest.test_an_exit_code_alone_is_no_violation_and_a_witness_is_needed\nexamples/tools/targets/test_workflow.py::IngestTest.test_attempts_are_kept_and_the_claim_follows_the_inputs\nexamples/tools/targets/test_workflow.py::IngestTest.test_frozen_refusal_identifies_one_exact_native_operation\nexamples/tools/targets/test_workflow.py::IngestTest.test_one_property_on_two_revisions_gets_two_claims_and_its_own_verdicts\nexamples/tools/targets/test_workflow.py::IngestTest.test_readiness_reads_the_receipts_ingestion_publishes\nexamples/tools/targets/test_workflow.py::IngestTest.test_the_fixture_revisions_identity_is_its_git_tree\nexamples/tools/targets/test_workflow.py::IngestTest.test_what_cant_be_bound_is_refused_and_nothing_is_published\nexamples/tools/targets/test_workflow_refusal.py::Vf027PacketsTest.test_a_closed_gap_blocks_nothing_and_its_packet_names_the_receipt_that_decided_the_claim\nexamples/tools/targets/test_workflow_refusal.py::Vf027PacketsTest.test_each_blocked_tasks_handoff_next_is_its_refusal_check_with_its_gap_id_and_closure_test\nexamples/tools/targets/test_workflow_refusal.py::Vf027PacketsTest.test_each_of_the_19_tasks_is_blocked_by_its_observed_refusal_as_its_job_recorded_it\nexamples/tools/targets/test_workflow_refusal.py::Vf027PacketsTest.test_the_inventory_ranks_the_five_observed_causes\nlib/tools/test_test_costs.py::Changed.test_a_merge_counts_what_either_side_brought_in_not_only_its_conflict_resolution\nlib/tools/test_test_costs.py::RunningATier.test_a_build_that_fails_is_cargos_own_words_and_a_failure\nlib/tools/test_test_costs.py::RunningATier.test_a_run_gives_its_tests_a_folder_of_its_own_that_goes_with_it\nlib/tools/test_test_costs.py::RunningATier.test_cargo_runs_beside_the_python_files_and_what_passes_on_a_second_run_is_flaky\nlib/tools/test_test_costs.py::RunningATier.test_python_files_run_several_at_a_time_and_a_failed_ones_second_run_is_alone_after_the_others\nlib/tools/test_test_costs.py::RunningATier.test_running_a_tier_reports_each_python_file_and_fails_if_one_does\nlib/tools/test_test_costs.py::RunningATier.test_rust_test_binaries_run_several_at_a_time_the_longest_first_and_a_failing_one_is_shown_whole\nlib/tools/test_test_costs.py::Watching.test_python_file_test_by_test\nlib/tools/test_test_costs.py::Watching.test_watch_records_a_spawned_process_and_passes_the_exit_on\nlib/tools/test_test_costs.py::Watching.test_watch_without_a_directory_only_runs_the_command\n```\n</details>"
    },
    {
      "at": "2026-12-25T17:55:46Z",
      "causalOrder": [
        "2026-12-25T17:55:46Z",
        "review-notes-proof-03-stateful-io-review-5725b93d3f72"
      ],
      "eventId": "review-notes-proof-03-stateful-io-review-5725b93d3f72",
      "kind": "review-notes",
      "reviewRun": "proof-03-stateful-io-review",
      "sha256": "5725b93d3f72542bbe3d9eeeb2672eaec002a935a3d6d6ce490702810891b12b",
      "text": "## Review & Fixer Notes\n\n### Answers from the records\n\n- **Assumed class of a return.** No recorded answer I found depends on this fault. It needs an assumed reference return and a join that loses its uncertain type. I checked 140 job receipts, their output and raw archive digests, the per-answer hashes, the statements and the registrations at 12 source revisions. All 2,267 stateful I/O outputs say `strict` in both `search` and `stated`. None reports an assumed gap. Counting repetitions, there are 982 proofs, 611 refutations with matching JVM replays and 674 open rows.\n- I also checked the structured results and packed records in the benchmark, verification outputs, examples and replays. In `lib/benchmark/results.json`, the 16 native or auto verifications with assumed gaps list constructors, void methods or invokedynamic only. Ten report zero merges and six omit the count. The November 6 benchmark receipt has eight such verifications with zero merges. The archived assume-mode receipts for examples 144 and 145 both report zero merges. Their present records are strict.\n- **Repetition of coupled.** The receipts and library trees identify `bff78b4223c9` (`lib` tree `2039a18cc4e0`, checker `6d1e0d480896`) for `proof-03-coupled`, and `f4440633f5c2` (`82bcafa0e9e0`, checker `6d0da4ffd8f8`) for `proof-03-settled`. Only the latter descends from `7ca240dcf7cb`. All 96 checker rows recur on the same side with the same registered question, caller digests and deployment. The 24 proofs and 30 refutations stand. None is missing or reversed. Of the 42 open rows, 38 stayed open and four changed.\n\n| Question | Side | Coupled | Settled |\n|---|---|---|---|\n| I1.11-any-length | landing | open | proved |\n| I2.4-prefix | landing | open | proved |\n| I3.2-memory | landing | open | proved |\n| I3.2-memory | parent | open | refuted |\n\n- The parent of I1.12-late-drift stayed open in `settled` and was refuted in `renewed`. The witness changed without changing the refutation for I6.5-bare on the parent and I7.9-positioned, I7.10-sliced and I7.11-cut-short on the landing. All 98 JVM measurements agreed, including the two JVM-only rows of I5.3-archive. To compare the records use `python3 verification/experiments/proof-03-stateful-io/report.py --runs DIR --labels coupled settled` with the collected runs directory.\n- **Any length.** `proof-03-any-length` gave 63 proofs, 63 refutations and 39 open rows. `proof-03-any-length-laws` gave 190, 78 and 38. I compared 609,743 and 3,981,227 JVM points respectively, including the JVM-only questions, with the verdicts. No sampled point broke a proof. Each of the 141 refutations has a matching single-point JVM replay. Both later buffer batches retained all 394 decisions and settled 15 more. The 16 tables covering these comparisons in `llm-dlc/loops/proof-03-stateful-io-results.md` match the available measurements.\n\n### Proof rules\n\nThe deterministic JVM challenges are in `lib/tests/fixtures/loop-countermodels/lo/Limits.java`, `lib/tests/fixtures/claims/claims/Lengths.java` and `lib/tests/pairing.rs`.\n\n- **Moving counters (corrected).** Sign-extend to the wider operand, then check the sum or distance modulo that width at entry and on every back edge. `loops.rs` checks the relations that `couple` writes into the state. `Candidate::unchanged` now compares statements and requires another iteration if even one weakens. The int and long in `wrap` part at overflow.\n- **End of source (justified).** The relation or its precise exception must hold at entry and after every turn. `Form::Either` checks the disjunction even when a reset leaves EOF, as in `reopen`.\n- **Differences (justified).** `Scalar::Less` takes both operands from one state and subtracts at the wider width. The bound must survive all back edges. In `distance` one edge moves the start twice.\n- **Strict orders (justified).** `Below` and `Above` compare signed values strictly. Equality breaks `order`. Termination requires the same local to move strictly in the same direction on every back edge across structures. If `measures` finds none, the result states the termination assumption.\n- **Arithmetic (made to refuse outside JVM widths).** `linear.rs` covers signed wrap in either direction, checks contradictions against the original forms and validates candidate models on circuits. Wider words and unanswered questions go to the bit solver. An unproved implication cannot discharge a condition.\n- **Array lengths (justified).** Lengths bound every access. Negative lengths throw. `large_copy` checks nonnegative positions and count and that each position fits its own length minus the count before writing. The HotSpot size and memory assumptions still apply.\n- **Array component type (corrected).** A primitive copy requires matching element types even at count zero. `classfile/bytecode.rs`, `bmc/mod.rs` and `interp/mod.rs` now preserve the distinct allocation types of boolean and byte arrays. `flags` and `Wrong.mixed` exercise both outcomes.\n- **Array contents (justified, search bounded).** The latest covering write wins. `fills.rs` reads a copy from the pre-write snapshot, including `overlap`. Equal indices of one original array must agree. Unknown history permits arbitrary values. A contiguous piece must stay in bounds and satisfy `Whole` after every turn. `overwrite` breaks it. Exhausting the search for a first write or a source drops the proposed relation.\n- **Arrays across versions (corrected).** Equal reads may share a value only for equal contents and indices. A change to the name of a summarized array’s contents, including loss of the name, is a write in `loops/heaps.rs`. A second loop in `app.Twice` separates the two versions.\n- **Replacement objects (corrected).** Pair all reachable references one-to-one from frames, statics and literals, including pending thread-local keys. The metadata and aliases must agree and all changed numbers, lengths and cells must be generalized. `replace` retains a name for the old array.\n- **Unknown states (corrected).** `alike` distinguishes assumed and exact classes. `align` refuses duplicate allocation names. A missing field takes a default only when declared and all writes are known. Unknown first writes require another state. `unset` distinguishes no binding from null. Paired summaries in `ties.rs` also refuse reuse for assumed classes and reflective members.\n- **Clock identity (corrected).** At zero seconds and nanos the result can be `Instant.EPOCH`. `runtime.rs` uses the selected JDK’s `Instant.create`. The false claim `OneThread.alwaysFresh` must remain open.\n\n### Fixes and verification\n\n- The first pass through `c85456b1917f` shared repeated array histories (`1d0bdffbeca0`), checked JVM results and strict statements (`0081cdde652c`), and corrected measurements and retry budgets (`0ccf911fb68a`, `fa443c8414d3`).\n- `f7a2b7d25f6a` corrected the evidence and recorded the batch comparison. `f5d809809a49` corrected induction, joins and arithmetic limits. `6c7153f3e345` corrected clock identity, added eight counterexamples and prevented an all-open default refill test from passing. `00369e43a9ee` queued the comparisons. `e896418f9ade` and `15322a6844ff` recorded that review.\n- All eight false assertions failed on a JVM and their controls passed. The job `20261225-170400-compare-stateful-i-o-proofs-with-jvm-wit-a1aaf3b1eff6` ran 45 tests without skips on `6c7153f3e345`. None of the eight false assertions was proved. Two **additional** false proofs surfaced in this pass. The earlier checker is unsafe.\n- `6e717a297e7c` queued a two-loop comparison. Job `20261225-172220-measure-two-loops-writing-one-array-on-t-2bfdf844e2a8` ran both JVMs but supplied bytes to a text reader and saved no verdict. `d11b0099bda3` corrected the wrapper and queued the same comparison on both sides. `20261225-173210-read-the-second-loop-comparison-as-text-b471af42f4f4` recorded verified equality on `6c7153f3e345` despite JVM results 1 and 2. After the correction in `c7c38a930f11` and the history search limits in `30374af398da`, `20261225-173212-compare-the-corrected-array-summaries-wi-19d40416eaec` refuted it at x = 0 and passed 71 tests. None of the 2,267 registered stream outputs used the paired comparison.\n- `132b0a42cf87` makes the measurement require agreement of the two gap modes and catches a proof contradicted by a replay in another batch even if all sampled points passed. The two added checks failed before the fix. All four reader tests passed afterwards.\n- `5c36b9f0f140` queued `20261225-173940-check-the-component-type-of-a-new-array-8acca23436d1`. It recorded a false proof of a boolean-to-byte copy on `30374af398da`. JDK 21 and 25 rejected counts 0, 1 and 100,000. `9871ab90a1b8` corrected allocation types and added the controls. The decoder test failed before the fix and passed after it. `aa6cfd35f037` queued both counterexamples and the regression suites on that prepared revision.\n- The admitted receipts for `20261225-174441-recheck-both-false-array-claims-against-2a67e05c0472` and `20261225-174439-test-stream-and-paired-proofs-after-corr-2593260745f3` match `9871ab90a1b8d5ed388ee4cc79a52e4cc2807634`. The checked library tree was `c028e0fa2c9d`. Both strict claims were refuted. The witnesses x = 0 and n = 0 repeated in the interpreter and separately on the JVM. All 73 tests passed without skips, including the paired checks, eight boundary cases, generated JVM programs and arithmetic comparisons. The default refill seed decided four of six claims. Across 240 arithmetic seeds, 5,689 decisions agreed with the bit solver and 71 questions stayed open.\n- `a804c2794b9e` records the two corrections and their evidence in `verification/findings.md` and the results page. The 501 frozen questions matched their registrations. The quick selection passed 1,410 Python tests. Inventory lint, guide links and all 70 saved replays passed. Replay review showed no new acceptance or removal.\n\n### Notes and follow-ups\n\n- **Landing judgment.** The standalone checker at `9871ab90a1b8` passed the targeted soundness review. The earlier builds that made the false proofs are unsafe. The combined checker is still untested. Both proof-01 runs ended without landing, so the watcher must merge the checkers, keep every refusal, then queue all 501 registered questions and both briefs’ random comparisons on the merged revision. Compare each question and side before relying on the older measurements.\n- For paired comparisons, recheck any older proof that reads a table changed by a later loop after the first summary. The registered stream callers have no direct boolean array allocation. I cannot exclude its use in transitive library code from these records alone. An external exhaustive match on `classfile::ArrayKind` must cover the added `Boolean` variant.\n- Keep the existing scope limits under `verification/experiments/proof-03-stateful-io/`. I1.1 lacks a separate point record. I2 and I4 use selected partitions. I6 does not report the storage route. I7 uses 1.23 in its scale control and lacks separate direct and read-only cases. `shared/Sweep.java` keeps only the first five failure details. Extending the relation between a buffer and its text remains a follow-up. H2 stays private.\n\n<details>\n<summary>Tests left out of the quick selection after the first review</summary>\n\nNo new slow run was started. The quick selection from `c85456b1917f` at `aa6cfd35f037` reported 1,237 exclusions. I compared the scheduler’s list with `lib/tests/costs.json` and the 1,410 executed test names in run `99643290d52045c88a2f7401adbb63c4`. Of the exclusions, 71 are old timing entries absent from this tree. The remaining 1,166 tests span 125 files. These are 766 in llm-dlc, 232 in jobs, 63 in examples, 62 in verification, 25 in factory, 17 in lib and one in loops.\n\nThe following list uses inclusive line numbers of the frozen inventory at `9871ab90a1b8`, unchanged at the time of the quick selection. The command prints every omitted test by path and name without running it.\n\n```sh\npython3 - <<'PY'\nimport json, subprocess\nlines = subprocess.check_output([\n    \"jj\", \"--ignore-working-copy\", \"file\", \"show\", \"-r\", \"9871ab90a1b8\", \"lib/tests/costs.json\"\n], text=True).splitlines()\nomitted = \"\"\"\n2379 2391 2421 2429 2439 2446-2447 2458 2461 2464 2467 2478-2479 2485 2499-2500 2524-2525 2641-2652\n2954-2982 2991-2994 2996-3003 3007 3036 3039 3046 3048-3059 3062 3081 3083 3094 3097 3101 3103-3108\n3111-3117 3122 3124-3127 3146-3159 3170-3178 3194-3197 3202 3204-3231 3238-3246 3252 3254-3255 3258-3259\n3269-3270 3272-3289 3292 3294-3296 3300 3311-3313 3345 3347-3358 3365-3373 3379-3383 3394 3396-3397\n3406-3411 3413 3433-3434 3436 3460-3478 3509 3511 3513-3516 3526-3545 3556-3569 3571-3578 3580-3583 3660\n3715 3803 3805 3808 3811-3812 3833 3836-3838 3840-3841 3844 3846-3848 3892-3894 3899-3904 3906-3909\n3911-3915 3921-3922 3929 3934 3936-3937 4034-4035 4037-4038 4040-4058 4064-4065 4075-4076 4078 4081-4085\n4087-4095 4097-4103 4107-4115 4118-4126 4128-4132 4134 4145-4146 4163-4168 4170-4172 4174-4178 4180\n4182-4186 4190-4222 4249-4254 4293-4297 4334-4335 4338 4342-4343 4363 4365-4366 4368-4369 4372 4374-4378\n4381-4384 4388 4402 4413 4450 4453 4456-4459 4461 4463 4465 4475 4479 4487-4488 4491 4494 4499-4512\n4514-4516 4519 4523-4528 4534-4539 4557-4588 4592-4593 4597-4613 4621-4623 4641 4645-4646 4649 4658-4659\n4701 4704-4706 4708 4711-4712 4728 4730-4731 4734 4736-4744 4759 4761 4764 4768 4771 4773-4782 4800-4810\n4814-4815 4818 4820 4823 4826-4828 4832-4838 4840 4844 4850-4851 4853-4855 4857 4860 4879 4897 4920 4949\n4951-4952 4955 4958 4966 4984 4991 4993-5000 5011 5013 5015-5016 5018-5019 5021-5055 5057 5064-5079\n5081-5092 5100-5124 5128-5129 5135-5137 5139-5149 5151-5152 5156 5161-5162 5164-5169 5171-5173 5187-5188\n5236-5245 5264-5265 5321 5364-5380 5382-5383 5391-5392 5399 5429 5439-5449 5451 5461-5484 5497 5499 5506\n5527 5529 5533-5534 5537 5563 5566-5575 5578-5582 5584-5585 5588-5589 5595 5619-5653 5660-5668 5674-5692\n5695-5710 5713-5715 5717 5719-5737 5739-5756 5760-5765 5767-5785 5792 5794-5805 5816 6037-6049 6064-6104\n6106-6108 6113-6115 6118-6119\n\"\"\"\nfor item in omitted.split():\n    first, _, last = item.partition(\"-\")\n    for line in lines[int(first)-1:int(last or first)]:\n        test = json.loads(line.rstrip(\",\"))\n        print(test[\"file\"] + \"::\" + test[\"name\"])\nPY\n```\n\nThe first review ran the full changed selection. All 70 Rust targets passed. The full-disk fixture in `factory/test_dark_run.py` and `jobs/test_script_inventory.py` failed on this line and passed with the current integration tooling. Three historical landing differences also agreed there. No expectations changed. The complete Rust suite and the whole-history replay were not repeated after that first review. The targeted Rust suites and the 70 saved replays are separate checks.\n\n</details>"
    },
    {
      "at": "2026-12-25T19:07:44Z",
      "causalOrder": [
        "2026-12-25T19:07:44Z",
        "review-notes-proof-03-stateful-io-review-5b8bd9417db7"
      ],
      "eventId": "review-notes-proof-03-stateful-io-review-5b8bd9417db7",
      "kind": "review-notes",
      "reviewRun": "proof-03-stateful-io-review",
      "sha256": "5b8bd9417db7c1135b21f92d73185d70bf985ff38c24d685662baa90efd25c17",
      "text": "## Review & Fixer Notes\n\n### Round 4 · Independent cases\n\nI asked the ten questions and their controls on prepared `9ad09ed1b58c` before changing the checker. The [baseline](../../verification/jobs/2026/12/25/20261225-181943-build-the-baseline-checker-for-the-ten-v-42c573eb5015.json) reproduced seven incorrect or inadequately qualified proofs and one process abort. Cases 5 and 6 already agreed with the JVM. The [repeat](../../verification/jobs/2026/12/25/20261225-185434-confirm-all-ten-cases-on-the-final-strea-36442fac09f9.json) uses `3faa65e6fef1` (library tree `aa451bf5f521`). The Java inputs match by digest. The [results page](../../llm-dlc/loops/proof-03-stateful-io-results.md) links the earlier measurements and the CPIO comparison.\n\n| Case | Disposition | What was checked |\n|---|---|---|\n| 1 | Corrected | `607d996928cc` requires current bytes in `bmc/bytes.rs`. The old proof over a summarized loop now fails at n = 30. Full unwinding gives the same witness. |\n| 2 | Made to refuse | The same guard rejects stale cells after a computed write following a large allocation. The JVM returns zero for all six indices with n = 100. |\n| 3 | Made to refuse | `7ae4ca51bb2e` checks the loop interval before using a summary. Both bounds refuse `L.f`. A labelled continue, a delayed exception and a scan restarted after repair exercise the crossing edges. |\n| 4 | Corrected | `8e500075b2f6` runs a pending jump on its own path. The product test now fails at (0, 0, 0). A forced undecided probe covers both a conditional and a switch. I checked siblings ending in a gap or throw too. |\n| 5 | Corrected | `f5d809809a49` compares statements at entry and after later proposals, including relations of three numbers. `8e500075b2f6` adds the Java regression. Both builds refute the claim at (65536, 5001). |\n| 6 | Corrected | `9871ab90a1b8` preserves boolean allocations. `8a5f4e1f3839` adds the four cast and type checks and a filled slice. Only `boolIsBool` holds among the four. `castOk` throws. |\n| 7 | Corrected | `89bae68e7385` admits any nonnegative reading of all three memory figures. The 2 MiB claim stays open. A JVM with Serial GC reported 1,966,080 bytes. |\n| 8 | Made to refuse | `c12fd6ed837f` removes the fixed default from the charset model. Both the query and the stream read stay open. Under the C locale, JDK 21 and 25 both changed from true with UTF-8 to false with COMPAT. |\n| 9 | Corrected | `45fbc1e9c687` compares canonical bits in generated observations. `3faa65e6fef1` uses floating array opcodes. Both widths distinguish the signs of zero, including in arrays. Distinct NaN payloads still agree. |\n| 10 | Corrected | `4af140cf348a` uses a bounded SAT query before reading its model. Both bounds return JSON and exit 1. The open answer gives 70,001 elements. A successful arithmetic probe alone supplies only a snapshot. |\n\n### Proof rules\n\n- **Moving counters · corrected.** Widen with the JVM sign rules, check the relation modulo the common width at entry and on every back edge, and repeat the iteration if any of its assumptions weaken.\n- **End of source · justified.** The whole disjunction of the relation and the precise exception must be inductive, including an iteration that leaves EOF again.\n- **Differences · justified.** Both operands come from one state, with subtraction at the wider JVM width. Check the bound on every return to the head.\n- **Strict order · justified.** Signed comparisons exclude equality. Termination needs progress of the same local in one direction on every edge and across structures, or an explicit termination assumption.\n- **Loop control · made to refuse.** An exit cannot return to the region with the summary still installed. Decline crossing branches and exceptional re-entry. Every feasible sibling of a covered jump must proceed.\n- **Arithmetic · corrected.** A learned choice must retain its meaning across backtracking. `b86070ea4e42` separates zero extension from a recorded sum and conditional gates from either polarity of a comparison. A direct regression failed first. Different operand widths and words wider than 64 bits lose the shortcut.\n- **Array bounds and type · corrected.** Every access and both ends of a copy must fit. Primitive components must match even for zero elements. A byte load or store opcode alone does not identify the allocation.\n- **Array contents · corrected.** The latest covering write wins. Copies use the pre-write source. Unknown cells cannot supply old bytes. I checked digest comparisons, copying, filling and clones. A contiguous piece needs bounds and preservation on each turn. Running out of history search loses the candidate.\n- **Paired contents · corrected.** Sharing needs equal contents and indices. Losing or changing a content name is a write. Compare the actual floating-point representation after canonicalizing NaNs.\n- **Replacement objects · corrected.** Match all live roots and aliases one to one, including pending thread-local keys. Metadata must agree and the summary must generalize every changed length, number or cell.\n- **Unknown states · corrected.** Keep uncertain classes separate from exact ones. Require unique live allocation identities. A missing field gets a default only when declared and fully tracked.\n- **Platform state · corrected.** Preserve the JDK epoch identity. Avoid numeric heap floors. A recorded initialization does not bind a later charset query.\n\n### Record checks and remaining work\n\n- I found no recorded answer dependent on the fault fixed by `7ca240dcf7cb`. The earlier review checked 140 available receipts and 2,267 strict answers with no assumed gaps. The benchmark and example records did not combine an assumed reference result with a loss of its uncertain class.\n- All 96 `coupled` sides recur in `settled` on `f4440633f5c2`, a descendant of the fix. All 24 proofs and 30 refutations stand. Of 42 open sides, 38 stayed open. I1.11-any-length, I2.4-prefix and I3.2-memory on the landing became proofs. I3.2-memory on the parent became a refutation. None was missing or reversed.\n- Of the 2,267 available archived outputs, 50 mention the heap floor. I could verify ten distinct I4 sides in five batches. I could not reconcile the count of 58 in the independent review with the available records. The [diagnostic](../../verification/jobs/2026/12/25/20261225-184835-isolate-the-usable-heap-change-in-the-cp-b3883eb92cc7.json) kept the earlier default charset. With the heap floors removed, I4.6 and I4.7 on the landing, I4.8 on the parent and I4.9 on both sides reopened on memory-dependent candidates. All five refutations repeated. With the charset correction all ten [stay open](../../verification/jobs/2026/12/25/20261225-183744-recheck-cpio-stream-claims-without-heap-06db814ed0a4.json) at a separate runtime call in `AbstractStreamBuilder`. All 157,764 JVM points repeated. `1b8d700ef246` keeps the earlier diagnostic out of the current columns. The 68 decisions shown for the seven named changes are the latest recorded ones per question, including historical builds.\n- `882d49e7f625` records the seven new findings, the cases and supporting receipts. The comparison step for the ten cases and their controls ran in 106 s. All 85 tests ran without skips or failures in 375 s, peaking at 3.1 GiB. The generated programs showed no JVM disagreement. Across 240 arithmetic seeds, 5,689 decisions agreed with the bit solver and 71 stayed open. The [final suite](../../verification/jobs/2026/12/25/20261225-185432-test-stream-and-floating-array-regressio-bfa26e7335b7.json) replaces two earlier suites that both caught the integer opcode on double arrays. The first generic job found no installed checker and was replaced with the verification workload. The 115 quick Python tests and 70 saved replays passed across the round. Replay review since `0dad3736c209` showed no new differences, accepted changes or removals. Inventory lint, model parity, guide links and the review of replay differences passed. No replay expectation changed. `419831166c21` explains the limits in the guide.\n- No slow run was started in this round. The 58 exclusions in this round are listed below. The larger selection from earlier rounds remains in the preceding annotation. The full Rust suite and whole-history replay have not been repeated on this checker.\n- The decisions of the word engine are not counted separately on the proof line. I found no independently reproduced fault from caching fills by content and index or laid pieces by fill and search mark. Primitive copies require matching types. Widening records the source width, and `lay` issues a new mark for each proposed piece. The earlier caveats on benchmark scope still apply. The reported list equality direction and boxed conversion in `lib/src/interp/natives.rs` need separate replay review during integration. The buffer-to-text relation stays separate. H2 stays private.\n- **Landing** The standalone checker passed these targeted tests. Integration is **not cleared**. Both proof-01 runs ended without landing. The watcher must combine the checkers, preserve both sets of refusals and queue the 501 registrations and both briefs' random comparisons on the combined revision. Compare at the level of each question and side before treating historical proofs as current.\n\n<details>\n<summary>Tests omitted by the quick selection from 9ad09ed1b58c</summary>\n\nThese are inclusive line ranges in the committed inventory. The command prints every omitted file and test name without executing a test.\n\n```sh\npython3 - <<'PY'\nimport json, subprocess\nlines = subprocess.check_output([\n    \"jj\", \"--ignore-working-copy\", \"file\", \"show\", \"-r\", \"3faa65e6fef1\", \"lib/tests/costs.json\"\n], text=True).splitlines()\nfor span in \"2650-2661 2936 2958 2963-2991 3000-3003 3842 3845-3847 3849-3850 3853 3855-3857 5070\".split():\n    start, _, end = span.partition(\"-\")\n    for line in lines[int(start)-1:int(end or start)]:\n        row = json.loads(line.rstrip(\",\"))\n        print(row[\"file\"] + \"::\" + row[\"name\"])\nPY\n```\n\n</details>"
    },
    {
      "at": "2026-12-25T20:00:17Z",
      "causalOrder": [
        "2026-12-25T20:00:17Z",
        "review-notes-proof-03-stateful-io-review-b28a3435b896"
      ],
      "eventId": "review-notes-proof-03-stateful-io-review-b28a3435b896",
      "kind": "review-notes",
      "reviewRun": "proof-03-stateful-io-review",
      "sha256": "b28a3435b896ec9b3a185d5fceece2aeab5f10136325af9461170217ebcbb32f",
      "text": "## Review & Fixer Notes\n\n### Round 4 · Replay and evidence checks\n\nThe [repeat at the review head](../../verification/jobs/2026/12/25/20261225-192626-check-ten-java-cases-and-the-exact-loop-2815a5304bdb.json) ran the ten cases at `e2de711ce3e4` before this pass changed code. Its library tree matches `3faa65e6fef1`. The original 21 checks kept their verdicts and witnesses, with matching Java inputs and JVM results.\n\n### Fixes applied\n\n- `5de670c96e26` makes the interpreter refuse ranges and comparators in `Arrays.equals` and explicit result classes in `copyOf` and `copyOfRange`. The range caused a panic. The other three silently gave the wrong answer.\n- `1d9e7698dfc9` distinguishes signed zeros in primitive array replay and gives all NaNs of one width the same equality and hash treatment. `6b56246172f8` hashes boolean cells using the JVM constants. `542214b06f79` narrows boxed floats and doubles through the JVM conversion to int. These corrections agree with the corresponding rules in proof-01.\n- `e636559c8692` calls `equals` on the query and respects search order in list membership, indexing and removal. Replay sees replacements made by a callback and refuses a structural change. The original interpreter disagreed with [the list controls](../../lib/tests/fixtures/claims/claims/ListSearch.java) and [the array and number controls](../../lib/tests/fixtures/claims/claims/ReplayChecks.java). The controls passed on JDK 21 and 25. The three interpreter tests passed.\n- `7bd6130eef4c` counts successful arithmetic queries and implied loop facts separately from solver calls in native statistics, logs and proofs. It corrects the comments about large arrays. `6dfe189c2f4c` keeps the arithmetic count in the stream measurements. The evidence regression failed before the fix and all five tests passed afterwards.\n- The submissions in `cb365c9c4724` and `d54d8c2dbf87` pin prepared revisions. `6aeac973bcc9` records the [suite](../../verification/jobs/2026/12/25/20261225-194501-check-the-interpreter-against-java-and-r-fb2e1f03f5cf.json) and [case comparison](../../verification/jobs/2026/12/25/20261225-194503-repeat-the-ten-java-cases-with-the-repla-860c14b9898a.json) on `7bd6130eef4c`. Both receipts match the admitted tree. All 94 tests passed without skips. The generated programs showed no disagreement with the JVM. Of 5,760 arithmetic questions, 5,689 decisions agreed with the bit solver and 71 stayed open. The 21 original checks repeated, including exit 1 and 70,001 elements at both witness bounds. A 22nd check proved that `C.a1` returns zero or one. It reported one arithmetic answer and zero SAT calls.\n\n### Proof rules and independent cases\n\n- **Counters and entry · corrected (5).** Use JVM extension and modular arithmetic at a common width. Require the same statements at entry and on every back edge. Rerun induction after any weakening.\n- **Past EOF · justified.** Prove the complete disjunction, including paths on which the EOF exception ceases to hold.\n- **Differences · justified.** Subtract two values of the same state at the wider width and preserve the bound on each return.\n- **Strict orders · justified.** Exclude equality. Termination needs progress of the same bounded local in one direction across every edge and structure, or a named assumption.\n- **Control flow · made to refuse (3), corrected (4).** No unexamined re-entry is allowed. A covered jump cannot end a sibling path through a branch or switch.\n- **Array types and bounds · corrected (6).** Distinguish the declared primitive components even on empty copies. Check both ranges before moving data.\n- **Array contents · corrected (1), made to refuse (2).** Read only current cells, using the latest covering write and pre-copy source. No summary can supply stale bytes.\n- **Slices · justified within the recorded limits.** A claimed prefix needs an in-bounds contiguous source and destination and preservation on each path. A search mark identifies one array and its fixed starting contents. Widening reads the underlying element at its original width.\n- **Paired observations · corrected (9).** Only identical contents at matching indices may share reads. Compare floating-point values after canonicalizing NaNs, preserving the sign of zero.\n- **Replacement objects · corrected.** Pair live roots, aliases and thread-local keys one-to-one, retain metadata and generalize all changed fields, lengths and cells.\n- **Unknown state · corrected.** Preserve class uncertainty and unique live identities. Only an unwritten declared field in tracked state may supply a default.\n- **Platform · corrected (7), made to refuse (8).** Require only nonnegative memory figures. A startup observation does not determine a separate default-charset call.\n- **Arithmetic and model reads · corrected (10).** Lessons retain the operation and polarity that gave them meaning. Mismatched widths and words over 64 bits bypass arithmetic. Read SAT values only after a successful solver query.\n\n### Records and remaining work\n\n- **Assumed return types.** No recorded answer was found to depend on the fault in `7ca240dcf7cb`. I matched 142 receipts to both outputs and checked all 2,287 raw results, including the 20 CPIO diagnostic and repeat answers. Both gap fields were strict throughout, with no assumed gaps. The earlier benchmark and example review still applies.\n- **Repetition.** I checked all 96 `coupled` verdicts at `bff78b4223c9` against `settled` at `f4440633f5c2`, a descendant of the fix. None was missing. All 24 proofs, 30 refutations and 38 open answers repeated. I1.11-any-length, I2.4-prefix and I3.2-memory became proofs on the landing. I3.2-memory became a refutation on the parent. All 98 JVM measurements matched.\n- The two any-length tables agree with the collected records. Rechecking across batches found no JVM conflict. The CPIO diagnostic remains excluded from current answers. All ten affected sides stay open. The historical 50 heap mentions still do not account for the independent count of 58.\n- Series checks from `e2de711ce3e4` passed 1,121 quick Python tests, all 70 saved replays, inventory lint and guide links. Replay review from `0dad3736c209` found no changes to judge. Earlier proof builds and older interpreter-derived contracts have not all been repeated.\n- **Landing remains pending.** Only proof-01 setup has landed. The watcher must merge both checker lines, retain both sets of refusals and queue all 501 registered questions including the 101 buffer questions and both briefs' random comparisons. Compare every question by side before treating historical answers as current. The relation between a buffer and its text stays separate.\n\n<details>\n<summary>Slower tests omitted by the combined quick selection</summary>\n\nNo slow tests were started. Of 1,560 timing entries omitted by the selection, 1,456 have names in this revision's inventory across 147 files. The numbers below are inclusive line ranges in that pinned inventory. This prints those names without running tests.\n\n```sh\npython3 - <<'PY'\nimport json, subprocess\nrows = subprocess.check_output([\n    'jj', '--ignore-working-copy', 'file', 'show', '-r', '7bd6130eef4c', 'lib/tests/costs.json'\n], text=True).splitlines()\nfor span in \"\"\"\n2363 2386 2389 2391 2398-2399 2402-2403 2410-2414 2418 2423 2433 2436-2437 2441 2451\n2458-2461 2463 2467 2469-2470 2473 2476-2479 2486 2490-2491 2497 2501 2511-2512 2516-2517\n2523 2536-2537 2549 2653-2664 2939 2961 2966-2994 3003-3006 3008-3015 3019 3041 3048\n3050-3051 3058 3060-3071 3074 3078 3093 3095-3096 3099-3101 3104-3120 3123-3130 3132\n3134-3141 3158-3171 3176-3178 3182-3190 3206-3209 3214 3216-3243 3250-3258 3264 3266-3271\n3281-3282 3284-3304 3306-3312 3323-3325 3343-3344 3346 3357 3359-3370 3377-3385 3391-3395\n3403 3406 3408-3409 3418-3423 3425 3445-3446 3448 3454 3463 3472-3490 3493 3496 3498-3499\n3501 3504 3506 3509 3521 3523 3525-3528 3538-3558 3568-3581 3583-3590 3592-3595 3672\n3724-3725 3727 3733 3740 3815 3817 3820-3821 3823-3824 3845 3848-3850 3852-3853 3856\n3858-3860 3904-3906 3911-3927 3932-3934 3940-3941 3946 3948-3949 4043 4045-4047 4049-4050\n4052-4071 4075-4078 4087-4088 4090-4091 4093-4107 4109-4115 4119-4128 4130-4138 4140-4144\n4146 4157-4159 4175-4198 4202-4234 4261-4266 4305-4309 4338 4342 4346-4348 4350-4355\n4374-4397 4400-4402 4404 4408-4409 4414 4425 4433 4436 4446 4451-4460 4462 4465-4466\n4468-4475 4477-4480 4487 4490-4492 4499-4500 4503 4506 4508-4509 4511-4540 4543 4545-4552\n4554-4555 4561 4569-4601 4604-4605 4609-4626 4633-4635 4639 4642-4643 4645-4647 4649-4651\n4653 4657-4658 4661 4670-4671 4713 4716-4718 4720 4723-4724 4732 4740 4742-4743 4746-4757\n4762 4769-4771 4773 4776 4780 4783 4785-4794 4800 4805-4808 4812-4822 4826-4830 4832 4835\n4838-4840 4844-4850 4852 4854 4856-4857 4859-4869 4871-4872 4879 4881-4882 4891-4892\n4896-4898 4907 4909 4925 4927 4929 4931-4932 4935-4941 4943 4945 4947 4949 4955 4961-4964\n4967-4968 4970 4973 4975 4977-4978 4981 4983 4985 4989 4996 5003 5005-5012 5019-5091\n5093-5104 5110 5112-5137 5139-5143 5145 5147-5149 5151-5161 5163-5166 5168 5173-5181\n5183-5186 5192 5198-5201 5245 5248-5257 5262-5264 5276-5277 5317-5318 5321 5328 5330\n5333-5334 5360-5361 5363 5365-5366 5368 5376-5395 5401 5403-5404 5411 5441 5448-5463 5466\n5471 5473-5496 5509 5511 5518 5539 5541 5545-5546 5549-5550 5552 5575 5578-5587 5590-5594\n5596-5598 5600-5601 5603-5607 5622 5631-5665 5672-5680 5686-5704 5707-5723 5725-5727 5729\n5731-5768 5772-5777 5779-5797 5804 5806-5817 5828-5829 5843-5844 5846 5848-5849 5852 5855\n6049-6061 6076-6116 6118-6120 6125-6127 6130-6131 6169-6171\n\"\"\".split():\n    a, _, b = span.partition('-')\n    for line in rows[int(a)-1:int(b or a)]:\n        t = json.loads(line.rstrip(','))\n        print(t['file'] + '::' + t['name'])\nPY\n```\n\n</details>"
    }
  ],
  "appliedEvents": {
    "ev-df611af0f74edcfe": {
      "at": "2026-12-23T22:33:31Z",
      "kind": "created"
    },
    "land-bind-322736ec2bb39e": {
      "at": "2026-12-26T15:37:57Z",
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "1-land",
        "322736ec2bb39e"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-8738a780025366": {
      "at": "2026-12-24T02:23:16Z",
      "causalOrder": [
        "2026-12-24T02:23:16Z",
        "1-land",
        "8738a780025366"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-b474127179e63e": {
      "at": "2026-12-26T15:37:57Z",
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "1-land",
        "b474127179e63e"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-cc8547744b3606": {
      "at": "2026-12-26T15:37:57Z",
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "1-land",
        "cc8547744b3606"
      ],
      "kind": "runtime-binding"
    },
    "land-res-b474127179e63e": {
      "at": "2026-12-26T15:37:57Z",
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "land-res-b474127179e63e"
      ],
      "kind": "result-recorded"
    },
    "land-run-322736ec2bb39e": {
      "at": "2026-12-26T15:37:57Z",
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "1-land",
        "322736ec2bb39e"
      ],
      "kind": "run-recorded"
    },
    "land-run-8738a780025366": {
      "at": "2026-12-24T02:23:16Z",
      "causalOrder": [
        "2026-12-24T02:23:16Z",
        "1-land",
        "8738a780025366"
      ],
      "kind": "run-recorded"
    },
    "land-run-b474127179e63e": {
      "at": "2026-12-26T15:37:57Z",
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "1-land",
        "b474127179e63e"
      ],
      "kind": "run-recorded"
    },
    "land-run-cc8547744b3606": {
      "at": "2026-12-26T15:37:57Z",
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "1-land",
        "cc8547744b3606"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-048002ebc61d05": {
      "at": "2026-12-25T23:23:30Z",
      "causalOrder": [
        "2026-12-25T23:23:30Z",
        "0-launch",
        "048002ebc61d05"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-4c13439d6dd870": {
      "at": "2026-12-25T16:08:49Z",
      "causalOrder": [
        "2026-12-25T16:08:49Z",
        "0-launch",
        "4c13439d6dd870"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-90e98e91621159": {
      "at": "2026-12-24T02:23:50Z",
      "causalOrder": [
        "2026-12-24T02:23:50Z",
        "0-launch",
        "90e98e91621159"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-bb6c125edb02bd": {
      "at": "2026-12-23T22:38:20Z",
      "causalOrder": [
        "2026-12-23T22:38:20Z",
        "0-launch",
        "bb6c125edb02bd"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-048002ebc61d05": {
      "at": "2026-12-25T23:23:30Z",
      "causalOrder": [
        "2026-12-25T23:23:30Z",
        "0-launch",
        "048002ebc61d05"
      ],
      "kind": "run-recorded"
    },
    "launch-run-4c13439d6dd870": {
      "at": "2026-12-25T16:08:49Z",
      "causalOrder": [
        "2026-12-25T16:08:49Z",
        "0-launch",
        "4c13439d6dd870"
      ],
      "kind": "run-recorded"
    },
    "launch-run-90e98e91621159": {
      "at": "2026-12-24T02:23:50Z",
      "causalOrder": [
        "2026-12-24T02:23:50Z",
        "0-launch",
        "90e98e91621159"
      ],
      "kind": "run-recorded"
    },
    "launch-run-bb6c125edb02bd": {
      "at": "2026-12-23T22:38:20Z",
      "causalOrder": [
        "2026-12-23T22:38:20Z",
        "0-launch",
        "bb6c125edb02bd"
      ],
      "kind": "run-recorded"
    },
    "review-notes-proof-03-stateful-io-review-11b130408c7a": {
      "at": "2026-12-25T16:34:06Z",
      "causalOrder": [
        "2026-12-25T16:34:06Z",
        "review-notes-proof-03-stateful-io-review-11b130408c7a"
      ],
      "kind": "annotation"
    },
    "review-notes-proof-03-stateful-io-review-5725b93d3f72": {
      "at": "2026-12-25T17:55:46Z",
      "causalOrder": [
        "2026-12-25T17:55:46Z",
        "review-notes-proof-03-stateful-io-review-5725b93d3f72"
      ],
      "kind": "annotation"
    },
    "review-notes-proof-03-stateful-io-review-5b8bd9417db7": {
      "at": "2026-12-25T19:07:44Z",
      "causalOrder": [
        "2026-12-25T19:07:44Z",
        "review-notes-proof-03-stateful-io-review-5b8bd9417db7"
      ],
      "kind": "annotation"
    },
    "review-notes-proof-03-stateful-io-review-accc9919dc08": {
      "at": "2026-12-25T17:15:31Z",
      "causalOrder": [
        "2026-12-25T17:15:31Z",
        "review-notes-proof-03-stateful-io-review-accc9919dc08"
      ],
      "kind": "annotation"
    },
    "review-notes-proof-03-stateful-io-review-b28a3435b896": {
      "at": "2026-12-25T20:00:17Z",
      "causalOrder": [
        "2026-12-25T20:00:17Z",
        "review-notes-proof-03-stateful-io-review-b28a3435b896"
      ],
      "kind": "annotation"
    },
    "setup-ann-5f507ca469eaf66f": {
      "at": "2026-12-24T02:23:16Z",
      "causalOrder": [
        "2026-12-24T02:23:16Z",
        "setup-ann-5f507ca469eaf66f"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "proof-03-stateful-io",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-23T22:33:31Z",
      "changes": [],
      "eventId": "ev-df611af0f74edcfe",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Settings confirmed by the user on 2026-12-23: two streams side by side, early setup, the user's own texts"
    },
    {
      "actor": "proof-03-stateful-io-setup",
      "affected": [
        "annotations.setupRecord"
      ],
      "at": "2026-12-24T02:23:16Z",
      "causalOrder": [
        "2026-12-24T02:23:16Z",
        "setup-ann-5f507ca469eaf66f"
      ],
      "changes": [],
      "eventId": "setup-ann-5f507ca469eaf66f",
      "eventRef": "5f507ca469eaf66fb13dbee6ddf3ec3c005bda671e144f73b3a932ecce90f2e7",
      "kind": "setup-handoff",
      "newDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "newRevision": 1,
      "priorDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "priorRevision": 1,
      "reason": "Attached setup record annotation from llm-dlc/loops/proof-03-stateful-io-setup.md"
    },
    {
      "actor": "proof-03-stateful-io-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-25T16:34:06Z",
      "causalOrder": [
        "2026-12-25T16:34:06Z",
        "review-notes-proof-03-stateful-io-review-11b130408c7a"
      ],
      "changes": [],
      "eventId": "review-notes-proof-03-stateful-io-review-11b130408c7a",
      "eventRef": "proof-03-stateful-io-review",
      "kind": "review-notes",
      "newDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "newRevision": 1,
      "priorDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "priorRevision": 1,
      "reason": "Recorded pre-landing review & fixer notes from proof-03-stateful-io-review"
    },
    {
      "actor": "proof-03-stateful-io-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-25T17:15:31Z",
      "causalOrder": [
        "2026-12-25T17:15:31Z",
        "review-notes-proof-03-stateful-io-review-accc9919dc08"
      ],
      "changes": [],
      "eventId": "review-notes-proof-03-stateful-io-review-accc9919dc08",
      "eventRef": "proof-03-stateful-io-review",
      "kind": "review-notes",
      "newDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "newRevision": 1,
      "priorDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "priorRevision": 1,
      "reason": "Recorded pre-landing review & fixer notes from proof-03-stateful-io-review"
    },
    {
      "actor": "proof-03-stateful-io-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-25T17:55:46Z",
      "causalOrder": [
        "2026-12-25T17:55:46Z",
        "review-notes-proof-03-stateful-io-review-5725b93d3f72"
      ],
      "changes": [],
      "eventId": "review-notes-proof-03-stateful-io-review-5725b93d3f72",
      "eventRef": "proof-03-stateful-io-review",
      "kind": "review-notes",
      "newDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "newRevision": 1,
      "priorDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "priorRevision": 1,
      "reason": "Recorded pre-landing review & fixer notes from proof-03-stateful-io-review"
    },
    {
      "actor": "proof-03-stateful-io-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-25T19:07:44Z",
      "causalOrder": [
        "2026-12-25T19:07:44Z",
        "review-notes-proof-03-stateful-io-review-5b8bd9417db7"
      ],
      "changes": [],
      "eventId": "review-notes-proof-03-stateful-io-review-5b8bd9417db7",
      "eventRef": "proof-03-stateful-io-review",
      "kind": "review-notes",
      "newDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "newRevision": 1,
      "priorDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "priorRevision": 1,
      "reason": "Recorded pre-landing review & fixer notes from proof-03-stateful-io-review"
    },
    {
      "actor": "proof-03-stateful-io-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-25T20:00:17Z",
      "causalOrder": [
        "2026-12-25T20:00:17Z",
        "review-notes-proof-03-stateful-io-review-b28a3435b896"
      ],
      "changes": [],
      "eventId": "review-notes-proof-03-stateful-io-review-b28a3435b896",
      "eventRef": "proof-03-stateful-io-review",
      "kind": "review-notes",
      "newDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "newRevision": 1,
      "priorDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "priorRevision": 1,
      "reason": "Recorded pre-landing review & fixer notes from proof-03-stateful-io-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-26T15:37:57Z",
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "land-res-b474127179e63e"
      ],
      "changes": [],
      "eventId": "land-res-b474127179e63e",
      "eventRef": "land-res-b474127179e63e",
      "kind": "result-recorded",
      "newDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "newRevision": 1,
      "priorDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "priorRevision": 1,
      "reason": "Landed proof-03-stateful-io at a9502fa5cfe72169edaa4bdd3bcceb716e726f99"
    }
  ],
  "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-26T15:37:57Z",
        "land-res-b474127179e63e"
      ],
      "consumedRevision": [
        "2026-12-26T15:37:57Z",
        "land-res-b474127179e63e"
      ],
      "publicationState": [
        "2026-12-26T15:37:57Z",
        "land-res-b474127179e63e"
      ],
      "resultRevision": [
        "2026-12-26T15:37:57Z",
        "land-res-b474127179e63e"
      ],
      "status": [
        "2026-12-26T15:37:57Z",
        "land-res-b474127179e63e"
      ],
      "summary": [
        "2026-12-26T15:37:57Z",
        "land-res-b474127179e63e"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
    "consumedRevision": 1,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "a9502fa5cfe72169edaa4bdd3bcceb716e726f99",
    "scope": null,
    "status": "completed",
    "summary": "Domain run proof-03-stateful-io landed at a9502fa5cfe72169edaa4bdd3bcceb716e726f99."
  },
  "runs": [
    {
      "at": "2026-12-23T22:38:20Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "tvrtkolpvywmmusuyrpznvrywtuvoror",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-23T22:38:20Z",
        "0-launch",
        "bb6c125edb02bd"
      ],
      "client": "agy",
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "effort": "high",
      "eventId": "launch-run-bb6c125edb02bd",
      "model": "gemini-4-neon",
      "phase": "setup",
      "runId": "proof-03-stateful-io-setup",
      "session": "057268f4-7677-4f97-b174-33ce7a01df80",
      "startedAt": "2026-12-23T22:38:20Z",
      "status": "running",
      "workspace": "stream-3"
    },
    {
      "at": "2026-12-24T02:23:16Z",
      "attempt": 3,
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-24T02:23:16Z",
        "1-land",
        "8738a780025366"
      ],
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "endedAt": "2026-12-24T02:22:36Z",
      "eventId": "land-run-8738a780025366",
      "landedRevision": "0248f17af32e47ba2916c034cb1174345ac34eca",
      "phase": "setup",
      "runId": "proof-03-stateful-io-setup",
      "status": "established",
      "usage": {
        "source": "single-proof-03-stateful-io-setup/turns.jsonl",
        "unknownTurns": 0,
        "usd": 6.0187
      }
    },
    {
      "at": "2026-12-24T02:23:50Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "nvumpwqqoqwsptrmxolvonrrquqrwtkt",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-24T02:23:50Z",
        "0-launch",
        "90e98e91621159"
      ],
      "client": "claude",
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "effort": "max",
      "eventId": "launch-run-90e98e91621159",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "runId": "proof-03-stateful-io",
      "session": "25d88f00-6f35-47d4-b509-99811b8a4ca5",
      "startedAt": "2026-12-24T02:23:50Z",
      "status": "running",
      "workspace": "stream-3"
    },
    {
      "at": "2026-12-25T16:08:49Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "wmwtlnzurlzplwwozotrmvuntyunxwkl",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-25T16:08:49Z",
        "0-launch",
        "4c13439d6dd870"
      ],
      "client": "codex",
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "effort": "max",
      "eventId": "launch-run-4c13439d6dd870",
      "model": "gpt-6.3-astra",
      "phase": "review",
      "runId": "proof-03-stateful-io-review",
      "session": "f6435dc2-55f8-49e8-8bc5-2530c232d64c",
      "startedAt": "2026-12-25T16:08:49Z",
      "status": "running",
      "workspace": "stream-3"
    },
    {
      "at": "2026-12-26T15:37:57Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "ktsrnpusrrurwlrknoxrymzoltrkwzpz",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "1-land",
        "cc8547744b3606"
      ],
      "client": "claude",
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "effort": "max",
      "endedAt": "2026-12-26T00:29:01Z",
      "eventId": "land-run-cc8547744b3606",
      "landedRevision": "a9502fa5cfe72169edaa4bdd3bcceb716e726f99",
      "model": "claude-opus-5-6",
      "phase": "final",
      "runId": "proof-03-stateful-io-final",
      "session": "25d88f00-6f35-47d4-b509-99811b8a4ca5",
      "startedAt": "2026-12-25T23:23:30Z",
      "status": "established",
      "usage": {
        "source": "single-proof-03-stateful-io-final/turns.jsonl",
        "unknownTurns": 0,
        "usd": 26.6235
      },
      "workspace": "stream-3"
    },
    {
      "at": "2026-12-26T15:37:57Z",
      "attempt": 2,
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "1-land",
        "b474127179e63e"
      ],
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "endedAt": "2026-12-25T15:33:11Z",
      "eventId": "land-run-b474127179e63e",
      "landedRevision": "a9502fa5cfe72169edaa4bdd3bcceb716e726f99",
      "phase": "domain",
      "runId": "proof-03-stateful-io",
      "status": "established",
      "usage": {
        "source": "single-proof-03-stateful-io/turns.jsonl",
        "unknownTurns": 1,
        "usd": 17.4409
      }
    },
    {
      "at": "2026-12-26T15:37:57Z",
      "attempt": 4,
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "1-land",
        "322736ec2bb39e"
      ],
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "endedAt": "2026-12-25T20:05:49Z",
      "eventId": "land-run-322736ec2bb39e",
      "landedRevision": "a9502fa5cfe72169edaa4bdd3bcceb716e726f99",
      "phase": "review",
      "runId": "proof-03-stateful-io-review",
      "status": "established",
      "usage": {
        "source": "single-proof-03-stateful-io-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 258.7193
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
      "at": "2026-12-23T22:38:20Z",
      "attempt": 1,
      "baseRevision": "tvrtkolpvywmmusuyrpznvrywtuvoror",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T22:38:20Z",
        "0-launch",
        "bb6c125edb02bd"
      ],
      "client": "agy",
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "effort": "high",
      "eventId": "launch-bind-bb6c125edb02bd",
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
        "session": "057268f4-7677-4f97-b174-33ce7a01df80"
      },
      "revision": 1,
      "run": "proof-03-stateful-io-setup",
      "selectionRule": "new",
      "state": "running",
      "workspace": "stream-3"
    },
    {
      "at": "2026-12-24T02:23:16Z",
      "attempt": 3,
      "causalOrder": [
        "2026-12-24T02:23:16Z",
        "1-land",
        "8738a780025366"
      ],
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "eventId": "land-bind-8738a780025366",
      "landedRevision": "0248f17af32e47ba2916c034cb1174345ac34eca",
      "phase": "setup",
      "revision": 1,
      "run": "proof-03-stateful-io-setup",
      "state": "completed"
    },
    {
      "at": "2026-12-24T02:23:50Z",
      "attempt": 1,
      "baseRevision": "nvumpwqqoqwsptrmxolvonrrquqrwtkt",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-24T02:23:50Z",
        "0-launch",
        "90e98e91621159"
      ],
      "client": "claude",
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "effort": "max",
      "eventId": "launch-bind-90e98e91621159",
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
        "session": "25d88f00-6f35-47d4-b509-99811b8a4ca5"
      },
      "revision": 1,
      "run": "proof-03-stateful-io",
      "selectionRule": "new",
      "state": "running",
      "workspace": "stream-3"
    },
    {
      "at": "2026-12-26T15:37:57Z",
      "attempt": 2,
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "1-land",
        "b474127179e63e"
      ],
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "eventId": "land-bind-b474127179e63e",
      "landedRevision": "a9502fa5cfe72169edaa4bdd3bcceb716e726f99",
      "phase": "domain",
      "revision": 1,
      "run": "proof-03-stateful-io",
      "state": "completed"
    },
    {
      "at": "2026-12-25T16:08:49Z",
      "attempt": 1,
      "baseRevision": "wmwtlnzurlzplwwozotrmvuntyunxwkl",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-25T16:08:49Z",
        "0-launch",
        "4c13439d6dd870"
      ],
      "client": "codex",
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "effort": "max",
      "eventId": "launch-bind-4c13439d6dd870",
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
      "model": "gpt-6.3-astra",
      "phase": "review",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "codex",
        "session": "f6435dc2-55f8-49e8-8bc5-2530c232d64c"
      },
      "revision": 1,
      "run": "proof-03-stateful-io-review",
      "selectionRule": "previous",
      "state": "running",
      "workspace": "stream-3"
    },
    {
      "at": "2026-12-26T15:37:57Z",
      "attempt": 4,
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "1-land",
        "322736ec2bb39e"
      ],
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "eventId": "land-bind-322736ec2bb39e",
      "landedRevision": "a9502fa5cfe72169edaa4bdd3bcceb716e726f99",
      "phase": "review",
      "revision": 1,
      "run": "proof-03-stateful-io-review",
      "state": "completed"
    },
    {
      "at": "2026-12-26T15:37:57Z",
      "attempt": 1,
      "baseRevision": "ktsrnpusrrurwlrknoxrymzoltrkwzpz",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-26T15:37:57Z",
        "1-land",
        "cc8547744b3606"
      ],
      "client": "claude",
      "definitionSha256": "c300bfc361f8665cd3cfbe34e667f9705015a944b369cd17d28d21690f1198f0",
      "effort": "max",
      "eventId": "land-bind-cc8547744b3606",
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
      "landedRevision": "a9502fa5cfe72169edaa4bdd3bcceb716e726f99",
      "model": "claude-opus-5-6",
      "phase": "final",
      "resolvedSession": {
        "availableOnHost": true,
        "client": "claude",
        "session": "25d88f00-6f35-47d4-b509-99811b8a4ca5"
      },
      "revision": 1,
      "run": "proof-03-stateful-io-final",
      "selectionRule": "fixed",
      "state": "completed",
      "workspace": "stream-3"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
