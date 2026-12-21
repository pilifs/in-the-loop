---
format: durable-brief/v1
briefId: boolean-predicates-and-word-lemmas
revision: 1
definitionSha256: d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819
predecessor: null
recordKind: runnable
---

# Replay Boolean predicates and share Lean word lemmas in the JVM proof libraries

Give proof authors reusable support for work they currently repeat in case directories. Start in `lib/`. Demonstrate each change on a recorded failure or a measured cost, then use a second case or an independent control that could show the change is wrong. The evidence baseline is [develop at `700fee8a4912`][base], 15 December 2026.

This brief holds the first two work items of [`registered-schedule-checks`][parent], split off to run first and on their own. That brief keeps items 3–6: finite word diagrams, schedule checks through the ordinary PR worker, two strict JDK gaps and the live checksum view. Leave those to it.

## Work order

| Priority | Product change | First evidence of success |
|---|---|---|
| 1 | Boolean predicates, direct JVM replay and checked batch results | Spring Data D01 and D07 qualify in their ordinary jobs without handwritten replay launchers or a second control runner |
| 2 | Shared Lean word lemmas | Murmur and Lucene clear 14 blocked declarations under the existing trust policy |

Treat these as separately verifiable changes. While jobs are pending, advance independent work. Record the next unsupported operation if a complete proof still needs a broader model.

Read `ARCHITECTURE.md` and the library’s [proof output and ownership rules][libdocs]. Check the starting revision and reuse later fixes. In particular [Brief 20][b20] already advanced the initializer, charset, atomic array and JDK 8 models. The accepted [proof backlog stages 2–3][backlog] own the unchanged Jackson #1698 and example 341 replays and their own quantified cases. Keep those baselines independent and use new assessment identities for this work.

## 1. Prove and replay Boolean predicates without handwritten launchers

Of 29 [project plans][projects] with `route.formalAttempt`, 27 use a single `(int)` argument and assert `result`. In 21 plans across 15 PRs the route’s caller directory contains a matching public static Boolean declaration. **All 21 replay mains parse the first argument, call the predicate and print the Boolean.** Count `plan.json` files, including reassessments, and follow `route.asset/caller` and `replay.main`. The count measures repeated work. Some guards are too large to enumerate.

[Spring Data D01 and D07][data] had useful raw native results in the first jobs. Qualifying them took a [custom runner][selector] and [two follow-up jobs][ctrl] totaling 210.7 step seconds across [D01][d01job] and [D07][d07job]. Those jobs also performed independent checks, so measure the net cost after integration.

1. **Typed replay.** Reuse `DirectCall` and the direct original-JVM launch in [`lib/src/jvm_witness.rs`][direct]. Support an exact public static `(I)Z` member and signed selectors. Invoke the predicate itself in a fresh JVM per input. Record descriptor, argument, return or exception, loaded class origin, JDK, caller class digests and ordered archives. Keep the [Rust proof output][rustwire] and [Python reader][wire] in agreement. A stale `main` printing `true`, noise on stdout, a thrown exception or a classpath substitution cannot supply a successful readback.
2. **Typed specialization.** [`batch.rs`][nativebatch] currently emits `()I` methods for `(I)I` and requires `result == 1`. Add `(I)Z` with `()Z` calls and `result`, including the correct interface method reference. Keep integer admission methods and the existing integer path compatible. Extend [live and archived checking][selectors] to verify each constant, descriptor, target, signed range, original guard and admitted set independently. A sample remains a sample. Claim full coverage only with exact membership and all required controls.
3. **One registration.** For the original guarded property and its deliberately false postcondition, use the existing claims batch where eligible. Keep independent solvers and deadlines. Factor the common envelope checks used by selectors and [intervals][intervals] into [`lib/python/jvmcontract_io.py`][wire]. Check schema, item IDs and order, expected count, each versioned outcome and exit, and the aggregate exit. Leave the claim-specific grade with its qualifier. Reject a missing, duplicated or substituted item, wrong guard, or mismatched exit. Keep existing readers for historical records.
4. **Integrate with the project worker and publisher.** Give fresh plans a supported way to preregister the [independent controls][regdata] alongside `formalAttempt`. Reuse [selector census and grading][first] and ordinary artifact checks. The new path must work without an experiment-specific `execute.py` or a handwritten grades file. Preserve independent controls such as D01’s real map lookup. Never count agreement between the generated wrapper and its own predicate as independent confirmation.

