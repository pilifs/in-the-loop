---
format: durable-brief/v1
briefId: proof-02-collections
revision: 4
definitionSha256: 9b300c192fc76386ebbaa63e569ac0285451cb0fd0cd7e0b6146b3fa6622497f
predecessor: 028e560b92e0a028385e6299568048e824167540d39a2574c047f7739a51eca9
recordKind: runnable
---

# Follow an object past the operation that changed it

A mapping function throws. The map reports size zero. The caller retries and discovers that the key is somehow still present. Give a reviewer the shortest history that exposes the inconsistency, or a proof that the registered histories cannot create it. Let the same checker reason about a caller holding a view, entry or reference acquired before the update.

## Why this matters

Enterprise Java relies on collection wrappers, callbacks and caches that keep several representations of one fact. A method can return the expected value and still invoke a fallback twice, mutate a backing list before rejecting an insert, or replace an object another component owns. Checking these obligations makes real service code accessible to the verifier.

Start with **C2** and **C4**. They expose the same failure pattern in unrelated implementations. **C1** isolates callback demand, **C3** adds a second view, and **C5–C7** test whether the approach carries to identity, deserialization and maintained state.

## What to build across cycles

1. Express a history as setup, operation, observations through retained references and one discriminating follow-up. Snapshot logical values as well as reference identities. Keep the actual callback, dispatch path, exception and subsequent operations inside the checked boundary whenever supported.
2. Build an independent expected state from a small sequence of pairs or edges. Record calls in order with arguments, returns and the thrown object. Never use the target collection or its own equality implementation as the sole oracle.
3. Improve the first common barrier to strict reasoning. Investigate startup, allocation, alias propagation, exceptional exits or callback dispatch as the evidence suggests. Test each change against another implementation and a history in which a legitimate side effect must remain visible. Seek a small reusable harness for observing the next call.

## Example claim set for the failed update

These are predictions for C2. Register each obligation separately. A successful point check cannot settle a universal claim.

| ID | Caller or property | Parent prediction | Landing prediction |
|---|---|---|---|
| C2.1 | Throw a marker while creating absent key 4 | Same marker, size 0, membership true | Same marker, size 0, membership false |
| C2.2 | Retry the recorded absent-key update after C2.1 | NullPointerException | Return 6 and retain only 4 → 6 |
| C2.3 | Start instead with 4 → 9 and increment | 10 and zero factory calls | 10 and zero factory calls |
| C2.4 | No absent-key creation failure in the stated bounded domain changes logical membership | Refute with C2.1 | Seek a bounded proof |

## Seven PRs to work from

