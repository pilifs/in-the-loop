---
format: durable-brief/v1
briefId: registered-schedule-checks
revision: 5
definitionSha256: 4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28
predecessor: c8bddce89b90377fcba8656a0ceda4ecf5328b3089418b901746e3c470a267b8
recordKind: runnable
---

# Close two strict JDK gaps and transfer the XXH32 relation to a live checksum view

Give proof authors reusable support for work they currently repeat in case directories. Start in `lib/`. Demonstrate each change on a recorded failure or a measured cost, then use a second case or an independent control that could show the change is wrong. The evidence baseline is [develop at `700fee8a4912`][base], 15 December 2026.

Items 1 and 2 of this brief's first revision, Boolean predicates with direct JVM replay and shared Lean word lemmas, moved to [`boolean-predicates-and-word-lemmas`][split], which runs first. Items 3 and 4, portable finite word diagrams and JVM schedule checks through the ordinary PR worker, moved to [`finite-words-and-schedule-checks`][split2]. Reuse what they land and leave their work items to them. This brief keeps items 5 and 6 under their original numbers.

## Work order

| Priority | Product change | First evidence of success |
|---|---|---|
| 5 | Exact JDK calls in the Rust checker | Commons CLI advances through the real append target and both lz4 releases through the factory lookup |
| 6 | A checked adapter for a live checksum view | One receiver relation explains the high bits preserved or lost across five archives |

Treat these as separately verifiable changes. While jobs are pending, advance independent work. Bound the work to the named operations and fixtures. Record the next unsupported operation if a complete proof still needs a broader model.

Read `docs/architecture.md` and the library’s [proof output and ownership rules][libdocs]. Check the starting revision and reuse later fixes. In particular [Brief 20][b20] already advanced the initializer, charset, atomic array and JDK 8 models. The accepted [proof backlog stages 2–3][backlog] own the unchanged Jackson #1698 and example 341 replays and their own quantified cases. Keep those baselines independent and use new assessment identities for this work.

## 5. Close two recurring strict JDK gaps

### Preserve text written through an interface