| Original predicate | Admitted choices | Parent JVM | Fix JVM |
|---|---|---|---|
| `FieldLaw.reciprocal`, #2859 | 0, 1 | false, true | true, true |
| `StoredAction.named`, #3206 | 0, 1, 2 | true, false, false | true, true, true |

Develop on D01. Freeze shared code for D07. Require two bounded fix proofs, two parent violations reproduced at the exact reported choices, and four admitted false-control witnesses. Keep unwind 32, array bound 96 and the registered JDK and provider order. Compare whole-guard and specialized costs on the same inputs. Keep the cheaper sufficient path available. Test a sparse guard `q == 1 || q == 5`, negative selectors and a missing member. Retain the [312 integer-selector results on example 345][b18] as a compatibility check.

## 2. Replace native reductions with reusable Lean word lemmas

[Briefs 10][b10] and [11][b11] reached only 5 of 17 declarations for the Murmur stream. Lucene wire records reached 3 of 5. The missing declarations depend on native evaluation outside [`foundational-v1`][trust]. A later [XXH32 proof][stripe] checked 61 propositions under the same policy. Its [word generator][wordgen] contains usable proofs of byte masking, widening, rotation and unit laws.

- Add a small module under `lib/lean/` for masking a sign-extended byte, little-endian packing of one through four bytes, splitting and rejoining 32-bit words, rotations by 13 and 15, and XOR with zero. Use kernel-checked reasoning. Preserve the trust policy, inspector and exported propositions. Separate shared bit-vector facts from each algorithm’s transition equations.
- Build a successor to the [Murmur recipe][murmur]. Keep `StreamHash.lean` byte-identical in its original slot. Replace the native reductions behind `rot13`, `rot15`, `pack1`–`pack4` and `end0` in a successor to [the bridge generator][bridge]. Recheck the dependencies of every export, the rejection of the false theorem and the exact source digests. Target **17/17**. Reopen the [Java binding][binding] on Codec 1.14 and 1.15. Target both `Incremental.chunks` applications for every 32-bit seed and the registered arrays of at most eight bytes under the original startup premises.
- Freeze the lemmas and reuse them for [Lucene’s `compatible` and `palindromeBijection`][lucene]. Target **5/5 mathematical declarations**. The existing archive binds the original source digest. A new Java binding requires new matching evidence. Keep the single-record suffix and arbitrary-sequence Java correspondence open. Reject reversed byte order, a high-bit sign error, a stale archive, a broken import and the H5 attempt to apply Murmur to XXH32. Distinguish a failed import from rejection of a false theorem.

## Verification and delivery

Reopen the linked registrations, pins, toolchains and readiness receipts before use. The [Data controls][ctrl] and [Lean jobs][b11] identify the prepared inputs. Request missing material through `/run-setup`. Use ordinary changed-test and cost checks, including the cheapest failing and passing controls per change. Submit heavy runs and proof-tier checks through `jobs/pipeline.py`, grouping like jobs in a manifest. Keep old results, frozen recipes and sealed evaluations immutable. Use fresh jobs for changed claims or bindings.

## Stopping point

Return a results page with one row per work item, linked to the implementation, registered inputs, test or job receipts, strongest conclusion, cost and first remaining blocker. Include before/after timings under matched conditions, how much case code the author still needs and which second consumer worked without changes. Update `lib/README.md`, `ARCHITECTURE.md` and `llm-dlc/project-proof.md` where their contracts change, with minimal usage examples. Verify JSON and Markdown through normal review preparation and readback. Distinguish prepared from published.

Stop once every work item has its comparison or a reproducible first blocker with the next experiment named. Never relax a guard, add trust, treat a job exit as proof or increase a bound to meet a target. Resolve faulty controls before crediting the affected route.