These are proposed claims. The links point to prior work preserved at [`8a5cece7c471`](https://github.com/pilifs/in-the-loop/tree/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a). The original claims keep their own domains and outcomes. See the [prior scorecard and retry criteria](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/llm-dlc/loops/proof-backlog-stages-2-3-results.md) for earlier checker results. Use each challenge to test whether the claim could fail.

### C1 · An integer result can hide a needless fallback

[Commons Collections #704](https://github.com/apache/commons-collections/pull/704) · [`b219ccbe7b95`](https://github.com/apache/commons-collections/commit/b219ccbe7b95250abd3ba3143edf340b7fad1943) → [`6171ecbb1dc8`](https://github.com/apache/commons-collections/commit/6171ecbb1dc89f3e2d3bae659b6364995fbc6027) · [S02 registration](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/verification/experiments/proof-backlog-stages-2-3/quantified/S02/registration.json)

S02 reached `TreeMap` construction during `MapUtils` initialization. Upstream corrected a conversion through `byteValue()`. Preserve actual initialization and the original recorded caller.

**Proposed claim.** For a fresh empty or singleton `HashMap<String,Integer>` and independent arbitrary int values `v` and `f`, require `getIntValue(map,"k",fn)` to return v with no callback when present and f with the sole callback argument `"k"` when absent. Require no map mutation. Keep null mappings and coercions outside this claim.

**Challenge.** Use 1,000 to detect narrowing and 127 for both v and f to detect eager execution that a return-only test would miss. A callback that appends twice must fail even when the value is correct.

### C2 · An exception must leave a usable map

[Eclipse Collections #1786](https://github.com/eclipse-collections/eclipse-collections/pull/1786) · [`3b3c55a47406`](https://github.com/eclipse-collections/eclipse-collections/commit/3b3c55a47406ca11ece6c077b96c9564f73dfc53) → [`4af700cda608`](https://github.com/eclipse-collections/eclipse-collections/commit/4af700cda608e6817d7d17ab340b91442278cf14) · [Example 538](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/538-map-callback-atomicity/README.md)

Example 538 observed a ghost key on the parent. The factory threw, size was zero and iteration was empty, yet membership was true and the retry failed.

**Proposed claim.** On `UnifiedMap` and its hashing-strategy variant, vary 0–3 existing distinct integer keys, a missing target and a factory throwing a fresh marker. Require the same exception object, unchanged contents, agreement among lookup, size and iteration, then a successful absent-key retry. Grade a throwing updater under `updateValueWith` separately.

**Challenge.** Force unequal keys to share a hash. Preserve the unrelated key and its value. A present-key update should bypass the absent factory. An implementation that restores size alone must fail.

### C3 · Rejecting an insert must preserve both views

[Commons Collections #688](https://github.com/apache/commons-collections/pull/688) · [`dad2ff61e516`](https://github.com/apache/commons-collections/commit/dad2ff61e516a601da8179708959263e38af8d68) → [`ca83f8699e10`](https://github.com/apache/commons-collections/commit/ca83f8699e10403be6987b92fb1a877743df8262) · [Example 539](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/539-indexed-collection-rejection/README.md)

Example 539 shows that a unique index can reject a duplicate after the caller-owned list already changed. Both versions threw the expected exception.

**Proposed claim.** Wrap a fresh list in a unique `IndexedCollection` with decimal-key transformation. Generate short lists with unique numeric keys from 0–3 and distinct spellings with leading zeros. On a colliding add, check exception class, original list order, wrapper iteration and lookup. Reindex and add a distinct key.

**Challenge.** Use `"01"` followed by `"1"`, then `"2"`. Track transformer calls independently. Compare with an allowed distinct insert and a deliberately inconsistent list/index pair. Avoid assuming a general rollback contract for arbitrary user callbacks.

### C4 · An unsuccessful computation cannot reserve a spelling

[Spring Framework #37351](https://github.com/spring-projects/spring-framework/pull/37351) · [`06c597ed6fa8`](https://github.com/spring-projects/spring-framework/commit/06c597ed6fa8bdde6b8155a9587a9250936dd402) → [`1b4955e49f06`](https://github.com/spring-projects/spring-framework/commit/1b4955e49f06a791a1b5f3f7333ab631cab5a293) · [Example 483](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/483-spring-case-map-retry/README.md)

Example 483 records a case-insensitive map with no visible entries but positive membership after a failed computation.

**Proposed claim.** For `LinkedCaseInsensitiveMap` at a fixed locale, permute insert, retry and remove spellings over `Key`, `KEY` and `kEy`. On an initially absent key, distinguish a null result from a thrown marker. Require no new mapping. A successful retry must receive and store its own spelling, be visible through all three spellings and disappear on removal.

**Challenge.** Start separately with a real null-valued mapping. A second null result should preserve its original spelling. Check the exception by identity. A cleanup that indiscriminately removes pre-existing entries must fail.

### C5 · Materializing entries must separate their identities

[Agrona #202](https://github.com/aeron-io/agrona/pull/202) · [`45d863479102`](https://github.com/aeron-io/agrona/commit/45d86347910231d66e5f7270d3b03053a1f80b23) → [`13a9083e32f8`](https://github.com/aeron-io/agrona/commit/13a9083e32f886c652041a536d13980a1ff982e0) · [Example 448](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/448-agrona-entry-arrays/README.md)

Example 448 records cursor reuse on the parent. The landing preserved distinct entries but a separate hash-based lookup challenge failed. Retain both outcomes.

**Proposed claim.** For each of the four recorded map types, both `toArray` forms and 0–3 entries, require the pair multiset after traversal to equal a snapshot taken before traversal. Distinct mappings must occupy distinct entry objects. Exercise a supplied typed destination and verify its type and documented trailing null.

**Challenge.** Contrast allocation avoidance on and off. Reproduce keys 1, 2, 3 with values 10, 20, 30. Separately compare entry equality, hash codes and set lookup against JDK immutable entries. A correct array cannot settle that second question.

### C6 · Updating a bean must reach the object the caller kept

[Jackson Databind #6473](https://github.com/FasterXML/jackson-databind/pull/6473) · [`66ade1767434`](https://github.com/FasterXML/jackson-databind/commit/66ade176743438d3b8247348465aa31eb95e24f7) → [`949188f567b6`](https://github.com/FasterXML/jackson-databind/commit/949188f567b60b88851f4898eeb9bc82d098cfbe) · [Example 566](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/566-jackson-enum-map-update/README.md)

Example 566 observed an in-place update to an existing EnumMap value. The original deployment used dated dependencies. Keep any released-companion comparison separate.

**Proposed claim.** Build a bean with distinct enum values A and C. Hold references to the bean, map and both value objects. For count updates from {−1, 0, 1, MAX} to A, check returned bean identity, A identity, new count, preserved omitted data and an unchanged C. Repeat with a different initial C. Read back through the retained reference and serialized form.

**Challenge.** A replacement object with identical fields fools a serialization-only check. Compare with a fresh deserialization where construction is expected. Register map-container identity as a separate new hypothesis whose contract needs justification.

### C7 · A listener must maintain the same answer as a fresh traversal

[JGraphT #1379](https://github.com/jgrapht/jgrapht/pull/1379) · [`fabfabe6f279`](https://github.com/jgrapht/jgrapht/commit/fabfabe6f279c0dd61b417a543d33d94fd039249) → [`955e5cfb9b22`](https://github.com/jgrapht/jgrapht/commit/955e5cfb9b22d7ac2ef956849523d22041baf730) · [Example 545](https://github.com/pilifs/in-the-loop/blob/8a5cece7c47139167f3aa6d66c7e98f6dcf52a5a/examples/545-jgrapht-connectivity-listener/README.md)

Example 545 exercised graph edits before the first complete query and after a partial query. The parent could throw before giving a component.

**Proposed claim.** On simple graphs with three vertices, register a `ConnectivityInspector` listener. Generate valid histories with up to four edge edits or queries. Vary cold, single-component and fully populated caches. Compare every observed component to independent breadth-first search on the recorded edges, using weak connectivity for directed graphs.

**Challenge.** Reverse an edge’s direction, join two components after querying only one, and remove a bridge in a separate exploration. Preserve undirected and directed results separately. A stale listener must be caught even when a later full recomputation would repair the cache.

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

Make a caller’s next observation part of ordinary verification. Seek evidence that the same implementation handles a failed update in two libraries, then a live reference or a derived view. Keep value, identity, callback trace and exceptional post-state individually inspectable. A new witness that invalidates a plausible collection invariant is valuable.

Keep `llm-dlc/loops/proof-02-collections-results.md` usable at each cycle boundary. Lead with the strongest new answer, its limits and one command to inspect the evidence. Track every case by ID and side, including unattempted cases. Record claim, controls, baseline and new checker fingerprints, jobs, outcome, costs, regressions and the next step. Name the PRs that benefited from the same change and explain how.

This is an open direction within the admitted run limits. A cycle advances it through a new capability, a stronger qualified conclusion, a decisive counterexample or a measured reduction in the cost of the same proof. Preserve earlier working cases and restore any lost coverage. The watcher controls continuation. End each cycle with the most valuable next experiment.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "proof-02-collections",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "028e560b92e0a028385e6299568048e824167540d39a2574c047f7739a51eca9",
    "queueName": "proof-02-collections",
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
      "workspace": "stream-2"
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

- **Brief ID:** `proof-02-collections` · **Revision:** `4` · **Record kind:** `runnable`
- **Definition SHA-256:** `9b300c192fc76386ebbaa63e569ac0285451cb0fd0cd7e0b6146b3fa6622497f` · **Predecessor:** `028e560b92e0a028385e6299568048e824167540d39a2574c047f7739a51eca9`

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
| 2026-12-23T22:33:06Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Settings confirmed by the user on 2026-12-23: two streams side by side, early setup, the user's own texts |
| 2026-12-24T02:40:14Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | identity.lineage.kind, runtimeRules.phases.domain.session.bindingPoint, runtimeRules.phases.domain.session.rule, runtimeRules.phases.domain.… | Continues the Opus session of proof-01-arithmetic, as the user planned for this stream |
| 2026-12-24T20:36:12Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | prompts.review.first, prompts.review.firstInline, prompts.review.inlineFirst, settings.origins.reviewFirst | The user decides when the slower tests run (2026-12-24), so the reviewer runs the quick ones. |
| 2026-12-25T18:29:17Z | 3 → 4 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | runtimeRules.phases.domain.session.bindingPoint, runtimeRules.phases.domain.session.rule, runtimeRules.phases.domain.session.value, runtimeR… | The user, 2026-12-25: the waiting proof briefs run their domain on Fable 5.2 xhigh in a new session, not in the Opus session of the brief be… |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [],
  "appliedEvents": {
    "ev-1b9e9a3b79c22fd2": {
      "at": "2026-12-24T20:36:12Z",
      "kind": "settings-change"
    },
    "ev-26355da35a9a010c": {
      "at": "2026-12-23T22:33:06Z",
      "kind": "created"
    },
    "ev-4f48a82683793b7b": {
      "at": "2026-12-24T02:40:14Z",
      "kind": "settings-change"
    },
    "ev-67501c89825c7b72": {
      "at": "2026-12-25T18:29:17Z",
      "kind": "settings-change"
    }
  },
  "briefId": "proof-02-collections",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-23T22:33:06Z",
      "changes": [],
      "eventId": "ev-26355da35a9a010c",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "b3e10963472dc93e0ad52008947cdb6eb56ddaa1d85c15ff5c9f5f118d33b65d",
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
      "at": "2026-12-24T02:40:14Z",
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
          "after": "fe8142b2-3469-476f-8353-9df28d8b8125",
          "before": "previous",
          "field": "runtimeRules.phases.domain.session.value"
        },
        {
          "after": "amended",
          "before": "review override",
          "field": "settings.origins.session"
        },
        {
          "after": "fe8142b2-3469-476f-8353-9df28d8b8125",
          "before": "previous",
          "field": "settings.phases.domain.session"
        }
      ],
      "eventId": "ev-4f48a82683793b7b",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "d60e1d71e922600f4dd9f7997f28bab9fd2e9537c0ef8843cf5458fe9cb6b0a2",
      "newRevision": 2,
      "priorDefinitionSha256": "b3e10963472dc93e0ad52008947cdb6eb56ddaa1d85c15ff5c9f5f118d33b65d",
      "priorRevision": 1,
      "reason": "Continues the Opus session of proof-01-arithmetic, as the user planned for this stream"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "prompts.review.first",
        "prompts.review.firstInline",
        "prompts.review.inlineFirst",
        "settings.origins.reviewFirst"
      ],
      "at": "2026-12-24T20:36:12Z",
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
      "eventId": "ev-1b9e9a3b79c22fd2",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "028e560b92e0a028385e6299568048e824167540d39a2574c047f7739a51eca9",
      "newRevision": 3,
      "priorDefinitionSha256": "d60e1d71e922600f4dd9f7997f28bab9fd2e9537c0ef8843cf5458fe9cb6b0a2",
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
      "at": "2026-12-25T18:29:17Z",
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
          "before": "fe8142b2-3469-476f-8353-9df28d8b8125",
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
          "before": "fe8142b2-3469-476f-8353-9df28d8b8125",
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
      "eventId": "ev-67501c89825c7b72",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "9b300c192fc76386ebbaa63e569ac0285451cb0fd0cd7e0b6146b3fa6622497f",
      "newRevision": 4,
      "priorDefinitionSha256": "028e560b92e0a028385e6299568048e824167540d39a2574c047f7739a51eca9",
      "priorRevision": 3,
      "reason": "The user, 2026-12-25: the waiting proof briefs run their domain on Fable 5.2 xhigh in a new session, not in the Opus session of the brief before, and their review on Gemini 4 Neon xhigh"
    }
  ],
  "definitionSha256": "9b300c192fc76386ebbaa63e569ac0285451cb0fd0cd7e0b6146b3fa6622497f",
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
