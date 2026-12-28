---
format: durable-brief/v1
briefId: pairs-adoption
revision: 1
definitionSha256: 88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418
predecessor: null
recordKind: runnable
---

You own the complete implementation and adoption of this plan:

/home/filip/code/planning/domains/efficiency/plans/pairs-adoption.md

All five adoption decisions are approved. Work across as many cycles as necessary, with one coordinated cutover and no staged rollout.

This is a direct assignment outside the normal queue. Coordinate with the Migration work, preserve existing authority boundaries, and carry the work through implementation, verification, adoption and retirement.

Exercise principal-level judgment. Return to me for consequential operational decisions or genuine blockers. Keep working until the complete outcome is demonstrated.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "pairs-adoption",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "commissioned"
    },
    "predecessor": null,
    "queueName": "pairs-adoption",
    "revision": 1
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to build out the capabilities in {brief}. It is critical that we streamline our capabilities to get ahead of migration. Use your judgment fully to make decisions, no need to ask about anything, we will review after.",
      "continueInline": true,
      "first": "Build out the capabilities in {brief}. It is critical that we streamline our capabilities to get ahead of migration. Use your judgment fully to make decisions, no need to ask about anything, we will review after.",
      "firstInline": true,
      "inlineContinue": "Continue to build out the capabilities in {brief}. It is critical that we streamline our capabilities to get ahead of migration. Use your judgment fully to make decisions, no need to ask about anything, we will review after.",
      "inlineFirst": "Build out the capabilities in {brief}. It is critical that we streamline our capabilities to get ahead of migration. Use your judgment fully to make decisions, no need to ask about anything, we will review after.",
      "placeholders": [
        "brief"
      ],
      "templateName": "verbatim",
      "templatePath": "llm-dlc/loops/domain-prompt-verbatim.md",
      "templateSha256": null
    },
    "review": {
      "continue": "For changed factory behavior check the [strategy for each claim](../regressions/README.md#choose-a-strategy) and any remaining gap.\n\nCheck `python3 factory test escapes --changed --from {base}`. Before fixing a defect preserve its first failure and `{head}` in `llm-dlc/regressions/` as its README explains. Include one top-level `- Escapes ` line with IDs, exact guards run and open gaps, or `- Escapes none` for no defect. Use the review-notes annotation for a durable brief.\n\nContinue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "continueInline": false,
      "first": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\nLook up prior lessons with `python3 factory test escapes --changed --from {base}`. Before fixing a defect, preserve the first failure and reviewed head `{head}` using `llm-dlc/regressions/README.md`. Add a sighting for the same fault. Check the failing example and a clean control, or name the owner and next check for the gap.\n\nFor changed factory behavior check the [strategy for each claim](../regressions/README.md#choose-a-strategy). Verify a saved case or a precise blocker with a named test. Check which effects still need real evidence.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the quick tests and saved replays once over the whole series.** When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base}`. Fix a failure these commits caused, or note it when the fix is uncertain. Don't add `--slow`. The user decides when the slower tests run, after the landing. Say in your report that they haven't run. Then read `python3 lib/tools/replay.py review --from {base}`. It lists replays that differ, answers that were accepted as right with their reasons, and removed tests. Check each reason.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Add one top-level line starting `- Escapes ` followed by the record IDs, exact guards run and open gaps. Use `- Escapes none` for a review with no defect, including a harmless refactor. For a durable brief use the review-notes annotation.\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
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
      "templateSha256": "793d241364b9147056dda63cc1b2a0a708acfd169a38b00e58be1281f26a6935"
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
            "client": "codex",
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
      "kindsSha256": "751825ae59254307688a69ae552f1141fd76a0e2d0f60e2ddace8564552c43cb"
    },
    "execution": {
      "aimsToUnblock": [],
      "cycles": "10",
      "earlySetup": "no",
      "ending": "open",
      "holdAfter": "no",
      "kind": "product",
      "memory": "20G",
      "placement": {
        "other": null,
        "position": "first"
      },
      "workspace": "pairs-adoption"
    },
    "launchArgs": {},
    "origins": {
      "client": "front matter",
      "continue": "front matter",
      "cycles": "front matter",
      "earlySetup": "built-in",
      "effort": "front matter",
      "ending": "front matter",
      "first": "front matter",
      "handover": "kind product",
      "handoverCompactAt": "kind product",
      "holdAfter": "built-in",
      "kind": "front matter",
      "memory": "built-in",
      "model": "front matter",
      "prompt": "front matter",
      "proofMode": "kind product",
      "review": "front matter",
      "reviewClient": "front matter",
      "reviewCompactAt": "kind product",
      "reviewContinue": "built-in",
      "reviewCycles": "kind product",
      "reviewEffort": "front matter",
      "reviewFirst": "built-in",
      "reviewHandover": "kind product",
      "reviewSession": "kind product",
      "session": "front matter",
      "setup": "front matter",
      "setupClient": "built-in",
      "setupContinue": "built-in",
      "setupEffort": "kind product",
      "setupFirst": "built-in",
      "workspace": "front matter"
    },
    "phases": {
      "domain": {
        "client": "codex",
        "effort": "max",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "450k",
        "model": "gpt-6.3-astra",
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
        "client": "claude",
        "effort": "high",
        "enabled": false,
        "model": "none"
      }
    },
    "requestedEnvelope": {
      "cycles": 10,
      "memory": "20G",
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

- **Brief ID:** `pairs-adoption` · **Revision:** `1` · **Record kind:** `runnable`
- **Definition SHA-256:** `88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `c4a9599e60257aa36eb2ee23625429a526bc3507`

Domain run pairs-adoption landed at c4a9599e60257aa36eb2ee23625429a526bc3507.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | codex / gpt-6.3-astra (max) | `8fc25f3f-0de` | $186.75 | `c4a9599e6025` |
| review | 1 | original | established | agy / gemini-4-neon (xhigh) | `3043df40-202` | $8.73 | `c4a9599e6025` |
| final | 1 | original | established | codex / gpt-6.3-astra (max) | `8fc25f3f-0de` | $8.36 | `c4a9599e6025` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | new | phase-start | `8fc25f3f-0dea-46c9-ab39-585bbb80769a` | — |
| review | completed | previous | phase-start | `3043df40-202d-42f0-bc44-71add61ebdeb` | — |
| final | completed | fixed | phase-start | `8fc25f3f-0dea-46c9-ab39-585bbb80769a` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-27T23:38:19Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | The user asked for this brief first, in a new session and workspace, with ten cycles and an open ending. |
| 2026-12-28T04:27:10Z | 1 → 1 | review-notes | pairs-adoption-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from pairs-adoption-review |
| 2026-12-28T06:14:35Z | 1 → 1 | result-recorded | brief_queue.py | result-recorded | Landed pairs-adoption at c4a9599e60257aa36eb2ee23625429a526bc3507 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-28T04:27:10Z",
      "causalOrder": [
        "2026-12-28T04:27:10Z",
        "review-notes-pairs-adoption-review-5ea03d52b416"
      ],
      "eventId": "review-notes-pairs-adoption-review-5ea03d52b416",
      "kind": "review-notes",
      "reviewRun": "pairs-adoption-review",
      "sha256": "5ea03d52b416307ec41a7cb5be1f8fe469f1480a0e2f12562f0164b93ee1dd16",
      "text": "## Review & Fixer Notes\n\n- **Fixes applied:**\n  - `prmpkoos` (`42ecb6669aa6`) + `mqnqsymn` (`cf797bc93002`): Updated `lib/README.md` (`Quick Python preview` summary count `five` -> `seven`, extraction slice `sed -n '/^Quick Python preview/,+4p'` -> `+6p`) after `e993ebfcafb4` (`Quick request`) and `018275ebf156` (`Python worker limit`) added two lines to `quick_tests.show_preview`, causing `+4p` to silently drop `Static discovery` and the redraw/non-permission line. Recorded escape `esc-9fd4bd2b259641ea88789f4001b61556` (first failure `e993ebfcafb4`, reviewed head `6343288588d6`), updated `llm-dlc/regressions/strategies/quick-history.json`, `lib/tests/costs.json`, and `llm-dlc/loops/pairs-adoption-results.md#preview-header-snippet`, and added `lib/tools/test_quick_history.py::Preview.test_the_documented_preview_command_keeps_every_summary_line_before_the_rows`. Reproduced failure on `6343288588d6` in run `8adea9b1e94c49a9ab8f61164c465366`; verified pass in run `171b97216c1f4594a939b27e02a20aed` (21/21 quick tests, 5 >0.2 s filtered).\n  - `rvwltmur` (`a9f80e55bf20`): Completed `2ac91398d83a`'s long managed scratch path adaptation in `factory/test_pairs_provider.py::Provider.setUp` by falling back to `~/.cache/in-the-loop/tmp` when `Path(tempfile.gettempdir()).resolve() / \"tmp12345678\" / \"board.sock\"` exceeds Linux's 107-byte `AF_UNIX` path limit (127 bytes under the 77-byte managed `TMPDIR` + `test_costs.py`'s `own/tmp`, which caused 6/8 socket tests to fail in run `46470b48647847aea75c66ef636b9b6d`). Verified 8/8 passing in run `3c59ad77c4fc4c3481a9d928ed23f6e3` plus a short-`TMPDIR` `unittest` control.\n  - Whole-series verification on `f9692301d1536257c5e20b2296e0e931c705f439..a9f80e55bf20`: `python3 lib/tools/test_costs.py run --changed --from f9692301d1536257c5e20b2296e0e931c705f439` (run `cce40db6af204b3680d4e6217bfdbc7a`) passed 318/319 targets (3,325 executed, 13 skipped), 240/240 saved replays across 48 components, `cargo test --test tiers` (2/2), and 69/69 planned defect guards (9 time-filtered); the single failure is pre-existing and out of scope (below). `python3 lib/tools/replay.py review --from f9692301d153` confirmed 240/240 matching replays with no differing, accepted, or removed replay cases. `python3 factory test compare` on `esc-9fd4bd2b259641ea88789f4001b61556`, `esc-9eba725e36714482a2ac8c53eddd9db3`, `esc-ffc78cbb67e24af39b40cfd9692a168b`, and `esc-4fff77ff516b4b49ac58d979228c8077` matched all 4 guards with 0 needing work. `test_costs.py lint`, `doc_links.py --from f9692301d153`, `retired.py check`, and live `agent_client.py instructions --client claude|agy|codex` all passed with 0 errors. **The slower test suite (`--slow`) has not run**; the user decides when to run it after landing.\n- **Notes / follow-ups:**\n  - `lib/README.md` is in `verification/experiments/pairs-adoption/reader_pins.py::SOURCES`, so fixing the preview `sed` offset changed its SHA-256 (previously `d1ff020feef7` at `f6069ee76b0b`). Refresh the B2 inventory digest and table in `llm-dlc/loops/pairs-adoption-results.md` on the final pass / integrated revision.\n  - Pre-existing failure in `factory/test_backup.py::Copies.test_the_journals_are_copied_whatever_happens_to_the_rest` (out of scope of `f9692301d153..6343288588d6`, surfaced when drawn for remeasurement in run `cce40db6af204b3680d4e6217bfdbc7a`): commit `9466fe5c61ab` (before `f9692301d153`) caught `sqlite3.Error` inside `factory/services/backup.py::unreadable`, so a missing ledger now reports `\"the writer's ledger\"` before `shrunk()` fails. Left untouched for a separate backup fix.\n  - Pre-existing 107-byte `AF_UNIX` path failure in `factory/test_pair_briefing_provider.py` (out of scope of `f9692301d153..6343288588d6`, not selected by the changed run; standalone check `bf609d523ecc45d2a111b0861348ceb1` failed 6/8 socket tests under the 77-byte managed `TMPDIR`). Left untouched for a separate fixture follow-up.\n  - Open operational confirmations remain with their owners as tracked in `llm-dlc/loops/pairs-adoption-results.md`: `esc-88d71a394af94359826edaf4a5730518` (pre-existing mid-round replaced-owner draft/close gap), `esc-32a9bcd5969d46519d8e8411ee6a08fb` / VF-151 (naturally occurring setup wait), live client reload after merge, coordinated B1/C1/Migration cutover checks, and the post-landing `--slow` suite.\n- Escapes esc-9fd4bd2b259641ea88789f4001b61556 · lib/tools/test_quick_history.py::Preview.test_the_documented_preview_command_keeps_every_summary_line_before_the_rows reproduced on 6343288588d6 (run 8adea9b1e94c49a9ab8f61164c465366) and matched on a9f80e55bf20 (runs 171b97216c1f4594a939b27e02a20aed and cce40db6af204b3680d4e6217bfdbc7a) · open gap: refresh the B2 source inventory pin for lib/README.md on the final pass (pre-existing open operational confirmations remain with their owners in Notes)"
    }
  ],
  "appliedEvents": {
    "ev-62cf2bfe34a6af46": {
      "at": "2026-12-27T23:38:19Z",
      "kind": "created"
    },
    "land-bind-28c4f70345c7af": {
      "at": "2026-12-28T06:14:35Z",
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "1-land",
        "28c4f70345c7af"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-8dfd1fe1430842": {
      "at": "2026-12-28T06:14:35Z",
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "1-land",
        "8dfd1fe1430842"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-ba81454832a639": {
      "at": "2026-12-28T06:14:35Z",
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "1-land",
        "ba81454832a639"
      ],
      "kind": "runtime-binding"
    },
    "land-res-28c4f70345c7af": {
      "at": "2026-12-28T06:14:35Z",
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "land-res-28c4f70345c7af"
      ],
      "kind": "result-recorded"
    },
    "land-run-28c4f70345c7af": {
      "at": "2026-12-28T06:14:35Z",
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "1-land",
        "28c4f70345c7af"
      ],
      "kind": "run-recorded"
    },
    "land-run-8dfd1fe1430842": {
      "at": "2026-12-28T06:14:35Z",
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "1-land",
        "8dfd1fe1430842"
      ],
      "kind": "run-recorded"
    },
    "land-run-ba81454832a639": {
      "at": "2026-12-28T06:14:35Z",
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "1-land",
        "ba81454832a639"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-2f34efe3d4a608": {
      "at": "2026-12-27T23:39:52Z",
      "causalOrder": [
        "2026-12-27T23:39:52Z",
        "0-launch",
        "2f34efe3d4a608"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-8bd4b293d0047d": {
      "at": "2026-12-28T04:03:02Z",
      "causalOrder": [
        "2026-12-28T04:03:02Z",
        "0-launch",
        "8bd4b293d0047d"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-d1ee7a7ade6628": {
      "at": "2026-12-28T04:31:11Z",
      "causalOrder": [
        "2026-12-28T04:31:11Z",
        "0-launch",
        "d1ee7a7ade6628"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-2f34efe3d4a608": {
      "at": "2026-12-27T23:39:52Z",
      "causalOrder": [
        "2026-12-27T23:39:52Z",
        "0-launch",
        "2f34efe3d4a608"
      ],
      "kind": "run-recorded"
    },
    "launch-run-8bd4b293d0047d": {
      "at": "2026-12-28T04:03:02Z",
      "causalOrder": [
        "2026-12-28T04:03:02Z",
        "0-launch",
        "8bd4b293d0047d"
      ],
      "kind": "run-recorded"
    },
    "launch-run-d1ee7a7ade6628": {
      "at": "2026-12-28T04:31:11Z",
      "causalOrder": [
        "2026-12-28T04:31:11Z",
        "0-launch",
        "d1ee7a7ade6628"
      ],
      "kind": "run-recorded"
    },
    "review-notes-pairs-adoption-review-5ea03d52b416": {
      "at": "2026-12-28T04:27:10Z",
      "causalOrder": [
        "2026-12-28T04:27:10Z",
        "review-notes-pairs-adoption-review-5ea03d52b416"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "pairs-adoption",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-27T23:38:19Z",
      "changes": [],
      "eventId": "ev-62cf2bfe34a6af46",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "The user asked for this brief first, in a new session and workspace, with ten cycles and an open ending."
    },
    {
      "actor": "pairs-adoption-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-28T04:27:10Z",
      "causalOrder": [
        "2026-12-28T04:27:10Z",
        "review-notes-pairs-adoption-review-5ea03d52b416"
      ],
      "changes": [],
      "eventId": "review-notes-pairs-adoption-review-5ea03d52b416",
      "eventRef": "pairs-adoption-review",
      "kind": "review-notes",
      "newDefinitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "newRevision": 1,
      "priorDefinitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "priorRevision": 1,
      "reason": "Recorded pre-landing review & fixer notes from pairs-adoption-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-28T06:14:35Z",
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "land-res-28c4f70345c7af"
      ],
      "changes": [],
      "eventId": "land-res-28c4f70345c7af",
      "eventRef": "land-res-28c4f70345c7af",
      "kind": "result-recorded",
      "newDefinitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "newRevision": 1,
      "priorDefinitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "priorRevision": 1,
      "reason": "Landed pairs-adoption at c4a9599e60257aa36eb2ee23625429a526bc3507"
    }
  ],
  "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-28T06:14:35Z",
        "land-res-28c4f70345c7af"
      ],
      "consumedRevision": [
        "2026-12-28T06:14:35Z",
        "land-res-28c4f70345c7af"
      ],
      "publicationState": [
        "2026-12-28T06:14:35Z",
        "land-res-28c4f70345c7af"
      ],
      "resultRevision": [
        "2026-12-28T06:14:35Z",
        "land-res-28c4f70345c7af"
      ],
      "status": [
        "2026-12-28T06:14:35Z",
        "land-res-28c4f70345c7af"
      ],
      "summary": [
        "2026-12-28T06:14:35Z",
        "land-res-28c4f70345c7af"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
    "consumedRevision": 1,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "c4a9599e60257aa36eb2ee23625429a526bc3507",
    "scope": null,
    "status": "completed",
    "summary": "Domain run pairs-adoption landed at c4a9599e60257aa36eb2ee23625429a526bc3507."
  },
  "runs": [
    {
      "at": "2026-12-28T06:14:35Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "lslkksqvksyxoqvmurwqnnlxktksrxuy",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "1-land",
        "28c4f70345c7af"
      ],
      "client": "codex",
      "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "effort": "max",
      "endedAt": "2026-12-28T04:02:11Z",
      "eventId": "land-run-28c4f70345c7af",
      "landedRevision": "c4a9599e60257aa36eb2ee23625429a526bc3507",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "runId": "pairs-adoption",
      "session": "8fc25f3f-0dea-46c9-ab39-585bbb80769a",
      "startedAt": "2026-12-27T23:39:52Z",
      "status": "established",
      "usage": {
        "source": "single-pairs-adoption/turns.jsonl",
        "unknownTurns": 0,
        "usd": 186.7489
      },
      "workspace": "pairs-adoption"
    },
    {
      "at": "2026-12-28T06:14:35Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "qkzqvrwxlxklppkxooopuupqzxmqwosw",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "1-land",
        "8dfd1fe1430842"
      ],
      "client": "agy",
      "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "effort": "xhigh",
      "endedAt": "2026-12-28T04:29:41Z",
      "eventId": "land-run-8dfd1fe1430842",
      "landedRevision": "c4a9599e60257aa36eb2ee23625429a526bc3507",
      "model": "gemini-4-neon",
      "phase": "review",
      "runId": "pairs-adoption-review",
      "session": "3043df40-202d-42f0-bc44-71add61ebdeb",
      "startedAt": "2026-12-28T04:03:02Z",
      "status": "established",
      "usage": {
        "source": "single-pairs-adoption-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 8.7282
      },
      "workspace": "pairs-adoption"
    },
    {
      "at": "2026-12-28T06:14:35Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "mzxklyskytupvwuyqppkunzvtykrtlyq",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "1-land",
        "ba81454832a639"
      ],
      "client": "codex",
      "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "effort": "max",
      "endedAt": "2026-12-28T04:48:23Z",
      "eventId": "land-run-ba81454832a639",
      "landedRevision": "c4a9599e60257aa36eb2ee23625429a526bc3507",
      "model": "gpt-6.3-astra",
      "phase": "final",
      "runId": "pairs-adoption-final",
      "session": "8fc25f3f-0dea-46c9-ab39-585bbb80769a",
      "startedAt": "2026-12-28T04:31:11Z",
      "status": "established",
      "usage": {
        "source": "single-pairs-adoption-final/turns.jsonl",
        "unknownTurns": 0,
        "usd": 8.3563
      },
      "workspace": "pairs-adoption"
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
      "at": "2026-12-28T06:14:35Z",
      "attempt": 1,
      "baseRevision": "lslkksqvksyxoqvmurwqnnlxktksrxuy",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "1-land",
        "28c4f70345c7af"
      ],
      "client": "codex",
      "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "effort": "max",
      "eventId": "land-bind-28c4f70345c7af",
      "hostAdmission": {
        "admitted": {
          "cycles": 10,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "10",
          "memory": "20G"
        }
      },
      "landedRevision": "c4a9599e60257aa36eb2ee23625429a526bc3507",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "codex",
        "session": "8fc25f3f-0dea-46c9-ab39-585bbb80769a"
      },
      "revision": 1,
      "run": "pairs-adoption",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "pairs-adoption"
    },
    {
      "at": "2026-12-28T06:14:35Z",
      "attempt": 1,
      "baseRevision": "qkzqvrwxlxklppkxooopuupqzxmqwosw",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "1-land",
        "8dfd1fe1430842"
      ],
      "client": "agy",
      "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "effort": "xhigh",
      "eventId": "land-bind-8dfd1fe1430842",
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
      "landedRevision": "c4a9599e60257aa36eb2ee23625429a526bc3507",
      "model": "gemini-4-neon",
      "phase": "review",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "agy",
        "session": "3043df40-202d-42f0-bc44-71add61ebdeb"
      },
      "revision": 1,
      "run": "pairs-adoption-review",
      "selectionRule": "previous",
      "state": "completed",
      "workspace": "pairs-adoption"
    },
    {
      "at": "2026-12-28T06:14:35Z",
      "attempt": 1,
      "baseRevision": "mzxklyskytupvwuyqppkunzvtykrtlyq",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-28T06:14:35Z",
        "1-land",
        "ba81454832a639"
      ],
      "client": "codex",
      "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "effort": "max",
      "eventId": "land-bind-ba81454832a639",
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
      "landedRevision": "c4a9599e60257aa36eb2ee23625429a526bc3507",
      "model": "gpt-6.3-astra",
      "phase": "final",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/8fc25f3f-0dea-46c9-ab39-585bbb80769a.json",
        "client": "codex",
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "8fc25f3f-0dea-46c9-ab39-585bbb80769a",
        "threadOrConversationId": "01a2b9e0-08bb-7873-a89e-55fb8ffe3594"
      },
      "revision": 1,
      "run": "pairs-adoption-final",
      "selectionRule": "fixed",
      "state": "completed",
      "workspace": "pairs-adoption"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
