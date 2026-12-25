---
format: durable-brief/v1
briefId: proof-04-unicode-parsing
revision: 4
definitionSha256: ed4fa9bdf4d188821a843bca6852c0d515e1c7b0b20ba43cd878f1307a182cc4
predecessor: 844bf4e282e3a906ceaeec8a9ab1464a101dab27c8abb39a41b1135d480930a4
recordKind: runnable
---

# Preserve meaning through text transformations

A parser can reach EOF at the right time and still return the wrong character. A configuration loader can accept a file and silently drop a key. Give a reviewer a way to check the exact decoded value, structure and unaffected context, even when different representations look identical on screen.

## Why this matters

Text is the boundary between Java services, configuration, files and generated code. A single reliable way to reason about character units, escaping and field boundaries would make checks across these systems considerably more useful. Use the original public APIs and retain independent expectations that can expose two components making the same mistake.

Start with **T1** for a precise prefix rule. Try to carry it into **T2** where a split is hidden inside the decoder. **T3–T4** test structure and names. **T5–T7** ask whether a local edit or escape changes the surrounding document.

## What to build across cycles

1. Represent the expected value without calling the method under test. Track byte offsets, UTF-16 units, scalar values and grammar tokens separately. Give malformed-input behavior its own explicit domain. Render failing cases in exact units as well as readable text.
2. Separate content, structural validity and termination into different predicates. Challenge a successful round trip with independently authored inputs, a second parser or a deliberately corrupted token. Check for trailing content and side effects on neighbors.
3. Find the first repeated gap in string operations, symbolic indexing, decoder state, callback machinery or parser startup. Improve its strict treatment and carry the change into another project. Keep bounded grammar exploration and general symbolic claims distinct. A proof on an extracted helper needs an independently verified connection to the deployed parser.

## Example claim set for the cut through an emoji

These are predictions for T1. Register each obligation separately. A successful point check cannot settle a universal claim.

| ID | Caller or property | Parent prediction | Landing prediction |
|---|---|---|---|
| T1.1 | `a😀b`, limit 2 in UTF-16 units | `0061 D83D` plus suffix | `0061` plus suffix |
| T1.2 | Same input, limit 3 | `a😀` plus suffix | `a😀` plus suffix |
| T1.3 | Same input, limit 4 | Original, no suffix | Original, no suffix |
| T1.4 | Every valid bounded word retains the maximal whole-scalar prefix, with the suffix exactly when needed | Refute with T1.1 | Seek a proof for each input representation |

## Seven PRs to work from