[base]: https://github.com/pilifs/in-the-loop/tree/700fee8a491240afe8bd20cc9a92f72f14fe7ca8
[selector]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/spring-05-data/execute.py
[stripe]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/proof-follow-ups-3-results.md#baseline-checker-and-transitions-matched
[data]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/spring-05-data-results.md
[libdocs]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/README.md#proof-output
[b20]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/20-strict-native-pr-verifier-expansion-results.md
[projects]: https://github.com/pilifs/in-the-loop/tree/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects
[ctrl]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/spring-05-data/controls.manifest.json
[direct]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/jvm_witness.rs
[wire]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/python/jvmcontract_io.py
[nativebatch]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/batch.rs
[selectors]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/tools/targets/native_selectors.py
[intervals]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/tools/targets/interval_cover.py
[regdata]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/spring-05-data/checks/registration.json
[first]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/tools/project_first_evidence.py
[b18]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/18-jvmcontract-enhancements-results.md#before-and-after
[b10]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/in-the-loop-lean-kernel-check-brief-results.md
[b11]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/in-the-loop-lean-live-hardening-5-brief-results.md
[trust]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/lean/foundational-v1.json
[wordgen]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/proof-follow-ups/stripe_lean.py
[murmur]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/benchmark/beyond-jbmc/extended/murmur-stream.lean-recipe.json
[bridge]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/formal-verification-opportunities/codec_lean_source.py
[binding]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/python/lean_application.py
[lucene]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/benchmark/beyond-jbmc/wire/WireRecords.lean
[d01job]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/results/2026/12/15/20261215-032603-spring-05-data-contr-d01-5b700b85/result.json
[d07job]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/results/2026/12/15/20261215-032603-spring-05-data-contr-d07-361a8cd6/result.json
[backlog]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/briefs/accepted/proof-backlog-stages-2-3.md
[rustwire]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/proof_wire.rs
[parent]: registered-schedule-checks.md

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "boolean-predicates-and-word-lemmas",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "commissioned"
    },
    "predecessor": null,
    "queueName": "boolean-predicates-and-word-lemmas",
    "revision": 1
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
      "continue": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "continueInline": false,
      "first": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, inventory/doc drift (`lib/tests/costs.json`, `ARCHITECTURE.md`), or unmet brief requirements in this single cycle without stalling landing:\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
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
      "holdAfter": "yes",
      "kind": "product",
      "memory": "20G",
      "placement": {
        "other": "boot-u06-u10-json-conversion",
        "position": "before"
      },
      "workspace": "foundation-domain-streams"
    },
    "launchArgs": {},
    "origins": {
      "aimsToUnblock": "built-in",
      "client": "front matter",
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
      "holdAfter": "front matter",
      "kind": "front matter",
      "memory": "built-in",
      "model": "front matter",
      "prompt": "kind product",
      "proofMode": "front matter",
      "review": "front matter",
      "reviewClient": "front matter",
      "reviewCompactAt": "kind product",
      "reviewContinue": "built-in",
      "reviewCycles": "front matter",
      "reviewEffort": "review override",
      "reviewFirst": "built-in",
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
        "effort": "high",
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

- **Brief ID:** `boolean-predicates-and-word-lemmas` · **Revision:** `1` · **Record kind:** `runnable`
- **Definition SHA-256:** `d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `86847ade2a467fc6b16675a4713a1ecdac76fc50`

Domain run boolean-predicates-and-word-lemmas landed at 86847ade2a467fc6b16675a4713a1ecdac76fc50.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | agy / gemini-4-carbon (high) | `9a057f35-c19` | $53.52 | `86847ade2a46` |
| review | 1 | original | established | codex / gpt-6.3-astra (max) | `c88146a7-11c` | $43.16 | `86847ade2a46` |
| final | 1 | original | established | agy / gemini-4-carbon (high) | `9a057f35-c19` | $7.15 | `86847ade2a46` |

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
| 2026-12-20T22:21:13Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Items 1-2 of registered-schedule-checks split into their own shorter brief to run next; domain on agy Carbon high, review on Codex Astra 6.3… |
| 2026-12-21T05:11:39Z | 1 → 1 | review-notes | boolean-predicates-and-word-lemmas-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from boolean-predicates-and-word-lemmas-review |
| 2026-12-21T05:32:05Z | 1 → 1 | review-notes | boolean-predicates-and-word-lemmas-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from boolean-predicates-and-word-lemmas-review |
| 2026-12-21T05:56:19Z | 1 → 1 | result-recorded | brief_queue.py | result-recorded | Landed boolean-predicates-and-word-lemmas at 86847ade2a467fc6b16675a4713a1ecdac76fc50 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-21T05:11:39Z",
      "causalOrder": [
        "2026-12-21T05:11:39Z",
        "review-notes-boolean-predicates-and-word-lemmas-review-69fd9cefe868"
      ],
      "eventId": "review-notes-boolean-predicates-and-word-lemmas-review-69fd9cefe868",
      "kind": "review-notes",
      "reviewRun": "boolean-predicates-and-word-lemmas-review",
      "sha256": "69fd9cefe86866779eef9428272dc0fa7a70e73461ff477d97cf52af35fda524",
      "text": "## Review & Fixer Notes\n\nReviewed `d222e8b57aab..fc611b153ae0` against the prepared brief and collector `af9bd105a471`. Both Spring assessments in each mode retain their original verdicts. Murmur retains 17 checked declarations and two qualified Java sides. Lucene retains five checked declarations with Java correspondence open.\n\n### Fixes applied\n\n- `qvktmypvrsok` / `4eeff7a5c6ae` bound the Lucene calculus archive to the named WireRecords module and the shared WordLemmas digest. Covered v1 compatibility, a stale import and both registered v2 recipes. Moved bridge generation into the tool-tier test.\n- `tpxxuwswzzwr` / `6b264c87df36` fixed a reproduced JAR manifest substitution that changed the Boolean answer. Replay now verifies observed file providers, process completion, the caller and JDK identity, and preserves existing per-call directories. The Python reader checks the target and loaded origin.\n- `msmpyuloknuv` / `61517d48e21b` fixed Boolean archive readback against the JDK release record and checked caller digests, interface flags and typed selector rows. Refused ambiguous leading-zero guards, invalid batch timings, unversioned batch items and substituted interval targets or assertions.\n- `uoysmvtkwoxz` / `410cbc28b090` checked registered provider positions, control source isolation, agreement fields and typed native witnesses. Updated the test inventory and project guide.\n- `okyrkplwvnmr` / `2412c433b5d5` corrected the [results](../../llm-dlc/loops/boolean-predicates-and-word-lemmas-results.md), including step versus job durations, classpath counts, the 96 + 96 + 96 + 24 integer cases and the scope of the negative controls.\n\nAll 131 targeted Python tests and 12 Rust tests passed, including the live CLI and archived Boolean refutation. Cost estimate, tag and lint passed. All 192 targets in the earlier changed-test selection passed, but its receipt `009ee066c1e7` was incomplete because I continued editing during execution. The targeted checks ran separately on stable inputs. Verified 208 historical selector records (13,739 rows), 114 collector outputs and 117 relative links. Requalified eight Spring sides, reopened both Lean assessments and matched all six staged Markdown renderings byte for byte.\n\n### Notes / follow-ups\n\n- The original jobs cover the prepared sources named in the results. No new proof jobs ran during review. The first controls job `fe360d52` failed in the harness and the corrected job `6f57b3ab` passed. The measurements precede these review fixes.\n- `lib/src/jvm_witness.rs` checks file-backed class loads on JDK 9 and later. JDK 8 exposes only the owner’s code source on this path. Keep the project workflow on a JVM with class-load logging until dependency origins can be checked there too.\n- `llm-dlc/tools/project_formal_predicate.py` checks the source, upstream method references and observed providers. A reviewer still needs to confirm that the oracle is independent. D01 uses a real map lookup and D07 checks nested script data.\n- `verification/experiments/boolean-predicates-and-word-lemmas/lucene_word_lemmas_controls.py` uses synthetic model records to isolate the stale archive and wrong-algorithm refusals. The successful theorem counts come from the two Lean jobs. The single-record suffix and arbitrary-sequence Java obligations remain open in `lib/python/lean_application.py`.\n- For `llm-dlc/tools/test_project_plan.py`, use the test runner’s isolated environment. Direct runs inherited event settings, and setting `JVMCONTRACT` globally also triggered a subprocess mock in the retained-JAR test. All 31 tests passed in isolation with the live binary scoped to the proof-output suite."
    },
    {
      "at": "2026-12-21T05:32:05Z",
      "causalOrder": [
        "2026-12-21T05:32:05Z",
        "review-notes-boolean-predicates-and-word-lemmas-review-d0f425f4bc1d"
      ],
      "eventId": "review-notes-boolean-predicates-and-word-lemmas-review-d0f425f4bc1d",
      "kind": "review-notes",
      "reviewRun": "boolean-predicates-and-word-lemmas-review",
      "sha256": "d0f425f4bc1dae45e4beee01d89a0380b9fddd3b1faa8ad32b3cd8ab5d5c234a",
      "text": "## Review & Fixer Notes\n\nReviewed `d222e8b57aab..fc611b153ae0` against the prepared definition and collector `af9bd105a471`. This section includes the first pass recorded in `okvxuutxrrts` / `c68b81d2072f` and the final checks.\n\n### Fixes applied\n\n- `qvktmypvrsok` / `4eeff7a5c6ae` bound the Lucene calculus archive to the named WireRecords module and shared WordLemmas digest. Tested both registered v2 recipes, v1 compatibility and a stale import. Moved bridge generation into the tool tier.\n- `tpxxuwswzzwr` / `6b264c87df36` fixed a JAR manifest substitution that changed a Boolean answer. Replay checks file providers, process completion, caller and JDK identity, and preserves pre-existing call directories. The Python reader verifies the target and loaded origin.\n- `msmpyuloknuv` / `61517d48e21b` matched archived JVM evidence to the signed input, entry digest, interface flag, JDK version and dependencies. Rejected ambiguous leading-zero guards, invalid batch timings, unversioned items and substituted interval claims.\n- `uoysmvtkwoxz` / `410cbc28b090` checked provider positions, control source isolation, agreement fields and typed native witnesses. Updated the project guide and test inventory.\n- `okyrkplwvnmr` / `2412c433b5d5` corrected the [results](../../llm-dlc/loops/boolean-predicates-and-word-lemmas-results.md), including step and job durations, classpath counts, the 96 + 96 + 96 + 24 integer cases and the scope of the negative controls.\n- `uxspvsxztnrl` / `fde8fb51725e` fixed selector specialization accepting `(I)I` for a Boolean member. The emitter resolves the int overload once and checks the exact descriptor before writing bytecode. Three Rust batch tests, the cross-language CLI test, 12 emit-only checks and two JVM replays at the signed endpoints passed.\n- `svmtlszzxlxv` / `998ed0df2303` checked live partition types and made both publishers verify each retained batch item's version, target, exit, assumptions and status. An assumed or contracted gap cannot establish strict coverage. Added two unit tests and refreshed the inventory and architecture guide. All 102 targeted Python tests passed. Four unchanged specialized Spring sides qualified and all 32 altered copies were rejected.\n\n### Verification\n\nThe first pass verified 131 targeted Python tests, 12 Rust tests and three durable brief checks. Its broader receipt `009ee066c1e7` was incomplete because edits continued during execution. The stable rerun of `python3 lib/tools/test_costs.py run --changed --from d222e8b57aab --python-jobs 6` produced clean receipt `01e4ded410b14c9691da92985810cff4` on the tree of `998ed0df2303`. All 244 selections passed with 4,790 tests executed, 25 skipped and no retries. The six skipped Python tests passed separately using `lib/target/test-fast/jvmcontract`. The other 19 skips were proof-tier Rust tests. Cost estimate, tag and lint passed.\n\nAll 208 historical integer-selector records (13,739 rows) kept their dispositions. The 312 example 345 summaries matched their guard sets. Verified the digests and sizes of 114 collector outputs and checked 117 relative links. All eight Spring sides matched on requalification and all six staged Markdown reviews matched byte for byte. Reopened the Lean receipts with the same frozen lemmas and trust policy. Murmur retains 17/17 declarations and two qualified Java sides. Lucene retains 5/5 mathematical declarations.\n\n### Notes / follow-ups\n\n- The original jobs and timings cover the prepared sources named in the results. No proof jobs ran during review. The first controls job `fe360d52` failed in the harness and the corrected job `6f57b3ab` passed.\n- `llm-dlc/tools/project_formal_predicate.py` retains each specialized outcome and the generated classes. The stored native command and full envelope in selector mode cover the separate false control. For independent replay of the specialization's aggregate exit and deployment digest, retain its command and envelope in a future job. The live reader checks the aggregate exit today.\n- `lib/src/jvm_witness.rs` checks file-backed class loads on JDK 9 and later. JDK 8 exposes only the owner's code source on this path. Use a JVM with class-load logging for the project route.\n- Review the control source for semantic independence. `llm-dlc/tools/project_formal_predicate.py` checks registration, upstream method references and observed providers. D01 uses a real map lookup and D07 checks nested script data.\n- `verification/experiments/boolean-predicates-and-word-lemmas/lucene_word_lemmas_controls.py` uses synthetic model records for stale-archive and wrong-algorithm refusals. The Lean jobs supply the theorem counts. The single-record suffix and arbitrary-sequence Java correspondence remain open in `lib/python/lean_application.py`.\n- Use the test runner's isolated environment for `llm-dlc/tools/test_project_plan.py`. Inherited event settings and a global `JVMCONTRACT` interfered with direct runs. All 31 tests passed with the live binary scoped to the proof-output suite."
    }
  ],
  "appliedEvents": {
    "ev-1541025c84d61185": {
      "at": "2026-12-20T22:21:13Z",
      "kind": "created"
    },
    "land-bind-70e3fcdfb267c1": {
      "at": "2026-12-21T05:56:19Z",
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "1-land",
        "70e3fcdfb267c1"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-89a301e2d8e0fc": {
      "at": "2026-12-21T05:56:19Z",
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "1-land",
        "89a301e2d8e0fc"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-8e4ff200dd524c": {
      "at": "2026-12-21T05:56:19Z",
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "1-land",
        "8e4ff200dd524c"
      ],
      "kind": "runtime-binding"
    },
    "land-res-89a301e2d8e0fc": {
      "at": "2026-12-21T05:56:19Z",
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "land-res-89a301e2d8e0fc"
      ],
      "kind": "result-recorded"
    },
    "land-run-70e3fcdfb267c1": {
      "at": "2026-12-21T05:56:19Z",
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "1-land",
        "70e3fcdfb267c1"
      ],
      "kind": "run-recorded"
    },
    "land-run-89a301e2d8e0fc": {
      "at": "2026-12-21T05:56:19Z",
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "1-land",
        "89a301e2d8e0fc"
      ],
      "kind": "run-recorded"
    },
    "land-run-8e4ff200dd524c": {
      "at": "2026-12-21T05:56:19Z",
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "1-land",
        "8e4ff200dd524c"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-3581a139dabec7": {
      "at": "2026-12-21T04:47:51Z",
      "causalOrder": [
        "2026-12-21T04:47:51Z",
        "0-launch",
        "3581a139dabec7"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-996303ad020b7d": {
      "at": "2026-12-21T05:36:35Z",
      "causalOrder": [
        "2026-12-21T05:36:35Z",
        "0-launch",
        "996303ad020b7d"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-c463a3f98cc584": {
      "at": "2026-12-21T02:07:16Z",
      "causalOrder": [
        "2026-12-21T02:07:16Z",
        "0-launch",
        "c463a3f98cc584"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-3581a139dabec7": {
      "at": "2026-12-21T04:47:51Z",
      "causalOrder": [
        "2026-12-21T04:47:51Z",
        "0-launch",
        "3581a139dabec7"
      ],
      "kind": "run-recorded"
    },
    "launch-run-996303ad020b7d": {
      "at": "2026-12-21T05:36:35Z",
      "causalOrder": [
        "2026-12-21T05:36:35Z",
        "0-launch",
        "996303ad020b7d"
      ],
      "kind": "run-recorded"
    },
    "launch-run-c463a3f98cc584": {
      "at": "2026-12-21T02:07:16Z",
      "causalOrder": [
        "2026-12-21T02:07:16Z",
        "0-launch",
        "c463a3f98cc584"
      ],
      "kind": "run-recorded"
    },
    "review-notes-boolean-predicates-and-word-lemmas-review-69fd9cefe868": {
      "at": "2026-12-21T05:11:39Z",
      "causalOrder": [
        "2026-12-21T05:11:39Z",
        "review-notes-boolean-predicates-and-word-lemmas-review-69fd9cefe868"
      ],
      "kind": "annotation"
    },
    "review-notes-boolean-predicates-and-word-lemmas-review-d0f425f4bc1d": {
      "at": "2026-12-21T05:32:05Z",
      "causalOrder": [
        "2026-12-21T05:32:05Z",
        "review-notes-boolean-predicates-and-word-lemmas-review-d0f425f4bc1d"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "boolean-predicates-and-word-lemmas",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-20T22:21:13Z",
      "changes": [],
      "eventId": "ev-1541025c84d61185",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Items 1-2 of registered-schedule-checks split into their own shorter brief to run next; domain on agy Carbon high, review on Codex Astra 6.3 max; the queue holds after it."
    },
    {
      "actor": "boolean-predicates-and-word-lemmas-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-21T05:11:39Z",
      "causalOrder": [
        "2026-12-21T05:11:39Z",
        "review-notes-boolean-predicates-and-word-lemmas-review-69fd9cefe868"
      ],
      "changes": [],
      "eventId": "review-notes-boolean-predicates-and-word-lemmas-review-69fd9cefe868",
      "eventRef": "boolean-predicates-and-word-lemmas-review",
      "kind": "review-notes",
      "newDefinitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "newRevision": 1,
      "priorDefinitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "priorRevision": 1,
      "reason": "Recorded pre-landing review & fixer notes from boolean-predicates-and-word-lemmas-review"
    },
    {
      "actor": "boolean-predicates-and-word-lemmas-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-21T05:32:05Z",
      "causalOrder": [
        "2026-12-21T05:32:05Z",
        "review-notes-boolean-predicates-and-word-lemmas-review-d0f425f4bc1d"
      ],
      "changes": [],
      "eventId": "review-notes-boolean-predicates-and-word-lemmas-review-d0f425f4bc1d",
      "eventRef": "boolean-predicates-and-word-lemmas-review",
      "kind": "review-notes",
      "newDefinitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "newRevision": 1,
      "priorDefinitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "priorRevision": 1,
      "reason": "Recorded pre-landing review & fixer notes from boolean-predicates-and-word-lemmas-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-21T05:56:19Z",
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "land-res-89a301e2d8e0fc"
      ],
      "changes": [],
      "eventId": "land-res-89a301e2d8e0fc",
      "eventRef": "land-res-89a301e2d8e0fc",
      "kind": "result-recorded",
      "newDefinitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "newRevision": 1,
      "priorDefinitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "priorRevision": 1,
      "reason": "Landed boolean-predicates-and-word-lemmas at 86847ade2a467fc6b16675a4713a1ecdac76fc50"
    }
  ],
  "definitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-21T05:56:19Z",
        "land-res-89a301e2d8e0fc"
      ],
      "consumedRevision": [
        "2026-12-21T05:56:19Z",
        "land-res-89a301e2d8e0fc"
      ],
      "publicationState": [
        "2026-12-21T05:56:19Z",
        "land-res-89a301e2d8e0fc"
      ],
      "resultRevision": [
        "2026-12-21T05:56:19Z",
        "land-res-89a301e2d8e0fc"
      ],
      "status": [
        "2026-12-21T05:56:19Z",
        "land-res-89a301e2d8e0fc"
      ],
      "summary": [
        "2026-12-21T05:56:19Z",
        "land-res-89a301e2d8e0fc"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
    "consumedRevision": 1,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "86847ade2a467fc6b16675a4713a1ecdac76fc50",
    "scope": null,
    "status": "completed",
    "summary": "Domain run boolean-predicates-and-word-lemmas landed at 86847ade2a467fc6b16675a4713a1ecdac76fc50."
  },
  "runs": [
    {
      "at": "2026-12-21T05:56:19Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "ztkwvrlstpwryqvvqzlqlkqwrssnlloo",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "1-land",
        "89a301e2d8e0fc"
      ],
      "client": "agy",
      "definitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "effort": "high",
      "endedAt": "2026-12-21T04:47:04Z",
      "eventId": "land-run-89a301e2d8e0fc",
      "landedRevision": "86847ade2a467fc6b16675a4713a1ecdac76fc50",
      "model": "gemini-4-carbon",
      "phase": "domain",
      "runId": "boolean-predicates-and-word-lemmas",
      "session": "9a057f35-c194-4906-bc67-6470f826665b",
      "startedAt": "2026-12-21T02:07:16Z",
      "status": "established",
      "usage": {
        "source": "single-boolean-predicates-and-word-lemmas/turns.jsonl",
        "unknownTurns": 0,
        "usd": 53.5245
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-21T05:56:19Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "orynlxyswpmxvpyotzqokzyxwsxuqmsn",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "1-land",
        "8e4ff200dd524c"
      ],
      "client": "codex",
      "definitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "effort": "max",
      "endedAt": "2026-12-21T05:35:55Z",
      "eventId": "land-run-8e4ff200dd524c",
      "landedRevision": "86847ade2a467fc6b16675a4713a1ecdac76fc50",
      "model": "gpt-6.3-astra",
      "phase": "review",
      "runId": "boolean-predicates-and-word-lemmas-review",
      "session": "c88146a7-11cb-481d-bd5b-2c9ac27d2cd5",
      "startedAt": "2026-12-21T04:47:51Z",
      "status": "established",
      "usage": {
        "source": "single-boolean-predicates-and-word-lemmas-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 43.1633
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-21T05:56:19Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "krkxvrwnwzymmmssonulxyllykzrnnuu",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "1-land",
        "70e3fcdfb267c1"
      ],
      "client": "agy",
      "definitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "effort": "high",
      "endedAt": "2026-12-21T05:55:26Z",
      "eventId": "land-run-70e3fcdfb267c1",
      "landedRevision": "86847ade2a467fc6b16675a4713a1ecdac76fc50",
      "model": "gemini-4-carbon",
      "phase": "final",
      "runId": "boolean-predicates-and-word-lemmas-final",
      "session": "9a057f35-c194-4906-bc67-6470f826665b",
      "startedAt": "2026-12-21T05:36:35Z",
      "status": "established",
      "usage": {
        "source": "single-boolean-predicates-and-word-lemmas-final/turns.jsonl",
        "unknownTurns": 0,
        "usd": 7.1461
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
      "at": "2026-12-21T05:56:19Z",
      "attempt": 1,
      "baseRevision": "ztkwvrlstpwryqvvqzlqlkqwrssnlloo",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "1-land",
        "89a301e2d8e0fc"
      ],
      "client": "agy",
      "definitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "effort": "high",
      "eventId": "land-bind-89a301e2d8e0fc",
      "handover": {
        "basis": "the usage of its last model call",
        "compactedSince": false,
        "contextTokens": 387869,
        "did": "nothing",
        "session": "9a057f35-c194-4906-bc67-6470f826665b",
        "setting": "compact",
        "threshold": 450000,
        "why": "387,869 tokens of context, under the 450,000 of handoverCompactAt"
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
      "landedRevision": "86847ade2a467fc6b16675a4713a1ecdac76fc50",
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
      "revision": 1,
      "run": "boolean-predicates-and-word-lemmas",
      "selectionRule": "previous",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-21T05:56:19Z",
      "attempt": 1,
      "baseRevision": "orynlxyswpmxvpyotzqokzyxwsxuqmsn",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "1-land",
        "8e4ff200dd524c"
      ],
      "client": "codex",
      "definitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "effort": "max",
      "eventId": "land-bind-8e4ff200dd524c",
      "handover": {
        "basis": "the usage of its last model call",
        "compactedSince": false,
        "contextTokens": 54517,
        "did": "nothing",
        "session": "c88146a7-11cb-481d-bd5b-2c9ac27d2cd5",
        "setting": "compact",
        "threshold": 450000,
        "why": "54,517 tokens of context, under the 450,000 of handoverCompactAt"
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
      "landedRevision": "86847ade2a467fc6b16675a4713a1ecdac76fc50",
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
      "revision": 1,
      "run": "boolean-predicates-and-word-lemmas-review",
      "selectionRule": "previous",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-21T05:56:19Z",
      "attempt": 1,
      "baseRevision": "krkxvrwnwzymmmssonulxyllykzrnnuu",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-21T05:56:19Z",
        "1-land",
        "70e3fcdfb267c1"
      ],
      "client": "agy",
      "definitionSha256": "d033eb0cb38a2b2d5b34a52d766bfc206bb83fce91993f6f3b99b3627c016819",
      "effort": "high",
      "eventId": "land-bind-70e3fcdfb267c1",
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
      "landedRevision": "86847ade2a467fc6b16675a4713a1ecdac76fc50",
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
      "revision": 1,
      "run": "boolean-predicates-and-word-lemmas-final",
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