All six [Commons CLI #443 checks][cli] stopped at `Appendable.append(CharSequence)` in `HelpFormatter.appendWrappedText`, parent line 515 and fix line 517. The [caller][cliCaller] supplies a `PrintWriter` over a `StringWriter` and later inspects the text. Identify the actual receiver at the stopped call, including any bridge. Use exact dispatch and the existing [builder][strings] and [buffer][buffer] models where applicable. Preserve returned identity, aliases, null handling, exceptions and the order of visible writes. A custom throwing implementation must execute correctly or remain unsupported. The process output premise cannot discard the supplied writer’s effects.

Run a successor of [the scoped harness][cliRun] unchanged in scope and bounds. If the next stop is `split("\\R")`, handle only the required qualified case and test CRLF, adjacent breaks and trailing empties. Retain all six padding values 3–8. The original predicate returns `F F T F F F` on the parent and `T T T F F F` on the fix. Seek a replayed violation, a verified positive at 5 and a replayed false control at 5 on **each** side. The old formula is wrong at 6–8 on the fix. Keep the corrected column claim separate. Preserve the unscoped stream and observable `checkError()` refusals. A scoped result stays scoped.

### Resolve the cold factory on the pinned classpath

[VF-118][lookupgap] records repeated strict stops at `ClassLoader.loadClass(String)` in lz4-java 1.7.1 and 1.8.0. [The transition experiment][premise] checked 262,144 histories per release under six explicit premises. Its [case implementation][factory] describes the operations needed. Reproduce the first stop with the job’s current checker. The historical [baseline driver][stripearm] selects an older binary.

Use [`named_class_for_loader`][classpath], [the runtime’s existing loader identity][runtime] and [reflection metadata][reflection] for an exact application loader, concrete binary names and accessible public static reference fields. Preserve provider order, class identity and aliases. Loading and looking up a field must leave the target uninitialized. Reading it initializes the declaring class and propagates any failure. Handle missing, inherited, hidden or inaccessible members accurately or refuse the unsupported shape. Extend [proof dependency tracking][closure] so a changed dynamic target or reordered JAR invalidates reuse.

Test a shadowing JAR, wrong loader, absent field, failing initializer and the reversed factory self-check. Bind the four selected JavaSafe classes against the real JVM on each release. Require progress through lookup and static read in a focused test and report the next operation on the original entry. Keep the randomized 32- and 64-bit self-checks. A warm receiver or an assumed successful self-test cannot close the cold claim.

## 6. Transfer the XXH32 relation to a live checksum view

[Brief 12c][scope] explicitly leaves `asChecksum()` outside its relation. On Codec 1.14 the [transition check][stripe] took 4.5 CPU seconds against 33.9 for the baseline, with separate kernel and binding costs. Reuse the checked stream operations for the view. [Brief 12b][checksum] already supplies an oracle. Joining the [matrix][matrix] to the [registered archives][regstripe] by JAR SHA-256 gives five matching archives. Filter `sides.*.views` to the safe factory. All **140** stream snapshots match the scalar, while **42** view reads lose the high nibble. Each release and the PR base loses seven of fourteen per loader. The mask-only revision and head lose none.

Add a reusable view check to `lib/python/` and connect it to the [Lean application binder][binding]. Reuse the [receiver relation][relation] and unsigned-widening lemma. Bind the actual wrapper class and backing object. Check exact 28-bit versus 32-bit masking, non-mutating reads, single-byte and slice updates, and resets in both directions. Freeze on releases 1.7.1 and 1.8.0. Transfer unchanged to base, mask-only and head. Requalify initialization per archive or state the narrower starting premise.

With seed zero and first byte `00` the old view reads `0f65b03e` for stream `cf65b03e`. Byte `07` gives `002e0d32` on both. Reject stale wrapper bytes, signed widening, a detached copy and a reset routed to the wrong receiver. Report mathematical, bytecode and finite evidence separately. This view result leaves default block-format compatibility, fastest-provider selection and native implementations outside its scope.

## Verification and delivery

Reopen the linked registrations, pins, toolchains and readiness receipts before use. The [CLI harness][cliRun] and [checksum matrix][matrix] identify the prepared inputs. Request missing material through `/run-setup`. Use ordinary changed-test and cost checks, including the cheapest failing and passing controls per change. Submit heavy runs and proof-tier checks through `jobs/pipeline.py`, grouping like jobs in a manifest. Keep old results, frozen recipes and sealed evaluations immutable. Use fresh jobs for changed claims or bindings.

## Other opportunities considered

Keep these independent of the two deliverables.

- **Shared review audit.** The original [Core][core], [Web][web], [Boot][boot], [Batch][batch] and [Data][data] submissions cover 50 comparisons and 216 finite histories. Each campaign repeated evidence checks. A read-only sweep could reuse `review_preparation`, `project_review.finite` and `project_assessment.live_summary`. Use Boot B06.5 and Data D10.5 to distinguish a mixed return/throw pair from an already refuted prediction.
- **Verifier builds.** In [December receipts through this snapshot][dec], 17 of 46 `jvmcontract.built` builds repeated a previous `libTree` after excluding only `tests/costs.json` from recursive Git tree listings. Their build steps totaled 4,045 wall seconds. [Cache reuse][cache] needs independent build provenance before claiming savings.

## Stopping point

Return a results page with one row per work item, linked to the implementation, registered inputs, test or job receipts, strongest conclusion, cost and first remaining blocker. Include before/after timings under matched conditions, how much case code the author still needs and which second consumer worked without changes. Update `lib/README.md`, `docs/architecture.md` and `llm-dlc/project-proof.md` where their contracts change, with minimal usage examples. Verify JSON and Markdown through normal review preparation and readback. Distinguish prepared from published.

Stop once every work item has its comparison or a reproducible first blocker with the next experiment named. Never relax a guard, add trust, treat a job exit as proof or increase a bound to meet a target. Resolve faulty controls before crediting the affected route.

[base]: https://github.com/pilifs/in-the-loop/tree/700fee8a491240afe8bd20cc9a92f72f14fe7ca8
[dec]: https://github.com/pilifs/in-the-loop/tree/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/results/2026/12
[cache]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/jobs/workloads/verification.py
[stripe]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/proof-follow-ups-3-results.md#baseline-checker-and-transitions-matched
[core]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/spring-01-core-results.md
[web]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/spring-02-web-results.md
[boot]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/spring-03-boot-results.md
[batch]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/spring-04-batch-results.md
[data]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/spring-05-data-results.md
[libdocs]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/README.md#proof-output
[b20]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/20-strict-native-pr-verifier-expansion-results.md
[binding]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/python/lean_application.py
[cli]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/jvmcontract-20/commons-cli.json
[cliCaller]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/apache/commons-cli/443/340b50c30ef3774403518e4210c17bbf61572635-b263d66d990f30200ed9e647f7f227d9db784330/public/caller/PublicCaller.java
[strings]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/bmc/strings.rs
[buffer]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/bmc/string_buffer.rs
[cliRun]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/jvmcontract-20/cli.py
[lookupgap]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/findings.md#L351-L355
[premise]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/proof-follow-ups-3-results.md#L75-L106
[factory]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/proof-follow-ups/warm_premise.py
[stripearm]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/proof-follow-ups/stripe_arm.py
[classpath]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/classpath.rs
[runtime]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/bmc/runtime.rs
[reflection]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/bmc/reflection.rs
[closure]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/closure.rs
[scope]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/proof-follow-ups-3-results.md#L169-L177
[checksum]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/proof-follow-ups-2-results.md#public-checksum-view
[matrix]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/compatibility/matrix.json
[regstripe]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/proof-follow-ups/registration.json
[relation]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/proof-follow-ups/stripe_relation.py
[backlog]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/briefs/accepted/proof-backlog-stages-2-3.md
[split]: boolean-predicates-and-word-lemmas.md
[split2]: finite-words-and-schedule-checks.md

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "registered-schedule-checks",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "c8bddce89b90377fcba8656a0ceda4ecf5328b3089418b901746e3c470a267b8",
    "queueName": "registered-schedule-checks",
    "revision": 5
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.",
      "continueInline": false,
      "first": "Review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief"
      ],
      "templateName": "aspirational-product",
      "templatePath": "llm-dlc/loops/domain-prompt-aspirational-product.md",
      "templateSha256": "e86aca12b336281e47a37c5adc9fa11758e36fc5bc0355e029b6fd7eebad8229"
    },
    "review": {
      "continue": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "continueInline": true,
      "first": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
      "firstInline": true,
      "inlineContinue": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "inlineFirst": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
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
      "templateSha256": "7d2dcd7dd95cfb1a2a5a0dab10166f47a69c9dc9f57877e30c408030c8327e89"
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
          "rule": "previous",
          "scope": {
            "client": "agy",
            "kind": "product"
          },
          "value": "previous"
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
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "client": "claude"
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
      "kindsSha256": "39ca8228eef0c035765a8bf0cbab31a9c49c43f735e9635f28d9e6bbed2b9bda"
    },
    "execution": {
      "aimsToUnblock": [],
      "cycles": "0",
      "earlySetup": "no",
      "ending": "bounded",
      "holdAfter": "no",
      "kind": "product",
      "memory": "20G",
      "placement": {
        "other": "boot-v01-v10-organic",
        "position": "before"
      },
      "workspace": "foundation-domain-streams"
    },
    "launchArgs": {},
    "origins": {
      "aimsToUnblock": "built-in",
      "client": "review override",
      "continue": "built-in",
      "cycles": "built-in",
      "earlySetup": "built-in",
      "effort": "review override",
      "first": "built-in",
      "generate": "front matter",
      "generateClient": "built-in",
      "generateCompactAt": "built-in",
      "generateEffort": "built-in",
      "generateKind": "built-in",
      "generateSession": "built-in",
      "generatedBrief": "built-in",
      "handover": "kind product",
      "handoverCompactAt": "kind product",
      "holdAfter": "built-in",
      "kind": "front matter",
      "memory": "built-in",
      "model": "review override",
      "prompt": "kind product",
      "proofMode": "front matter",
      "review": "review override",
      "reviewClient": "review override",
      "reviewCompactAt": "kind product",
      "reviewContinue": "amended",
      "reviewCycles": "review override",
      "reviewEffort": "review override",
      "reviewFirst": "amended",
      "reviewHandover": "kind product",
      "reviewSession": "kind product",
      "session": "front matter",
      "setup": "front matter",
      "setupClient": "built-in",
      "setupContinue": "built-in",
      "setupEffort": "kind product",
      "setupFirst": "built-in",
      "workspace": "built-in"
    },
    "phases": {
      "domain": {
        "client": "agy",
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "450k",
        "model": "gemini-4-carbon",
        "prompt": "aspirational-product",
        "proofMode": "single-parent",
        "session": "previous"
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
        "cycles": "2",
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "model": "gpt-6.3-astra",
        "raw": {
          "client": "codex",
          "effort": "xhigh",
          "model": "gpt-6.3-astra"
        },
        "session": "previous"
      },
      "setup": {
        "client": "claude",
        "effort": "high",
        "enabled": false,
        "model": "none"
      }
    },
    "requestedEnvelope": {
      "cycles": 0,
      "memory": "20G",
      "reviewCycles": 2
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

- **Brief ID:** `registered-schedule-checks` · **Revision:** `5` · **Record kind:** `runnable`
- **Definition SHA-256:** `4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28` · **Predecessor:** `c8bddce89b90377fcba8656a0ceda4ecf5328b3089418b901746e3c470a267b8`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `ffd49ce96f60cbb01980d66251c085f89b114f5a`

Domain run registered-schedule-checks landed at ffd49ce96f60cbb01980d66251c085f89b114f5a.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | agy / gemini-4-carbon (xhigh) | `9a057f35-c19` | $48.72 | `ffd49ce96f60` |
| review | 1 | original | established | codex / gpt-6.3-astra (xhigh) | `c88146a7-11c` | $28.85 | `ffd49ce96f60` |
| final | 1 | original | established | agy / gemini-4-carbon (xhigh) | `9a057f35-c19` | $2.74 | `ffd49ce96f60` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | previous | phase-start | `9a057f35-c194-4906-bc67-6470f826665b` | — |
| review | completed | previous | phase-start | `c88146a7-11cb-481d-bd5b-2c9ac27d2cd5` | — |
| final | completed | fixed | phase-start | `9a057f35-c194-4906-bc67-6470f826665b` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-15T09:12:02Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | The user chose Carbon for the domain work and Astra 6.3 xhigh for two review cycles, placed before the organic Boot brief. |
| 2026-12-20T22:22:52Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | body, identity.lineage.kind | Items 1-2 moved to boolean-predicates-and-word-lemmas, which runs first; this brief keeps items 3-6 under their original numbers. Settings a… |
| 2026-12-21T04:40:53Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | body | Items 3-4 moved to finite-words-and-schedule-checks (items 1-2 earlier to boolean-predicates-and-word-lemmas); this brief keeps items 5-6 un… |
| 2026-12-21T22:51:35Z | 3 → 4 | settings-change | Claude Code session 7d663278-cddd-41c6-8982-a4bd1f388931 | body | The root ARCHITECTURE.md was split up on 2026-12-21. Point both mentions at the design principles. |
| 2026-12-21T23:18:32Z | 4 → 5 | settings-change | Claude Code session 7d663278-cddd-41c6-8982-a4bd1f388931 | prompts.review.continue, prompts.review.continueInline, prompts.review.first, prompts.review.firstInline, prompts.review.inlineContinue, pro… | Use the current reviewer instructions, which run the indirect tests once before a landing. |
| 2026-12-22T17:48:34Z | 5 → 5 | review-notes | registered-schedule-checks-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from registered-schedule-checks-review |
| 2026-12-22T18:29:56Z | 5 → 5 | result-recorded | brief_queue.py | result-recorded | Landed registered-schedule-checks at ffd49ce96f60cbb01980d66251c085f89b114f5a |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-22T17:48:34Z",
      "causalOrder": [
        "2026-12-22T17:48:34Z",
        "review-notes-registered-schedule-checks-review-d9d6c6e50a07"
      ],
      "eventId": "review-notes-registered-schedule-checks-review-d9d6c6e50a07",
      "kind": "review-notes",
      "reviewRun": "registered-schedule-checks-review",
      "sha256": "d9d6c6e50a0755c5730490a363385bc434c3711f7091b171da370aca4e9727ec",
      "text": "## Review & Fixer Notes\n\nReviewed `a8da209ce379..181a42ba6088` against frozen revision 5. The [results page](../../llm-dlc/loops/registered-schedule-checks-results.md) describes the original prepared jobs. The fixes below came after collection. No new proof or deployment jobs were submitted.\n\n### Fixes applied\n\n- `mqvorqrlznur` / `2af8db8eaec3` preserved character capacity when a StringBuffer switches to UTF-16. A wide append at length 256 previously made a 512-character buffer unreadable. The JVM comparison in `lib/tests/appendable_and_linebreaks.rs` passed, including interface dispatch to a throwing receiver and symbolic slice endpoints.\n- `yxzxrwtuwxpw` / `6efa099d91c2` checked the checksum member, concrete wrapper and final live receiver, each read, per-loader matrix histories and additional archive masks. A machine refusal now leaves the affected side open. Other Lean applications no longer import this adapter. All five checksum tests and 21 Lean review tests passed. The release test now compares both releases on the pinned JVM with the bytecode interpreter and runs at tool tier. Inventory estimate, tagging and lint passed.\n- `urxvzquxkswn` / `d089aa32920a` fixed a false proof when a broken provider shadows a valid class. The strict checker now refuses unreadable or misnamed classes. The `cold_factory_lookup` tool suite passed with both JVM linkage controls, genuine misses and cache invalidation. Cost lint passed.\n- `tsmwzxspvpyt` / `a8cc6fd4e6ee` tightened checker exit, proof completeness, non-vacuity and JVM replay checks in the Priority 5 drivers. Stand-in responses reconstructed from 22 saved cold-factory fact sets passed. Altered responses and eight bad CLI controls were rejected. The direct selector found no dedicated driver suites.\n- `yrmuysrkwryt` / `cb22de1ea1d4` corrected the staged reuse example, CLI timings, scope, baseline digest and evidence labels. All 197 direct tests passed and `doc_links.py --changed` found no broken links or prompt errors. Checked six collector receipts, all 30 CLI stops, four output controls and four frozen artifact digests. The script inventory JSON matched its generator.\n\nThe single `python3 lib/tools/test_costs.py run --changed --from a8da209ce379 --indirect` run passed cleanly. Receipt `9772ce4a994144a4a30158e0b93ce748` covers 281 targets, 4,478 executed tests and 19 skips. No retries were needed.\n\n### Notes / follow-ups\n\n- Both staged reviews reopened with 71 checked declarations and two qualified application sides each. Their Markdown matched byte for byte. The five wrapper identities and matrix totals still match the saved evidence. In `verification/projects/lz4/lz4-java/181/*/assessments/checksum-view-pr-181/plan.json` both sides select the mask claim. The separate delegation-preservation question has no side and remains open. A formal verdict on it needs its own registered binding and a fresh collection.\n- `jobs/lean.py` and `llm-dlc/tools/project_lean.py` include `lean_application.py` in the work digest but omit the separately imported `lib/python/checksum_view.py` and `warm_premise.py`. Consider versioning those inputs together for future changes while retaining readback of existing jobs. The current binder change also changed the tracked digest.\n- Under `verification/experiments/registered-schedule-checks/`, the CLI harness still stops at the initial line separator or, in the companions, `Collections.unmodifiableCollection`. The original cold factory entry still stops at `Random.<init>` on both releases. The warm checksum relation retains the six premises in `verification/experiments/proof-follow-ups/warm_premise.py`. Fresh jobs are needed to claim end-to-end results for the revised code. Admission and landing remain with the watcher."
    }
  ],
  "appliedEvents": {
    "ev-1616460c40f19bc1": {
      "at": "2026-12-21T04:40:53Z",
      "kind": "settings-change"
    },
    "ev-4ae32dfb28f09dd3": {
      "at": "2026-12-21T23:18:32Z",
      "kind": "settings-change"
    },
    "ev-619ca329a589b346": {
      "at": "2026-12-15T09:12:02Z",
      "kind": "created"
    },
    "ev-c5dea1207abfb72c": {
      "at": "2026-12-21T22:51:35Z",
      "kind": "settings-change"
    },
    "ev-fcfc79ef152cd34a": {
      "at": "2026-12-20T22:22:52Z",
      "kind": "settings-change"
    },
    "land-bind-534c18c15b6fe0": {
      "at": "2026-12-22T18:29:56Z",
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "1-land",
        "534c18c15b6fe0"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-5fcc9219254c87": {
      "at": "2026-12-22T18:29:56Z",
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "1-land",
        "5fcc9219254c87"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-803e378d74efcd": {
      "at": "2026-12-22T18:29:56Z",
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "1-land",
        "803e378d74efcd"
      ],
      "kind": "runtime-binding"
    },
    "land-res-5fcc9219254c87": {
      "at": "2026-12-22T18:29:56Z",
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "land-res-5fcc9219254c87"
      ],
      "kind": "result-recorded"
    },
    "land-run-534c18c15b6fe0": {
      "at": "2026-12-22T18:29:56Z",
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "1-land",
        "534c18c15b6fe0"
      ],
      "kind": "run-recorded"
    },
    "land-run-5fcc9219254c87": {
      "at": "2026-12-22T18:29:56Z",
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "1-land",
        "5fcc9219254c87"
      ],
      "kind": "run-recorded"
    },
    "land-run-803e378d74efcd": {
      "at": "2026-12-22T18:29:56Z",
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "1-land",
        "803e378d74efcd"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-324368f55c3fe7": {
      "at": "2026-12-22T17:56:33Z",
      "causalOrder": [
        "2026-12-22T17:56:33Z",
        "0-launch",
        "324368f55c3fe7"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-43f1b1fa9084b4": {
      "at": "2026-12-22T17:20:59Z",
      "causalOrder": [
        "2026-12-22T17:20:59Z",
        "0-launch",
        "43f1b1fa9084b4"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-8c1f8dc87ca5f1": {
      "at": "2026-12-22T13:29:57Z",
      "causalOrder": [
        "2026-12-22T13:29:57Z",
        "0-launch",
        "8c1f8dc87ca5f1"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-324368f55c3fe7": {
      "at": "2026-12-22T17:56:33Z",
      "causalOrder": [
        "2026-12-22T17:56:33Z",
        "0-launch",
        "324368f55c3fe7"
      ],
      "kind": "run-recorded"
    },
    "launch-run-43f1b1fa9084b4": {
      "at": "2026-12-22T17:20:59Z",
      "causalOrder": [
        "2026-12-22T17:20:59Z",
        "0-launch",
        "43f1b1fa9084b4"
      ],
      "kind": "run-recorded"
    },
    "launch-run-8c1f8dc87ca5f1": {
      "at": "2026-12-22T13:29:57Z",
      "causalOrder": [
        "2026-12-22T13:29:57Z",
        "0-launch",
        "8c1f8dc87ca5f1"
      ],
      "kind": "run-recorded"
    },
    "review-notes-registered-schedule-checks-review-d9d6c6e50a07": {
      "at": "2026-12-22T17:48:34Z",
      "causalOrder": [
        "2026-12-22T17:48:34Z",
        "review-notes-registered-schedule-checks-review-d9d6c6e50a07"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "registered-schedule-checks",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-15T09:12:02Z",
      "changes": [],
      "eventId": "ev-619ca329a589b346",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "caeb7e091623f38154ca436952ebe915b2115b93b5b3a722d42b5a52bbac4ce3",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "The user chose Carbon for the domain work and Astra 6.3 xhigh for two review cycles, placed before the organic Boot brief."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "body",
        "identity.lineage.kind"
      ],
      "at": "2026-12-20T22:22:52Z",
      "bodyDiff": [
        "--- rev-1",
        "+++ rev-2",
        "@@ -1,47 +1,21 @@",
        " # Expand the JVM proof libraries and run schedule checks through the ordinary PR worker",
        " ",
        " Give proof authors reusable support for work they currently repeat in case directories. Start in `lib/`. Demonstrate each change on a recorded failure or a measured cost, then use a second case or an independent control that could show the change is wrong. The evidence baseline is [develop at `700fee8a4912`][base], 15 December 2026.",
        "+",
        "+Items 1 and 2 of this brief's first revision, Boolean predicates with direct JVM replay and shared Lean word lemmas, moved to [`boolean-predicates-and-word-lemmas`][split], which runs first. Reuse what it lands and leave its work items to it. This brief keeps items 3–6 under their original numbers.",
        " ",
        " ## Work order",
        " ",
        " | Priority | Product change | First evidence of success |",
        " |---|---|---|",
        "-| 1 | Boolean predicates, direct JVM replay and checked batch results | Spring Data D01 and D07 qualify in their ordinary jobs without handwritten replay launchers or a second control runner |",
        "-| 2 | Shared Lean word lemmas | Murmur and Lucene clear 14 blocked declarations under the existing trust policy |",
        " | 3 | Portable finite word diagrams | ThreeTen’s fixed clock proof finishes inside the original budget without a Bitwuzla installation |",
        " | 4 | JVM schedule execution and cheaper independent checking | Pool and JUnit need no case-specific Python runner and preserve the evidence below |",
        " | 5 | Exact JDK calls in the Rust checker | Commons CLI advances through the real append target and both lz4 releases through the factory lookup |",
        " | 6 | A checked adapter for a live checksum view | One receiver relation explains the high bits preserved or lost across five archives |",
        " ",
        "-Treat these as separately verifiable changes. Start with the first three library improvements. While jobs are pending, advance independent work. Keep the schedule deliverable intact. For the last two, bound the work to the named operations and fixtures. Record the next unsupported operation if a complete proof still needs a broader model.",
        "+Treat these as separately verifiable changes. Start with the library improvement in item 3. While jobs are pending, advance independent work. Keep the schedule deliverable intact. For the last two, bound the work to the named operations and fixtures. Record the next unsupported operation if a complete proof still needs a broader model.",
        " ",
        " Read `ARCHITECTURE.md` and the library’s [proof output and ownership rules][libdocs]. Check the starting revision and reuse later fixes. In particular [Brief 20][b20] already advanced the initializer, charset, atomic array and JDK 8 models. The accepted [proof backlog stages 2–3][backlog] own the unchanged Jackson #1698 and example 341 replays and their own quantified cases. Keep those baselines independent and use new assessment identities for this work.",
        "-",
        "-## 1. Prove and replay Boolean predicates without handwritten launchers",
        "-",
        "-Of 29 [project plans][projects] with `route.formalAttempt`, 27 use a single `(int)` argument and assert `result`. In 21 plans across 15 PRs the route’s caller directory contains a matching public static Boolean declaration. **All 21 replay mains parse the first argument, call the predicate and print the Boolean.** Count `plan.json` files, including reassessments, and follow `route.asset/caller` and `replay.main`. The count measures repeated work. Some guards are too large to enumerate.",
        "-",
        "-[Spring Data D01 and D07][data] had useful raw native results in the first jobs. Qualifying them took a [custom runner][selector] and [two follow-up jobs][ctrl] totaling 210.7 step seconds across [D01][d01job] and [D07][d07job]. Those jobs also performed independent checks, so measure the net cost after integration.",
        "-",
        "-1. **Typed replay.** Reuse `DirectCall` and the direct original-JVM launch in [`lib/src/jvm_witness.rs`][direct]. Support an exact public static `(I)Z` member and signed selectors. Invoke the predicate itself in a fresh JVM per input. Record descriptor, argument, return or exception, loaded class origin, JDK, caller class digests and ordered archives. Keep the [Rust proof output][rustwire] and [Python reader][wire] in agreement. A stale `main` printing `true`, noise on stdout, a thrown exception or a classpath substitution cannot supply a successful readback.",
        "-2. **Typed specialization.** [`batch.rs`][nativebatch] currently emits `()I` methods for `(I)I` and requires `result == 1`. Add `(I)Z` with `()Z` calls and `result`, including the correct interface method reference. Keep integer admission methods and the existing integer path compatible. Extend [live and archived checking][selectors] to verify each constant, descriptor, target, signed range, original guard and admitted set independently. A sample remains a sample. Claim full coverage only with exact membership and all required controls.",
        "-3. **One registration.** For the original guarded property and its deliberately false postcondition, use the existing claims batch where eligible. Keep independent solvers and deadlines. Factor the common envelope checks used by selectors and [intervals][intervals] into [`lib/python/jvmcontract_io.py`][wire]. Check schema, item IDs and order, expected count, each versioned outcome and exit, and the aggregate exit. Leave the claim-specific grade with its qualifier. Reject a missing, duplicated or substituted item, wrong guard, or mismatched exit. Keep existing readers for historical records.",
        "-4. **Integrate with the project worker and publisher.** Give fresh plans a supported way to preregister the [independent controls][regdata] alongside `formalAttempt`. Reuse [selector census and grading][first] and ordinary artifact checks. The new path must work without an experiment-specific `execute.py` or a handwritten grades file. Preserve independent controls such as D01’s real map lookup. Never count agreement between the generated wrapper and its own predicate as independent confirmation.",
        "-",
        "-| Original predicate | Admitted choices | Parent JVM | Fix JVM |",
        "-|---|---|---|---|",
        "-| `FieldLaw.reciprocal`, #2859 | 0, 1 | false, true | true, true |",
        "-| `StoredAction.named`, #3206 | 0, 1, 2 | true, false, false | true, true, true |",
        "-",
        "-Develop on D01. Freeze shared code for D07. Require two bounded fix proofs, two parent violations reproduced at the exact reported choices, and four admitted false-control witnesses. Keep unwind 32, array bound 96 and the registered JDK and provider order. Compare whole-guard and specialized costs on the same inputs. Keep the cheaper sufficient path available. Test a sparse guard `q == 1 || q == 5`, negative selectors and a missing member. Retain the [312 integer-selector results on example 345][b18] as a compatibility check.",
        "-",
        "-## 2. Replace native reductions with reusable Lean word lemmas",
        "-",
        "-[Briefs 10][b10] and [11][b11] reached only 5 of 17 declarations for the Murmur stream. Lucene wire records reached 3 of 5. The missing declarations depend on native evaluation outside [`foundational-v1`][trust]. A later [XXH32 proof][stripe] checked 61 propositions under the same policy. Its [word generator][wordgen] contains usable proofs of byte masking, widening, rotation and unit laws.",
        "-",
        "-- Add a small module under `lib/lean/` for masking a sign-extended byte, little-endian packing of one through four bytes, splitting and rejoining 32-bit words, rotations by 13 and 15, and XOR with zero. Use kernel-checked reasoning. Preserve the trust policy, inspector and exported propositions. Separate shared bit-vector facts from each algorithm’s transition equations.",
        "-- Build a successor to the [Murmur recipe][murmur]. Keep `StreamHash.lean` byte-identical in its original slot. Replace the native reductions behind `rot13`, `rot15`, `pack1`–`pack4` and `end0` in a successor to [the bridge generator][bridge]. Recheck the dependencies of every export, the rejection of the false theorem and the exact source digests. Target **17/17**. Reopen the [Java binding][binding] on Codec 1.14 and 1.15. Target both `Incremental.chunks` applications for every 32-bit seed and the registered arrays of at most eight bytes under the original startup premises.",
        "-- Freeze the lemmas and reuse them for [Lucene’s `compatible` and `palindromeBijection`][lucene]. Target **5/5 mathematical declarations**. The existing archive binds the original source digest. A new Java binding requires new matching evidence. Keep the single-record suffix and arbitrary-sequence Java correspondence open. Reject reversed byte order, a high-bit sign error, a stale archive, a broken import and the H5 attempt to apply Murmur to XXH32. Distinguish a failed import from rejection of a false theorem.",
        " ",
        " ## 3. Make exact finite word solving available without an external solver",
        " ",
        "@@ -141,11 +115,11 @@",
        " ",
        " ## Verification and delivery",
        " ",
        "-Reopen the linked registrations, pins, toolchains and readiness receipts before use. The [Data controls][ctrl], [Lean jobs][b11], [ThreeTen setup][setup310], [schedule jobs][manifest], [CLI harness][cliRun] and [checksum matrix][matrix] identify the prepared inputs. Request missing material through `/run-setup`. Use ordinary changed-test and cost checks, including the cheapest failing and passing controls per change. Submit heavy runs and proof-tier checks through `jobs/pipeline.py`, grouping like jobs in a manifest. Keep old results, frozen recipes and sealed evaluations immutable. Use fresh jobs for changed claims or bindings.",
        "+Reopen the linked registrations, pins, toolchains and readiness receipts before use. The [ThreeTen setup][setup310], [schedule jobs][manifest], [CLI harness][cliRun] and [checksum matrix][matrix] identify the prepared inputs. Request missing material through `/run-setup`. Use ordinary changed-test and cost checks, including the cheapest failing and passing controls per change. Submit heavy runs and proof-tier checks through `jobs/pipeline.py`, grouping like jobs in a manifest. Keep old results, frozen recipes and sealed evaluations immutable. Use fresh jobs for changed claims or bindings.",
        " ",
        " ## Other opportunities considered",
        " ",
        "-Keep these independent of the six deliverables.",
        "+Keep these independent of the four deliverables.",
        " ",
        " - **Shared review audit.** The original [Core][core], [Web][web], [Boot][boot], [Batch][batch] and [Data][data] submissions cover 50 comparisons and 216 finite histories. Each campaign repeated evidence checks. A read-only sweep could reuse `review_preparation`, `project_review.finite` and `project_assessment.live_summary`. Use Boot B06.5 and Data D10.5 to distinguish a mixed return/throw pair from an already refuted prediction.",
        " - **Verifier builds.** In [December receipts through this snapshot][dec], 17 of 46 `jvmcontract.built` builds repeated a previous `libTree` after excluding only `tests/costs.json` from recursive Git tree listings. Their build steps totaled 4,045 wall seconds. [Cache reuse][cache] needs independent build provenance before claiming savings.",
        "@@ -239,3 +213,4 @@",
        " [setup310]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/setups/jvmcontract-18-threeten/setup-record.md",
        " [foot]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/python/schedule_cover.py#L77-L115",
        " [controller]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/tools/targets/java/schedules/ScheduleController.java#L876-L950",
        "+[split]: boolean-predicates-and-word-lemmas.md"
      ],
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        }
      ],
      "eventId": "ev-fcfc79ef152cd34a",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "a833055eb0f729ed0ea969f338bf32c2a0fe3fd6e6f03a1503489f99185f89bb",
      "newRevision": 2,
      "priorDefinitionSha256": "caeb7e091623f38154ca436952ebe915b2115b93b5b3a722d42b5a52bbac4ce3",
      "priorRevision": 1,
      "reason": "Items 1-2 moved to boolean-predicates-and-word-lemmas, which runs first; this brief keeps items 3-6 under their original numbers. Settings and position unchanged."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "body"
      ],
      "at": "2026-12-21T04:40:53Z",
      "bodyDiff": [
        "--- rev-2",
        "+++ rev-3",
        "@@ -1,93 +1,19 @@",
        "-# Expand the JVM proof libraries and run schedule checks through the ordinary PR worker",
        "+# Close two strict JDK gaps and transfer the XXH32 relation to a live checksum view",
        " ",
        " Give proof authors reusable support for work they currently repeat in case directories. Start in `lib/`. Demonstrate each change on a recorded failure or a measured cost, then use a second case or an independent control that could show the change is wrong. The evidence baseline is [develop at `700fee8a4912`][base], 15 December 2026.",
        " ",
        "-Items 1 and 2 of this brief's first revision, Boolean predicates with direct JVM replay and shared Lean word lemmas, moved to [`boolean-predicates-and-word-lemmas`][split], which runs first. Reuse what it lands and leave its work items to it. This brief keeps items 3–6 under their original numbers.",
        "+Items 1 and 2 of this brief's first revision, Boolean predicates with direct JVM replay and shared Lean word lemmas, moved to [`boolean-predicates-and-word-lemmas`][split], which runs first. Items 3 and 4, portable finite word diagrams and JVM schedule checks through the ordinary PR worker, moved to [`finite-words-and-schedule-checks`][split2]. Reuse what they land and leave their work items to them. This brief keeps items 5 and 6 under their original numbers.",
        " ",
        " ## Work order",
        " ",
        " | Priority | Product change | First evidence of success |",
        " |---|---|---|",
        "-| 3 | Portable finite word diagrams | ThreeTen’s fixed clock proof finishes inside the original budget without a Bitwuzla installation |",
        "-| 4 | JVM schedule execution and cheaper independent checking | Pool and JUnit need no case-specific Python runner and preserve the evidence below |",
        " | 5 | Exact JDK calls in the Rust checker | Commons CLI advances through the real append target and both lz4 releases through the factory lookup |",
        " | 6 | A checked adapter for a live checksum view | One receiver relation explains the high bits preserved or lost across five archives |",
        " ",
        "-Treat these as separately verifiable changes. Start with the library improvement in item 3. While jobs are pending, advance independent work. Keep the schedule deliverable intact. For the last two, bound the work to the named operations and fixtures. Record the next unsupported operation if a complete proof still needs a broader model.",
        "+Treat these as separately verifiable changes. While jobs are pending, advance independent work. Bound the work to the named operations and fixtures. Record the next unsupported operation if a complete proof still needs a broader model.",
        " ",
        " Read `ARCHITECTURE.md` and the library’s [proof output and ownership rules][libdocs]. Check the starting revision and reuse later fixes. In particular [Brief 20][b20] already advanced the initializer, charset, atomic array and JDK 8 models. The accepted [proof backlog stages 2–3][backlog] own the unchanged Jackson #1698 and example 341 replays and their own quantified cases. Keep those baselines independent and use new assessment identities for this work.",
        "-",
        "-## 3. Make exact finite word solving available without an external solver",
        "-",
        "-The [December ThreeTen measurement][time310] with CaDiCaL hit a 600-second deadline. Solving took 590.533 of 609.700 seconds. In an [earlier comparison][finite310] on the 192 × 192 clock grid, the fixed clock took 5.365 checker seconds. The diagrams answered all 3,123 queries. Both reversal proofs also used diagrams alone. The same-day obligation needed **2,771 backing-solver calls**. These historical runs used different builds. Compare strategies afresh before quoting a speedup.",
        "-",
        "-Expose an explicit, bounded diagram strategy over [`finite_words.rs`][finite] through the [solver interface][sat]. Today `bitwuzla-finite` loads Bitwuzla even for a diagram-only run. CaDiCaL accepts clauses, while the [word encoder][bits] sends terms instead of defining clauses. Simply substituting the backing solver would lose constraints.",
        "-",
        "-Start with diagram-only execution and an explicit unresolved result on limits. Compare against CaDiCaL on the same checker revision, and against the existing finite strategy when its verified solver is available. If adding fallback, reconstruct the whole query from the original inputs with all definitions, assertions and assumptions under the remaining deadline. Preserve default and explicitly selected solvers. Record strategy, limits, actual query counts, fallback, solver identity and proof-cache identity. Keep clause-transcript certification unavailable for term-only answers.",
        "-",
        "-Use a successor to [the timing driver][measure] that records the chosen strategy instead of clearing it. Match the original classpath, observed chronology, guard, assertion, unwind 32, array bound 8 and deadline. Check all 36,864 ordered pairs against the [direct JVM oracle][oracle310]. Require a complete non-vacuous fixed clock, a reproduced parent violation and both reversal checks. Use same-day and forced input/node exhaustion to test fallback or honest refusal. Check overflow, signed division, shifts and model extraction. Report CPU, wall, peak RSS and query counts. The observed chronology premise stays visible.",
        "-",
        "-## 4. Run JVM schedule checks through the ordinary PR worker",
        "-",
        "-A proof author should be able to supply a Java scenario, its allowed outcomes and the search limits, then use the same `project-job` and review workflow as any other public comparison. **Eliminate the per-PR Python runner.** Keep the explorer and the independent checker separate. Make large searches cheaper to check and let a caller who only needs a counterexample stop at a replayable witness.",
        "-",
        "-Demonstrate the change on Commons Pool #452 and JUnit #6261. A maintainer must be able to tell which schedules were covered, which claim failed on a repeated schedule, and which questions remain open, including controls. This is product work using existing comparisons as regression fixtures. Leave the transfer study and its scores intact.",
        "-",
        "-### What the runs exposed",
        "-",
        "-The analysis covers the 8–15 December 2026 schedule jobs on [develop at `700fee8a4912`][base]. The [six Round 2 reviews][round] and [two later reassessments][later] are the eight `assessments/schedule-cover-[12]` directories with a `review.json` under `verification/projects`. Count each assessment once, then follow its attempts to the [collector][dec]. The workload includes reassessments of the same PR on different versions. Keep their study scores separate.",
        "-",
        "-| Work observed | Why it matters |",
        "-|---|---|",
        "-| 8 Python adapters across 6 PRs, 3,224 lines including diagnostics | Each `public/adapter/*.py` defines `review`, `schedule_rows`, `explore_one` and `records_of` and calls `run_public`, `explore_case` and `verify`. [Pulsar][pulsar], [JUnit][junit1] and [Resilience4j][x4] describe copying the preceding step. Keep domain diagnostics with the cases. |",
        "-| 11 jobs, 25,455 summed job seconds including preparation and overlapping runs | All used case commands. None declared `projectWork`. The [latest manifest][manifest] still calls two scripts totaling 658 lines. |",
        "-| 23 registered questions, 43 requested sides | The final reviews show 21 established, 8 refuted and 14 open. Two open Pulsar sides have no accepted schedule summary. Counting only checked receipts drops those failures. |",
        "-",
        "-**A duplicate result cost a second 58-minute job.** On [Resilience4j X4.7][x4], one observation mixed original and diagnostic classes. The adapter tried to set it aside but emitted both a finite result and an open result for the same side. The job passed and publication refused it. The corrected job took 3,501 seconds in total, including another 950 schedule runs across X4.6, X4.19 and X4.20. [Pulsar T2.13][pulsar] shows a second problem. Its adapter reported a missing receipt when the explorer had written one and the checker had rejected the records.",
        "-",
        "-**The gap is reproducible without a job.** At local revision `0079e58c13f1`, calling `project_evidence.job_manifest` in memory on each `schedule-cover-2` comparison yielded 15 inputs. Both lists included the custom script but omitted the question file itself, Java scenarios, explorer and controller. The plan does pin the question digest. [The worker][worker] runs the public comparison without dispatching schedules. [The publisher][publisher] already knows how to qualify a supplied row. The [current instructions][workflow] leave the connecting code to each case. Check this again on the starting revision, preserving recent artifact retention and runtime checks.",
        "-",
        "-### Make the registered question executable",
        "-",
        "-Start with a failing test through the real manifest and worker. Use the [RACY and LOCKED stand-ins][fixtures] at the explorer boundary. Require a repeated parent counterexample and a complete fix cover. The current path misses both rows. Keep an ordinary finite comparison as the clean control.",
        "-",
        "-- Give new `public-comparison` plans an explicit, versioned way to request shared execution through `route.scheduleCover`. Reuse the [question format][workflow]. Register each claim, requested sides, scenario sources and hashes, class, actors, allowed observations, predictions, deployment, wait assumptions, per-side run limits and search objective before measurement. Bind the step timeout separately from the estimate. [Brief 14b][limits] estimated 35 minutes per job and recorded an 8,400-second timeout. Preserve old questions, records and custom jobs. Refuse unsupported combinations explicitly.",
        "-- Assign each `(claim, side)` to one producer before launch. Reject overlapping finite, schedule, native or diagnostic rows, invalid bounds, missing sources and unknown IDs. Keep mixed diagnostics separate. Check uniqueness again after the finite step **before** starting a search and check completeness before writing results. Model the X4.7 duplicate on a copy and prove it starts zero searches. Preserve [role admission][roles] and control dependencies. Validate the full registration before filtering to eligible claims. A withheld side has one explicit reason.",
        "-- Extend [manifest generation][generator] and the shared [input inventory][inputs] so generation, admission from committed bytes and execution agree. Bind the registered question, all scenario inputs, explorer, controller, launcher and relevant shared code. Check the same source identity when qualifying. A change to any of these after registration must fail at the earliest boundary that can see it. Test changed and missing files and a changed search policy.",
        "-- Inside the ordinary worker, while the verified classpath is still available, run [`explore_case`][explorer] once per eligible claim and side. Reuse the public comparison’s pinned JDK and **ordered** deployment. Derive original and dependency roles from the prepared artifacts. JUnit has an external dependency between two originals. Verify the effective load order, roles and executed digests. The launcher and compiled scenario precede the archives even though `classpath.json` lists the scenario last. Reject a scenario helper shadowing a project class. Preserve the distinction between archive identity and entry equivalence. Keep JVM readback reuse independent of schedule evidence. Avoid double dispatch for legacy callers of `run_public`.",
        "-- Retain the receipt, classpath and compressed records per side. Distinguish failure before a receipt, controller refusal, limit reached, checker rejection and completed search. Preserve the failing stage and evidence. Never turn rejected or missing evidence into a verdict. Have the publisher independently reopen collector outputs, rederive the verdict and witness from the records and compare with the prediction. Test wrong predictions, swapped sides, reordered dependencies, altered source or records, and a receipt present but rejected as in T2.13. Keep valid sibling evidence.",
        "-",
        "-### Check the same evidence with less copying",
        "-",
        "-[`schedule_cover.verify`][checker] constructs `tuple(record[\"choices\"][:position])` for every transition and stores full prefixes as dictionary keys. I checked each compressed file against its receipt and counted choice lengths in the [Pool][pool] and [JUnit][junit] records. Excluding `replayOf` rows, the ten searches contain **1,523 runs and 1,112,062 transitions**. Summing `n × (n − 1) / 2` for each run length `n` gives **504,687,646 references copied by that slice alone**. This is a structural count. Measure elapsed time and memory separately.",
        "-",
        "-On T6.15 fix, 335,541 transitions yield 41,636 distinct nonempty actor prefixes. Their lengths sum to 40,772,187 slots, about 311 MiB of pointers at eight bytes per slot in one key set. Reproduce by sorting choice sequences within each search and counting each suffix beyond its common prefix with the preceding sequence.",
        "-",
        "-Use exact prefix sharing, for example a node per `(parent node, actor)` with the checked transition and enabled set, and a per-run vector of node IDs for race lookups. Avoid retaining full prefixes or relying on hashes alone. Preserve the independent race calculation, determinism tests, enabled actors, refusals, replay checks and complete-search obligations. Share storage only. Pruning schedules requires a separate proof.",
        "-",
        "-Benchmark the old and new checker in fresh processes on the **same** archived records, including the 13 replays, with matched resources. Compare full summaries and first failures, CPU, wall time and peak RSS. Require verdict parity on intact records. Document any intentional rejection of previously accepted damaged evidence. Report the large sides separately. Require elimination of quadratic prefix copying and a measured reduction in peak memory on T6.15 fix. Investigate regressions before shipping. Delete a required alternative, change an enabled set after a shared prefix, and alter a replay on independent copies. None may gain a stronger result.",
        "-",
        "-### Stop early only when one witness settles the question",
        "-",
        "-Keep exhaustive exploration as the default. For an explicitly registered single-property search, allow the explorer to stop when it finds a disallowed terminal and repeats that schedule from the original state. Record the stopping reason and `complete=false`. Derive the first witness index from the records and cross-check the receipt. Require the same choices, instruction sequence including local tails, terminal kind, observation and actor endings. Test a changed index, a changed tail, conflicting replays and a blocked terminal mislabeled as complete. Missing or divergent replay must leave that witness unqualified. An incomplete search can never establish coverage. A prediction must never select the policy.",
        "-",
        "-Use T1.12 parent as the efficiency test. [The explorer][pool] first saw `created=2 idle=2 fifo=[B,A]` at zero-based run 7 of 450. With unchanged order, eight search runs plus replay should suffice. That would avoid 442 search runs. Measure actual time separately. Do not seed the search with a witness. Compare against the retained full-budget record and report actual search and replay counts separately. Keep complete censuses, secondary checks such as T1.17’s empty-pool question, and all ordinary controls on the default path.",
        "-",
        "-### Acceptance on two existing deployments",
        "-",
        "-Use new, separately named product assessments. Pin the prior [Pool][pool] and [JUnit][junit] reviews, unchanged Java callers, scenarios, guards and controls. Reuse the [verified setup handoffs][setup] after checking availability and identities. Both use `landed-tests`. Pool uses Temurin 21 and receipt `26fb5522f53f…`. JUnit uses Temurin 25 and `1a72b5b98efb…`. Request any missing inputs through `/run-setup`. Leave sealed attempts, withdrawn entries, VF-061 holds and the parked VF-127 campaign alone.",
        "-",
        "-Design against Pool. Freeze shared code before applying it to JUnit. Label any subsequent JUnit-driven repair separately. Generate both jobs through the ordinary product path with **zero case-specific Python runners or command edits**. Use the [14b resources][manifest] as starting estimates and record actual limits. Follow the repository’s manifest procedure for jobs of the same shape. Queue heavy comparisons and proof work through `jobs/pipeline.py`. Run the changed tests, cost inventory checks and relevant cheap controls under the repository rules.",
        "-",
        "-| Fixture | Parent | Fix |",
        "-|---|---|---|",
        "-| Pool T1.12, two additions with one free place | Repeated overflow witness, early stop enabled | Complete cover |",
        "-| Pool T1.16, zero places | Open at 150 runs | Complete cover |",
        "-| Pool T1.17, unlimited | Refuted, separate empty-pool check open at 300 | Complete cover |",
        "-| JUnit T6.8, creator requests its own value | Repeated blocked terminal | Complete cover |",
        "-| JUnit T6.15, second requester | Open at 300 | Open at 300 |",
        "-",
        "-Reproduce all 32 Pool and 26 JUnit finite observations and account for all ten main schedule sides, including the three open control sides. Recheck the separate T1.17 prediction on the same records. Keep case-specific diagnostics outside the shared worker. Treat the table as a regression oracle. Investigate any difference against the first divergent record. Never tune bounds to recover a prediction. Keep sequential consistency, the fixed initial state, actor limits and wait assumptions visible. No Java memory model, unbounded-history or strict native claim follows.",
        " ",
        " ## 5. Close two recurring strict JDK gaps",
        " ",
        "@@ -115,38 +41,23 @@",
        " ",
        " ## Verification and delivery",
        " ",
        "-Reopen the linked registrations, pins, toolchains and readiness receipts before use. The [ThreeTen setup][setup310], [schedule jobs][manifest], [CLI harness][cliRun] and [checksum matrix][matrix] identify the prepared inputs. Request missing material through `/run-setup`. Use ordinary changed-test and cost checks, including the cheapest failing and passing controls per change. Submit heavy runs and proof-tier checks through `jobs/pipeline.py`, grouping like jobs in a manifest. Keep old results, frozen recipes and sealed evaluations immutable. Use fresh jobs for changed claims or bindings.",
        "+Reopen the linked registrations, pins, toolchains and readiness receipts before use. The [CLI harness][cliRun] and [checksum matrix][matrix] identify the prepared inputs. Request missing material through `/run-setup`. Use ordinary changed-test and cost checks, including the cheapest failing and passing controls per change. Submit heavy runs and proof-tier checks through `jobs/pipeline.py`, grouping like jobs in a manifest. Keep old results, frozen recipes and sealed evaluations immutable. Use fresh jobs for changed claims or bindings.",
        " ",
        " ## Other opportunities considered",
        " ",
        "-Keep these independent of the four deliverables.",
        "+Keep these independent of the two deliverables.",
        " ",
        " - **Shared review audit.** The original [Core][core], [Web][web], [Boot][boot], [Batch][batch] and [Data][data] submissions cover 50 comparisons and 216 finite histories. Each campaign repeated evidence checks. A read-only sweep could reuse `review_preparation`, `project_review.finite` and `project_assessment.live_summary`. Use Boot B06.5 and Data D10.5 to distinguish a mixed return/throw pair from an already refuted prediction.",
        " - **Verifier builds.** In [December receipts through this snapshot][dec], 17 of 46 `jvmcontract.built` builds repeated a previous `libTree` after excluding only `tests/costs.json` from recursive Git tree listings. Their build steps totaled 4,045 wall seconds. [Cache reuse][cache] needs independent build provenance before claiming savings.",
        "-- **More precise memory access records.** In [JUnit T6.15][junit] the checker conservatively treats `Unsafe` accesses on one object as conflicting. Extend [the controller][controller] and [independent footprint checks][foot] together only when the JDK build, receiver and non-overlapping field locations can be established. Preserve conflicts on alias, unknown offset or overlapping width. Validate against the full search on small cases before measuring a larger bound.",
        "-- **Search reduction.** [Round 2][round] found only 218 distinct partial orders in 3,785 Pulsar runs. Skipping equivalent orders needs an independently checkable certificate. This brief changes neither the dependence relation nor the obligations for a complete cover.",
        " ",
        " ## Stopping point",
        " ",
        " Return a results page with one row per work item, linked to the implementation, registered inputs, test or job receipts, strongest conclusion, cost and first remaining blocker. Include before/after timings under matched conditions, how much case code the author still needs and which second consumer worked without changes. Update `lib/README.md`, `ARCHITECTURE.md` and `llm-dlc/project-proof.md` where their contracts change, with minimal usage examples. Verify JSON and Markdown through normal review preparation and readback. Distinguish prepared from published.",
        " ",
        "-Stop once every work item has its comparison or a reproducible first blocker with the next experiment named. Never relax a guard, add trust, treat a job exit as proof or increase a bound to meet a target. Resolve faulty controls before crediting the affected route. Leave the next naturally occurring schedule case a check for adoption without a copied script.",
        "+Stop once every work item has its comparison or a reproducible first blocker with the next experiment named. Never relax a guard, add trust, treat a job exit as proof or increase a bound to meet a target. Resolve faulty controls before crediting the affected route.",
        " ",
        " [base]: https://github.com/pilifs/in-the-loop/tree/700fee8a491240afe8bd20cc9a92f72f14fe7ca8",
        "-[round]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/concurrency-transfer-10/round-2-score.md",
        "-[later]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/14b-transfer-10-round-3-single-parent-results.md",
        " [dec]: https://github.com/pilifs/in-the-loop/tree/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/results/2026/12",
        "-[manifest]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/concurrency-transfer-10/14b-schedule-cover-2.manifest.json",
        "-[worker]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/tools/project_worker.py",
        "-[publisher]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/tools/project_schedule_cover.py",
        "-[workflow]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/project-proof.md#schedules-on-the-jvm",
        "-[fixtures]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/tools/test_project_schedule_cover.py",
        "-[generator]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/tools/project_evidence.py",
        "-[inputs]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/jobs/project_inputs.py",
        "-[explorer]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/tools/targets/schedule_explorer.py",
        "-[checker]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/python/schedule_cover.py#L178-L263",
        "-[setup]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/concurrency-transfer-10/turn-14-handoff.md",
        "-[selector]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/spring-05-data/execute.py",
        " [cache]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/jobs/workloads/verification.py",
        " [stripe]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/proof-follow-ups-3-results.md#baseline-checker-and-transitions-matched",
        " [core]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/spring-01-core-results.md",
        "@@ -154,40 +65,9 @@",
        " [boot]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/spring-03-boot-results.md",
        " [batch]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/spring-04-batch-results.md",
        " [data]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/spring-05-data-results.md",
        "-[pulsar]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/schedule-cover-1/evidence-notes.md",
        "-[x4]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/assessments/schedule-cover-1/evidence-notes.md",
        "-[pool]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-2/evidence-notes.md",
        "-[junit1]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1/evidence-notes.md",
        "-[junit]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-2/evidence-notes.md",
        "-[roles]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/tools/project_environment.py",
        "-[limits]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/14b-transfer-10-round-3-single-parent.md#L113-L117",
        " [libdocs]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/README.md#proof-output",
        " [b20]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/20-strict-native-pr-verifier-expansion-results.md",
        "-[projects]: https://github.com/pilifs/in-the-loop/tree/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects",
        "-[ctrl]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/spring-05-data/controls.manifest.json",
        "-[direct]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/jvm_witness.rs",
        "-[wire]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/python/jvmcontract_io.py",
        "-[nativebatch]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/batch.rs",
        "-[selectors]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/tools/targets/native_selectors.py",
        "-[intervals]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/tools/targets/interval_cover.py",
        "-[regdata]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/spring-05-data/checks/registration.json",
        "-[first]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/tools/project_first_evidence.py",
        "-[b18]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/18-jvmcontract-enhancements-results.md#before-and-after",
        "-[b10]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/in-the-loop-lean-kernel-check-brief-results.md",
        "-[b11]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/in-the-loop-lean-live-hardening-5-brief-results.md",
        "-[trust]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/lean/foundational-v1.json",
        "-[wordgen]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/proof-follow-ups/stripe_lean.py",
        "-[murmur]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/benchmark/beyond-jbmc/extended/murmur-stream.lean-recipe.json",
        "-[bridge]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/formal-verification-opportunities/codec_lean_source.py",
        " [binding]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/python/lean_application.py",
        "-[lucene]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/benchmark/beyond-jbmc/wire/WireRecords.lean",
        "-[time310]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/jvmcontract-18/after/310.json",
        "-[finite310]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/310-threeten-complete-hours/records/finite-solver-comparison.json",
        "-[finite]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/bmc/finite_words.rs",
        "-[sat]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/bmc/sat.rs",
        "-[bits]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/bmc/bits.rs",
        "-[measure]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/jvmcontract-18/measure.py",
        "-[oracle310]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/310-threeten-complete-hours/README.md",
        " [cli]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/jvmcontract-20/commons-cli.json",
        " [cliCaller]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/apache/commons-cli/443/340b50c30ef3774403518e4210c17bbf61572635-b263d66d990f30200ed9e647f7f227d9db784330/public/caller/PublicCaller.java",
        " [strings]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/bmc/strings.rs",
        "@@ -206,11 +86,6 @@",
        " [matrix]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/compatibility/matrix.json",
        " [regstripe]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/proof-follow-ups/registration.json",
        " [relation]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/proof-follow-ups/stripe_relation.py",
        "-[d01job]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/results/2026/12/15/20261215-032603-spring-05-data-contr-d01-5b700b85/result.json",
        "-[d07job]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/results/2026/12/15/20261215-032603-spring-05-data-contr-d07-361a8cd6/result.json",
        " [backlog]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/briefs/accepted/proof-backlog-stages-2-3.md",
        "-[rustwire]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/proof_wire.rs",
        "-[setup310]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/setups/jvmcontract-18-threeten/setup-record.md",
        "-[foot]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/python/schedule_cover.py#L77-L115",
        "-[controller]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/tools/targets/java/schedules/ScheduleController.java#L876-L950",
        " [split]: boolean-predicates-and-word-lemmas.md",
        "+[split2]: finite-words-and-schedule-checks.md"
      ],
      "changes": [],
      "eventId": "ev-1616460c40f19bc1",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "fe1f775e6b43605d9e75a0c8aabbcf8eef5eb761fc02ee939734e4cc4e580bb8",
      "newRevision": 3,
      "priorDefinitionSha256": "a833055eb0f729ed0ea969f338bf32c2a0fe3fd6e6f03a1503489f99185f89bb",
      "priorRevision": 2,
      "reason": "Items 3-4 moved to finite-words-and-schedule-checks (items 1-2 earlier to boolean-predicates-and-word-lemmas); this brief keeps items 5-6 under their original numbers with a title that names them. Settings and position unchanged."
    },
    {
      "actor": "Claude Code session 7d663278-cddd-41c6-8982-a4bd1f388931",
      "affected": [
        "body"
      ],
      "at": "2026-12-21T22:51:35Z",
      "bodyDiff": [
        "--- rev-3",
        "+++ rev-4",
        "@@ -13,7 +13,7 @@",
        " ",
        " Treat these as separately verifiable changes. While jobs are pending, advance independent work. Bound the work to the named operations and fixtures. Record the next unsupported operation if a complete proof still needs a broader model.",
        " ",
        "-Read `ARCHITECTURE.md` and the library’s [proof output and ownership rules][libdocs]. Check the starting revision and reuse later fixes. In particular [Brief 20][b20] already advanced the initializer, charset, atomic array and JDK 8 models. The accepted [proof backlog stages 2–3][backlog] own the unchanged Jackson #1698 and example 341 replays and their own quantified cases. Keep those baselines independent and use new assessment identities for this work.",
        "+Read `docs/architecture.md` and the library’s [proof output and ownership rules][libdocs]. Check the starting revision and reuse later fixes. In particular [Brief 20][b20] already advanced the initializer, charset, atomic array and JDK 8 models. The accepted [proof backlog stages 2–3][backlog] own the unchanged Jackson #1698 and example 341 replays and their own quantified cases. Keep those baselines independent and use new assessment identities for this work.",
        " ",
        " ## 5. Close two recurring strict JDK gaps",
        " ",
        "@@ -52,7 +52,7 @@",
        " ",
        " ## Stopping point",
        " ",
        "-Return a results page with one row per work item, linked to the implementation, registered inputs, test or job receipts, strongest conclusion, cost and first remaining blocker. Include before/after timings under matched conditions, how much case code the author still needs and which second consumer worked without changes. Update `lib/README.md`, `ARCHITECTURE.md` and `llm-dlc/project-proof.md` where their contracts change, with minimal usage examples. Verify JSON and Markdown through normal review preparation and readback. Distinguish prepared from published.",
        "+Return a results page with one row per work item, linked to the implementation, registered inputs, test or job receipts, strongest conclusion, cost and first remaining blocker. Include before/after timings under matched conditions, how much case code the author still needs and which second consumer worked without changes. Update `lib/README.md`, `docs/architecture.md` and `llm-dlc/project-proof.md` where their contracts change, with minimal usage examples. Verify JSON and Markdown through normal review preparation and readback. Distinguish prepared from published.",
        " ",
        " Stop once every work item has its comparison or a reproducible first blocker with the next experiment named. Never relax a guard, add trust, treat a job exit as proof or increase a bound to meet a target. Resolve faulty controls before crediting the affected route.",
        " "
      ],
      "changes": [],
      "eventId": "ev-c5dea1207abfb72c",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "c8bddce89b90377fcba8656a0ceda4ecf5328b3089418b901746e3c470a267b8",
      "newRevision": 4,
      "priorDefinitionSha256": "fe1f775e6b43605d9e75a0c8aabbcf8eef5eb761fc02ee939734e4cc4e580bb8",
      "priorRevision": 3,
      "reason": "The root ARCHITECTURE.md was split up on 2026-12-21. Point both mentions at the design principles."
    },
    {
      "actor": "Claude Code session 7d663278-cddd-41c6-8982-a4bd1f388931",
      "affected": [
        "prompts.review.continue",
        "prompts.review.continueInline",
        "prompts.review.first",
        "prompts.review.firstInline",
        "prompts.review.inlineContinue",
        "prompts.review.inlineFirst",
        "settings.execution.ending",
        "settings.origins.reviewContinue",
        "settings.origins.reviewFirst"
      ],
      "at": "2026-12-21T23:18:32Z",
      "changes": [
        {
          "after": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
          "before": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
          "field": "prompts.review.continue"
        },
        {
          "after": true,
          "before": false,
          "field": "prompts.review.continueInline"
        },
        {
          "after": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "before": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, inventory/doc drift (`lib/tests/costs.json`, `ARCHITECTURE.md`), or unmet brief requirements in this single cycle without stalling landing:\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "field": "prompts.review.first"
        },
        {
          "after": true,
          "before": false,
          "field": "prompts.review.firstInline"
        },
        {
          "after": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
          "before": "",
          "field": "prompts.review.inlineContinue"
        },
        {
          "after": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "before": "",
          "field": "prompts.review.inlineFirst"
        },
        {
          "after": "bounded",
          "before": null,
          "field": "settings.execution.ending"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewContinue"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewFirst"
        }
      ],
      "eventId": "ev-4ae32dfb28f09dd3",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
      "newRevision": 5,
      "priorDefinitionSha256": "c8bddce89b90377fcba8656a0ceda4ecf5328b3089418b901746e3c470a267b8",
      "priorRevision": 4,
      "reason": "Use the current reviewer instructions, which run the indirect tests once before a landing."
    },
    {
      "actor": "registered-schedule-checks-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-22T17:48:34Z",
      "causalOrder": [
        "2026-12-22T17:48:34Z",
        "review-notes-registered-schedule-checks-review-d9d6c6e50a07"
      ],
      "changes": [],
      "eventId": "review-notes-registered-schedule-checks-review-d9d6c6e50a07",
      "eventRef": "registered-schedule-checks-review",
      "kind": "review-notes",
      "newDefinitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
      "newRevision": 5,
      "priorDefinitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
      "priorRevision": 5,
      "reason": "Recorded pre-landing review & fixer notes from registered-schedule-checks-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-22T18:29:56Z",
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "land-res-5fcc9219254c87"
      ],
      "changes": [],
      "eventId": "land-res-5fcc9219254c87",
      "eventRef": "land-res-5fcc9219254c87",
      "kind": "result-recorded",
      "newDefinitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
      "newRevision": 5,
      "priorDefinitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
      "priorRevision": 5,
      "reason": "Landed registered-schedule-checks at ffd49ce96f60cbb01980d66251c085f89b114f5a"
    }
  ],
  "definitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-22T18:29:56Z",
        "land-res-5fcc9219254c87"
      ],
      "consumedRevision": [
        "2026-12-22T18:29:56Z",
        "land-res-5fcc9219254c87"
      ],
      "publicationState": [
        "2026-12-22T18:29:56Z",
        "land-res-5fcc9219254c87"
      ],
      "resultRevision": [
        "2026-12-22T18:29:56Z",
        "land-res-5fcc9219254c87"
      ],
      "status": [
        "2026-12-22T18:29:56Z",
        "land-res-5fcc9219254c87"
      ],
      "summary": [
        "2026-12-22T18:29:56Z",
        "land-res-5fcc9219254c87"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
    "consumedRevision": 5,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "ffd49ce96f60cbb01980d66251c085f89b114f5a",
    "scope": null,
    "status": "completed",
    "summary": "Domain run registered-schedule-checks landed at ffd49ce96f60cbb01980d66251c085f89b114f5a."
  },
  "runs": [
    {
      "at": "2026-12-22T18:29:56Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "woluvkvpwykszrknpnqvmxnsnzkqozwz",
      "briefRevision": 5,
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "1-land",
        "5fcc9219254c87"
      ],
      "client": "agy",
      "definitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
      "effort": "xhigh",
      "endedAt": "2026-12-22T16:51:27Z",
      "eventId": "land-run-5fcc9219254c87",
      "landedRevision": "ffd49ce96f60cbb01980d66251c085f89b114f5a",
      "model": "gemini-4-carbon",
      "phase": "domain",
      "runId": "registered-schedule-checks",
      "session": "9a057f35-c194-4906-bc67-6470f826665b",
      "startedAt": "2026-12-22T13:29:57Z",
      "status": "established",
      "usage": {
        "source": "single-registered-schedule-checks/turns.jsonl",
        "unknownTurns": 0,
        "usd": 48.7164
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T18:29:56Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "wpmzwlvoyxmvspzuvpnspltstwtyzpmk",
      "briefRevision": 5,
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "1-land",
        "803e378d74efcd"
      ],
      "client": "codex",
      "definitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
      "effort": "xhigh",
      "endedAt": "2026-12-22T17:55:56Z",
      "eventId": "land-run-803e378d74efcd",
      "landedRevision": "ffd49ce96f60cbb01980d66251c085f89b114f5a",
      "model": "gpt-6.3-astra",
      "phase": "review",
      "runId": "registered-schedule-checks-review",
      "session": "c88146a7-11cb-481d-bd5b-2c9ac27d2cd5",
      "startedAt": "2026-12-22T17:20:59Z",
      "status": "established",
      "usage": {
        "source": "single-registered-schedule-checks-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 28.8499
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T18:29:56Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "suxokyzrqnvprynvzzvxuuzotkzxlxxw",
      "briefRevision": 5,
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "1-land",
        "534c18c15b6fe0"
      ],
      "client": "agy",
      "definitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
      "effort": "xhigh",
      "endedAt": "2026-12-22T18:03:27Z",
      "eventId": "land-run-534c18c15b6fe0",
      "landedRevision": "ffd49ce96f60cbb01980d66251c085f89b114f5a",
      "model": "gemini-4-carbon",
      "phase": "final",
      "runId": "registered-schedule-checks-final",
      "session": "9a057f35-c194-4906-bc67-6470f826665b",
      "startedAt": "2026-12-22T17:56:33Z",
      "status": "established",
      "usage": {
        "source": "single-registered-schedule-checks-final/turns.jsonl",
        "unknownTurns": 0,
        "usd": 2.7443
      },
      "workspace": "foundation-domain-streams"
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
      "bindingPoint": "admission",
      "phase": "setup",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "at": "2026-12-22T18:29:56Z",
      "attempt": 1,
      "baseRevision": "woluvkvpwykszrknpnqvmxnsnzkqozwz",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "1-land",
        "5fcc9219254c87"
      ],
      "client": "agy",
      "definitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
      "effort": "xhigh",
      "eventId": "land-bind-5fcc9219254c87",
      "handover": {
        "basis": "the usage of its last model call",
        "compactedSince": false,
        "contextTokens": 245537,
        "did": "nothing",
        "session": "9a057f35-c194-4906-bc67-6470f826665b",
        "setting": "compact",
        "threshold": 450000,
        "why": "245,537 tokens of context, under the 450,000-token threshold at launch"
      },
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "20G"
        }
      },
      "landedRevision": "ffd49ce96f60cbb01980d66251c085f89b114f5a",
      "model": "gemini-4-carbon",
      "phase": "domain",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/9a057f35-c194-4906-bc67-6470f826665b.json",
        "client": "agy",
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "9a057f35-c194-4906-bc67-6470f826665b",
        "threadOrConversationId": "46286424-a39d-4ccd-b96d-0dcce912cec6"
      },
      "revision": 5,
      "run": "registered-schedule-checks",
      "selectionRule": "previous",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T18:29:56Z",
      "attempt": 1,
      "baseRevision": "wpmzwlvoyxmvspzuvpnspltstwtyzpmk",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "1-land",
        "803e378d74efcd"
      ],
      "client": "codex",
      "definitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
      "effort": "xhigh",
      "eventId": "land-bind-803e378d74efcd",
      "handover": {
        "basis": "the usage of its last model call",
        "compactedSince": false,
        "contextTokens": 55629,
        "did": "nothing",
        "session": "c88146a7-11cb-481d-bd5b-2c9ac27d2cd5",
        "setting": "compact",
        "threshold": 450000,
        "why": "55,629 tokens of context, under the 450,000-token threshold at launch"
      },
      "hostAdmission": {
        "admitted": {
          "cycles": 2,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "2",
          "memory": "20G"
        }
      },
      "landedRevision": "ffd49ce96f60cbb01980d66251c085f89b114f5a",
      "model": "gpt-6.3-astra",
      "phase": "review",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/c88146a7-11cb-481d-bd5b-2c9ac27d2cd5.json",
        "client": "codex",
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "c88146a7-11cb-481d-bd5b-2c9ac27d2cd5",
        "threadOrConversationId": "01a26d76-d8fc-7552-9a77-685c63367850"
      },
      "revision": 5,
      "run": "registered-schedule-checks-review",
      "selectionRule": "previous",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T18:29:56Z",
      "attempt": 1,
      "baseRevision": "suxokyzrqnvprynvzzvxuuzotkzxlxxw",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T18:29:56Z",
        "1-land",
        "534c18c15b6fe0"
      ],
      "client": "agy",
      "definitionSha256": "4f1873c4ed62abbf0221119335f003b8d71edd1d9bf81d96412e91095187ef28",
      "effort": "xhigh",
      "eventId": "land-bind-534c18c15b6fe0",
      "hostAdmission": {
        "admitted": {
          "cycles": 1,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "1",
          "memory": "20G"
        }
      },
      "landedRevision": "ffd49ce96f60cbb01980d66251c085f89b114f5a",
      "model": "gemini-4-carbon",
      "phase": "final",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/9a057f35-c194-4906-bc67-6470f826665b.json",
        "client": "agy",
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "9a057f35-c194-4906-bc67-6470f826665b",
        "threadOrConversationId": "46286424-a39d-4ccd-b96d-0dcce912cec6"
      },
      "revision": 5,
      "run": "registered-schedule-checks-final",
      "selectionRule": "fixed",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
