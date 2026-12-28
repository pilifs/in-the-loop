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

**Status:** `open` · **Publication:** `pending-publication`

Not yet executed.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | running | codex / gpt-6.3-astra (max) | `8fc25f3f-0de` | unknown | `lslkksqvksyx` |
| review | 1 | original | running | agy / gemini-4-neon (xhigh) | `3043df40-202` | unknown | `qkzqvrwxlxkl` |
| final | 1 | original | running | codex / gpt-6.3-astra (max) | `8fc25f3f-0de` | unknown | `mzxklyskytup` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | running | new | phase-start | `8fc25f3f-0dea-46c9-ab39-585bbb80769a` | — |
| review | running | previous | phase-start | `3043df40-202d-42f0-bc44-71add61ebdeb` | — |
| final | running | fixed | phase-start | `8fc25f3f-0dea-46c9-ab39-585bbb80769a` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-27T23:38:19Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | The user asked for this brief first, in a new session and workspace, with ten cycles and an open ending. |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [],
  "appliedEvents": {
    "ev-62cf2bfe34a6af46": {
      "at": "2026-12-27T23:38:19Z",
      "kind": "created"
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
    }
  ],
  "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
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
  "runs": [
    {
      "at": "2026-12-27T23:39:52Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "lslkksqvksyxoqvmurwqnnlxktksrxuy",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-27T23:39:52Z",
        "0-launch",
        "2f34efe3d4a608"
      ],
      "client": "codex",
      "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "effort": "max",
      "eventId": "launch-run-2f34efe3d4a608",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "runId": "pairs-adoption",
      "session": "8fc25f3f-0dea-46c9-ab39-585bbb80769a",
      "startedAt": "2026-12-27T23:39:52Z",
      "status": "running",
      "workspace": "pairs-adoption"
    },
    {
      "at": "2026-12-28T04:03:02Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "qkzqvrwxlxklppkxooopuupqzxmqwosw",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-28T04:03:02Z",
        "0-launch",
        "8bd4b293d0047d"
      ],
      "client": "agy",
      "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "effort": "xhigh",
      "eventId": "launch-run-8bd4b293d0047d",
      "model": "gemini-4-neon",
      "phase": "review",
      "runId": "pairs-adoption-review",
      "session": "3043df40-202d-42f0-bc44-71add61ebdeb",
      "startedAt": "2026-12-28T04:03:02Z",
      "status": "running",
      "workspace": "pairs-adoption"
    },
    {
      "at": "2026-12-28T04:31:11Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "mzxklyskytupvwuyqppkunzvtykrtlyq",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-28T04:31:11Z",
        "0-launch",
        "d1ee7a7ade6628"
      ],
      "client": "codex",
      "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "effort": "max",
      "eventId": "launch-run-d1ee7a7ade6628",
      "model": "gpt-6.3-astra",
      "phase": "final",
      "runId": "pairs-adoption-final",
      "session": "8fc25f3f-0dea-46c9-ab39-585bbb80769a",
      "startedAt": "2026-12-28T04:31:11Z",
      "status": "running",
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
      "at": "2026-12-27T23:39:52Z",
      "attempt": 1,
      "baseRevision": "lslkksqvksyxoqvmurwqnnlxktksrxuy",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-27T23:39:52Z",
        "0-launch",
        "2f34efe3d4a608"
      ],
      "client": "codex",
      "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "effort": "max",
      "eventId": "launch-bind-2f34efe3d4a608",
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
      "state": "running",
      "workspace": "pairs-adoption"
    },
    {
      "at": "2026-12-28T04:03:02Z",
      "attempt": 1,
      "baseRevision": "qkzqvrwxlxklppkxooopuupqzxmqwosw",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-28T04:03:02Z",
        "0-launch",
        "8bd4b293d0047d"
      ],
      "client": "agy",
      "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "effort": "xhigh",
      "eventId": "launch-bind-8bd4b293d0047d",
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
      "state": "running",
      "workspace": "pairs-adoption"
    },
    {
      "at": "2026-12-28T04:31:11Z",
      "attempt": 1,
      "baseRevision": "mzxklyskytupvwuyqppkunzvtykrtlyq",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-28T04:31:11Z",
        "0-launch",
        "d1ee7a7ade6628"
      ],
      "client": "codex",
      "definitionSha256": "88c11ab1e4f63d82af8c0c717579993290ef9fa2a46380f60538bc0c2c873418",
      "effort": "max",
      "eventId": "launch-bind-d1ee7a7ade6628",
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
      "state": "running",
      "workspace": "pairs-adoption"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