These are proposed claims. The links point to prior work preserved at [`8a5cece7c471`](https://github.com/pilifs/in-the-loop/tree/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a). The original claims keep their own domains and outcomes. Use each challenge to test whether the claim could fail.

### T1 · Truncate without splitting a supplementary character

[Spring Framework #37435](https://github.com/spring-projects/spring-framework/pull/37435) · [`bcb4fbf31ca1`](https://github.com/spring-projects/spring-framework/commit/bcb4fbf31ca15f88697da1281894281ba4d6324d) → [`35584e498e24`](https://github.com/spring-projects/spring-framework/commit/35584e498e249986fbdc50bf16e3bfa88d2f97e2) · [Example 478](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/478-spring-utf16-prefix/README.md)

Example 478 records a lone high surrogate on the parent for `a😀b` at limit 2. The correction retained the earlier complete prefix and the truncation suffix.

**Proposed claim.** For every word of up to four scalars from {a, é, U+10000, U+1F600, U+10FFFF}, test positive UTF-16 budgets through one beyond the length. For String and StringBuilder, require the longest whole-scalar prefix fitting the budget and exactly `" (truncated)..."` iff the original exceeds it. Check input contents unchanged.

**Challenge.** Use budgets 2, 3 and 4 on the seed. Reject both splitting a pair and dropping a pair that fits exactly. A strict UTF-8 encoder can check well-formedness independently, but it cannot prove that the correct prefix was retained.

### T2 · Recover a split UTF-32 scalar exactly

[Jackson Core #1716](https://github.com/FasterXML/jackson-core/pull/1716) · [`2a0ea7beeb9e`](https://github.com/FasterXML/jackson-core/commit/2a0ea7beeb9eb0a16f04c14e07b5d0804c64433d) → [`15591d013c44`](https://github.com/FasterXML/jackson-core/commit/15591d013c44ef3b2a84bb639df396149a5917f5) · [Example 555](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/555-jackson-utf32-refill/README.md)

Example 555 saw 10 of 14 exact parent results and 14 of 14 on the landing. Keep the recorded Jackson BOM reconstruction visible.

**Proposed claim.** Parse fixed UTF-32BE and UTF-32LE byte arrays. Vary ordered pairs from {U+10000, U+10001, U+1F600, U+10FFFF}, ASCII prefix lengths 3,994–4,002 and 0–2 leading JSON spaces. Require the independently calculated UTF-16 units, matching array close and no trailing token. Preserve the full public parser test even if a smaller decoder proof is possible.

**Challenge.** Repeat with BMP letters Q and R and an equivalent UTF-8 document. U+10000 must retain its low surrogate even when a normalized value equals zero. A decoder that drops one unit and still reaches EOF must fail.

### T3 · Empty fields occupy a real column

[Commons CSV #412](https://github.com/apache/commons-csv/pull/412) · [`2abebaa74eb4`](https://github.com/apache/commons-csv/commit/2abebaa74eb413ece7a56d86f826bc690ee26df9) → [`5770cc07e351`](https://github.com/apache/commons-csv/commit/5770cc07e351cc124d34a6049c59e9aea8885675) · [Example 557](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/557-csv-mongodb-field-boundary/README.md)

Example 557 observed a disagreement between the MongoDB CSV printer and parser when the first field was empty.

**Proposed claim.** Under `MONGODB_CSV`, print then parse all two-row, two-column matrices over five distinct values — empty, `a`, a comma, a double quote, and `a` followed by a double quote and comma. Require two rows, two columns per row and exact ordered field contents. Compare to the input matrix.

**Challenge.** Read independently constructed records with an empty first field. Include an ordinary ASCII table. A parser dropping the empty column and a printer silently losing one quote must both be detectable. Keep standalone parser and paired round-trip results separate.

### T4 · Different map keys must remain different legal names

[Jackson XML #895](https://github.com/FasterXML/jackson-dataformat-xml/pull/895) · [`f560daa9ecb7`](https://github.com/FasterXML/jackson-dataformat-xml/commit/f560daa9ecb75c50de084c5a57559f84134554b3) → [`c3584c7120d6`](https://github.com/FasterXML/jackson-dataformat-xml/commit/c3584c7120d6a11e3d417a081d8600be47103fe9) · [Example 567](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/567-jackson-base64-xml-name/README.md)

Example 567 observed a failure at the boundary between U+03FF and U+0400 on the parent. The historical build used dated companion artifacts. Preserve that deployment separately from any released set.

**Proposed claim.** With the always-on Base64 name processor, generate pairs of distinct keys starting with U+03FF, U+0400, U+0800, 中 or 😀 and suffixes empty, `a` or `0`. Assign distinct values. Require two valid distinct local names through JDK StAX, then recover the exact original map with a fresh mapper.

**Challenge.** Require the independent ASCII anchor `abc → YWJj`. Reproduce the adjacent pair `z78` and `_0IA`. Vary insertion order. A reader and writer sharing the same lossy substitution must still fail the map comparison.

### T5 · Edit one literal and leave the rest alone

[JavaParser #5176](https://github.com/javaparser/javaparser/pull/5176) · [`a322c502cfac`](https://github.com/javaparser/javaparser/commit/a322c502cfac7d97495fc3f41c6b74a06924267f) → [`c9c78dd4c965`](https://github.com/javaparser/javaparser/commit/c9c78dd4c965646dd97bbf3108ff1faefa1ae198) · [Example 560](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/560-javaparser-literal-edit/README.md)

Example 560 recorded that the AST changed while the original lexical output still printed the old value.

**Proposed claim.** Call `StringLiteralExpr.setString` on one marked string literal. Generate logical values of length 0–3 over {a, double quote, backslash, LF, tab}. Lexically print and independently reparse. Require the target value, unchanged sibling literal and byte-identical surrounding source including the neighboring comment.

**Challenge.** Start with unusually spaced source and an adjacent comment containing the old value. A no-op setter must preserve the seed bytes. Use the JDK compiler’s parse-only tree reader for an independent check of literal values. Equivalent legal escapes may differ inside the edited token.

### T6 · An escaped comment marker can start a key

[Spring Boot #52207](https://github.com/spring-projects/spring-boot/pull/52207) · [`6c0b7df312e0`](https://github.com/spring-projects/spring-boot/commit/6c0b7df312e0fb1eaeecab9967e676726ce29057) → [`42b182259cc6`](https://github.com/spring-projects/spring-boot/commit/42b182259cc6d4f9ed67bb2f387fed7e6b2c4979) · [Example 592](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/592-boot-properties-literal-keys/README.md)

Example 592 compared literal properties with the JDK reader on identical ASCII bytes.

**Proposed claim.** Use a single document with one target line and one sentinel. Vary the first marker # or !, 0–3 preceding backslashes, 0–2 leading spaces, separators equals, colon or space, and LF or CRLF. Compare the complete literal key/value set from `PropertiesPropertySourceLoader` to `java.util.Properties`. Keep interpolation, relaxed binding, duplicate keys and document separators outside the claim.

**Challenge.** With zero backslashes the marker starts a comment. With one it starts a literal key. Include an unescaped comment carrying a conflicting value and confirm the sentinel survives. Check exact decoded keys, including retained backslashes.

### T7 · A named JSON group must retain its scope

[Spring Boot #52522](https://github.com/spring-projects/spring-boot/pull/52522) · [`0b8c2a7ef227`](https://github.com/spring-projects/spring-boot/commit/0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7) → [`430fa2b6891a`](https://github.com/spring-projects/spring-boot/commit/430fa2b6891a6bbb82a92fed1f2e1c01fe709571) · [Example 627](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/627-boot-json-named-pairs/README.md)

Example 627 recorded invalid JSON on the parent for a named member using pairs. A nested `version` and an empty object were useful independent challenges.

**Proposed claim.** For `JsonWriter` with root `version = 1`, generate ordered maps with 0–3 distinct keys chosen from version, a, a quote, a backslash and 😀. Use distinct simple values. Require exactly one named `pairs` object with the expected members, preserving root version, including when the nested version is 2.

**Challenge.** Use an independent parser that rejects duplicate keys and trailing tokens. The unnamed, noncolliding variant should flatten its entries. Reject output that silently drops an empty named object or moves a child into the parent scope.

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

Make one reusable representation or checker improvement carry across two different text consumers. Prefer a case where successful parsing, a matching length or a round trip alone would give the wrong impression. Leave the reader able to identify the exact unit, field or token at which meaning changed and the narrowest remaining limitation.

Keep `llm-dlc/loops/proof-04-unicode-parsing-results.md` usable at each cycle boundary. Lead with the strongest new answer, its limits and one command to inspect the evidence. Track every case by ID and side, including unattempted cases. Record claim, controls, baseline and new checker fingerprints, jobs, outcome, costs, regressions and the next step. Name the PRs that benefited from the same change and explain how.

This is an open direction within the admitted run limits. A cycle advances it through a new capability, a stronger qualified conclusion, a decisive counterexample or a measured reduction in the cost of the same proof. Preserve earlier working cases and restore any lost coverage. The watcher controls continuation. End each cycle with the most valuable next experiment.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "proof-04-unicode-parsing",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "844bf4e282e3a906ceaeec8a9ab1464a101dab27c8abb39a41b1135d480930a4",
    "queueName": "proof-04-unicode-parsing",
    "revision": 4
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
      "first": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the quick tests and saved replays once over the whole series.** When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base}`. Fix a failure these commits caused, or note it when the fix is uncertain. Don't add `--slow`. The user decides when the slower tests run, after the landing. Say in your report that they haven't run. Then read `python3 lib/tools/replay.py review --from {base}`. It lists replays that differ, answers that were accepted as right with their reasons, and removed tests. Check each reason.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
      "firstInline": true,
      "inlineContinue": "",
      "inlineFirst": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the quick tests and saved replays once over the whole series.** When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base}`. Fix a failure these commits caused, or note it when the fix is uncertain. Don't add `--slow`. The user decides when the slower tests run, after the landing. Say in your report that they haven't run. Then read `python3 lib/tools/replay.py review --from {base}`. It lists replays that differ, answers that were accepted as right with their reasons, and removed tests. Check each reason.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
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
            "reviewClient": "agy"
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
      "effort": "amended",
      "ending": "front matter",
      "first": "review override",
      "handover": "kind product",
      "handoverCompactAt": "kind product",
      "holdAfter": "review override",
      "kind": "front matter",
      "memory": "review override",
      "model": "amended",
      "prompt": "review override",
      "proofMode": "front matter",
      "review": "amended",
      "reviewClient": "amended",
      "reviewCompactAt": "kind product",
      "reviewContinue": "built-in",
      "reviewCycles": "front matter",
      "reviewEffort": "amended",
      "reviewFirst": "amended",
      "reviewHandover": "kind product",
      "reviewSession": "kind product",
      "session": "amended",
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
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "450k",
        "model": "claude-fable-5-2",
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
        "client": "agy",
        "compactAt": "450k",
        "cycles": "1",
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "model": "gemini-4-neon",
        "raw": {
          "client": "agy",
          "effort": "xhigh",
          "model": "gemini-4-neon"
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

- **Brief ID:** `proof-04-unicode-parsing` · **Revision:** `4` · **Record kind:** `runnable`
- **Definition SHA-256:** `ed4fa9bdf4d188821a843bca6852c0d515e1c7b0b20ba43cd878f1307a182cc4` · **Predecessor:** `844bf4e282e3a906ceaeec8a9ab1464a101dab27c8abb39a41b1135d480930a4`

### Runs and Results

**Status:** `open` · **Publication:** `pending-publication`

Not yet executed.

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | deferred | new | phase-start | `new` | — |
| domain | deferred | previous | phase-start | `previous` | — |
| review | deferred | previous | phase-start | `previous` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-23T22:34:53Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Settings confirmed by the user on 2026-12-23: two streams side by side, early setup, the user's own texts |
| 2026-12-24T02:24:40Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | identity.lineage.kind, runtimeRules.phases.domain.session.bindingPoint, runtimeRules.phases.domain.session.rule, runtimeRules.phases.domain.… | Continues the Opus session of proof-03-stateful-io, as the user planned for this stream |
| 2026-12-24T20:53:48Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | prompts.review.first, prompts.review.firstInline, prompts.review.inlineFirst, settings.origins.reviewFirst | The user decides when the slower tests run (2026-12-24), so the reviewer runs the quick ones. |
| 2026-12-25T18:32:15Z | 3 → 4 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | runtimeRules.phases.domain.session.bindingPoint, runtimeRules.phases.domain.session.rule, runtimeRules.phases.domain.session.value, runtimeR… | The user, 2026-12-25: the waiting proof briefs run their domain on Fable 5.2 xhigh in a new session, not in the Opus session of the brief be… |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [],
  "appliedEvents": {
    "ev-01be91d535e9b795": {
      "at": "2026-12-24T02:24:40Z",
      "kind": "settings-change"
    },
    "ev-49eaad60eb80e1fa": {
      "at": "2026-12-25T18:32:15Z",
      "kind": "settings-change"
    },
    "ev-e2ebb3733a57fe6f": {
      "at": "2026-12-23T22:34:53Z",
      "kind": "created"
    },
    "ev-fe4e73b130d2c4ab": {
      "at": "2026-12-24T20:53:48Z",
      "kind": "settings-change"
    }
  },
  "briefId": "proof-04-unicode-parsing",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-23T22:34:53Z",
      "changes": [],
      "eventId": "ev-e2ebb3733a57fe6f",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "d23e9bcb437aa32b358066b3b17f18fd1d86fa02844e3d2cbb549f3915e0ec99",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Settings confirmed by the user on 2026-12-23: two streams side by side, early setup, the user's own texts"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "identity.lineage.kind",
        "runtimeRules.phases.domain.session.bindingPoint",
        "runtimeRules.phases.domain.session.rule",
        "runtimeRules.phases.domain.session.value",
        "settings.origins.session",
        "settings.phases.domain.session"
      ],
      "at": "2026-12-24T02:24:40Z",
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        },
        {
          "after": "admission",
          "before": "phase-start",
          "field": "runtimeRules.phases.domain.session.bindingPoint"
        },
        {
          "after": "fixed",
          "before": "previous",
          "field": "runtimeRules.phases.domain.session.rule"
        },
        {
          "after": "25d88f00-6f35-47d4-b509-99811b8a4ca5",
          "before": "previous",
          "field": "runtimeRules.phases.domain.session.value"
        },
        {
          "after": "amended",
          "before": "review override",
          "field": "settings.origins.session"
        },
        {
          "after": "25d88f00-6f35-47d4-b509-99811b8a4ca5",
          "before": "previous",
          "field": "settings.phases.domain.session"
        }
      ],
      "eventId": "ev-01be91d535e9b795",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "8bc71b3ce5898f9ca5c571066a54e03c8e7cc90aad83b6e2ae5963a8d29afcd8",
      "newRevision": 2,
      "priorDefinitionSha256": "d23e9bcb437aa32b358066b3b17f18fd1d86fa02844e3d2cbb549f3915e0ec99",
      "priorRevision": 1,
      "reason": "Continues the Opus session of proof-03-stateful-io, as the user planned for this stream"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "prompts.review.first",
        "prompts.review.firstInline",
        "prompts.review.inlineFirst",
        "settings.origins.reviewFirst"
      ],
      "at": "2026-12-24T20:53:48Z",
      "changes": [
        {
          "after": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the quick tests and saved replays once over the whole series.** When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base}`. Fix a failure these commits caused, or note it when the fix is uncertain. Don't add `--slow`. The user decides when the slower tests run, after the landing. Say in your report that they haven't run. Then read `python3 lib/tools/replay.py review --from {base}`. It lists replays that differ, answers that were accepted as right with their reasons, and removed tests. Check each reason.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "before": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the slower tests and all replays once.** The commits were tested only with the quick tests. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --slow`. Fix a failure these commits caused, or note it when the fix is uncertain. Then read `python3 lib/tools/replay.py review --from {base}`. It lists replays that differ, answers that were accepted as right with their reasons, and removed tests. Check each reason.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "field": "prompts.review.first"
        },
        {
          "after": true,
          "before": false,
          "field": "prompts.review.firstInline"
        },
        {
          "after": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the quick tests and saved replays once over the whole series.** When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base}`. Fix a failure these commits caused, or note it when the fix is uncertain. Don't add `--slow`. The user decides when the slower tests run, after the landing. Say in your report that they haven't run. Then read `python3 lib/tools/replay.py review --from {base}`. It lists replays that differ, answers that were accepted as right with their reasons, and removed tests. Check each reason.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "before": "",
          "field": "prompts.review.inlineFirst"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewFirst"
        }
      ],
      "eventId": "ev-fe4e73b130d2c4ab",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "844bf4e282e3a906ceaeec8a9ab1464a101dab27c8abb39a41b1135d480930a4",
      "newRevision": 3,
      "priorDefinitionSha256": "8bc71b3ce5898f9ca5c571066a54e03c8e7cc90aad83b6e2ae5963a8d29afcd8",
      "priorRevision": 2,
      "reason": "The user decides when the slower tests run (2026-12-24), so the reviewer runs the quick ones."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "runtimeRules.phases.domain.session.bindingPoint",
        "runtimeRules.phases.domain.session.rule",
        "runtimeRules.phases.domain.session.value",
        "runtimeRules.phases.review.session.scope.reviewClient",
        "settings.origins.effort",
        "settings.origins.model",
        "settings.origins.review",
        "settings.origins.reviewClient",
        "settings.origins.reviewEffort",
        "settings.phases.domain.effort",
        "settings.phases.domain.model",
        "settings.phases.domain.session",
        "settings.phases.review.client",
        "settings.phases.review.effort",
        "settings.phases.review.model",
        "settings.phases.review.raw.client",
        "settings.phases.review.raw.effort",
        "settings.phases.review.raw.model"
      ],
      "at": "2026-12-25T18:32:15Z",
      "changes": [
        {
          "after": "phase-start",
          "before": "admission",
          "field": "runtimeRules.phases.domain.session.bindingPoint"
        },
        {
          "after": "new",
          "before": "fixed",
          "field": "runtimeRules.phases.domain.session.rule"
        },
        {
          "after": "new",
          "before": "25d88f00-6f35-47d4-b509-99811b8a4ca5",
          "field": "runtimeRules.phases.domain.session.value"
        },
        {
          "after": "agy",
          "before": "codex",
          "field": "runtimeRules.phases.review.session.scope.reviewClient"
        },
        {
          "after": "amended",
          "before": "review override",
          "field": "settings.origins.effort"
        },
        {
          "after": "amended",
          "before": "review override",
          "field": "settings.origins.model"
        },
        {
          "after": "amended",
          "before": "review override",
          "field": "settings.origins.review"
        },
        {
          "after": "amended",
          "before": "review override",
          "field": "settings.origins.reviewClient"
        },
        {
          "after": "amended",
          "before": "review override",
          "field": "settings.origins.reviewEffort"
        },
        {
          "after": "xhigh",
          "before": "max",
          "field": "settings.phases.domain.effort"
        },
        {
          "after": "claude-fable-5-2",
          "before": "claude-opus-5-6",
          "field": "settings.phases.domain.model"
        },
        {
          "after": "new",
          "before": "25d88f00-6f35-47d4-b509-99811b8a4ca5",
          "field": "settings.phases.domain.session"
        },
        {
          "after": "agy",
          "before": "codex",
          "field": "settings.phases.review.client"
        },
        {
          "after": "xhigh",
          "before": "max",
          "field": "settings.phases.review.effort"
        },
        {
          "after": "gemini-4-neon",
          "before": "gpt-6.3-astra",
          "field": "settings.phases.review.model"
        },
        {
          "after": "agy",
          "before": "codex",
          "field": "settings.phases.review.raw.client"
        },
        {
          "after": "xhigh",
          "before": "max",
          "field": "settings.phases.review.raw.effort"
        },
        {
          "after": "gemini-4-neon",
          "before": "gpt-6.3-astra",
          "field": "settings.phases.review.raw.model"
        }
      ],
      "eventId": "ev-49eaad60eb80e1fa",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "ed4fa9bdf4d188821a843bca6852c0d515e1c7b0b20ba43cd878f1307a182cc4",
      "newRevision": 4,
      "priorDefinitionSha256": "844bf4e282e3a906ceaeec8a9ab1464a101dab27c8abb39a41b1135d480930a4",
      "priorRevision": 3,
      "reason": "The user, 2026-12-25: the waiting proof briefs run their domain on Fable 5.2 xhigh in a new session, not in the Opus session of the brief before, and their review on Gemini 4 Neon xhigh"
    }
  ],
  "definitionSha256": "ed4fa9bdf4d188821a843bca6852c0d515e1c7b0b20ba43cd878f1307a182cc4",
  "results": {
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": null,
    "consumedRevision": null,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": null,
    "scope": null,
    "status": "open",
    "summary": "Not yet executed."
  },
  "runs": [],
  "runtimeBindings": [
    {
      "bindingPoint": "admission",
      "phase": "generate",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "bindingPoint": "phase-start",
      "client": "agy",
      "effort": "high",
      "model": "gemini-4-neon",
      "phase": "setup",
      "requestedSession": "new",
      "selectionRule": "new",
      "state": "deferred"
    },
    {
      "bindingPoint": "phase-start",
      "client": "claude",
      "effort": "max",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "requestedSession": "previous",
      "selectionRule": "previous",
      "state": "deferred"
    },
    {
      "bindingPoint": "phase-start",
      "client": "codex",
      "effort": "max",
      "model": "gpt-6.3-astra",
      "phase": "review",
      "requestedSession": "previous",
      "selectionRule": "previous",
      "state": "deferred"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
