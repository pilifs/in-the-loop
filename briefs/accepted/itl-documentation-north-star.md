---
format: durable-brief/v1
briefId: itl-documentation-north-star
revision: 4
definitionSha256: a57e3883a1ce0312e9d60f9c3c7c02b2bbce5d141835bba9c2254ed73dd93dad
predecessor: ef8b62025487b714e9ecf017cf6ae6bfafd5cbc6a5599e1339ea0ccb1839e80c
recordKind: runnable
---

# North star · Make the right guidance easy to find and easy to retire

## Outcome

Implement this renovation across `in-the-loop`. A capable agent in a fresh checkout should discover the right constraint before acting, explain why it applies, and get on with the work. A returning agent should recover the same decision after compaction. A maintainer should be able to change a local command without opening or editing a global design manual.

**Remove the root `ARCHITECTURE.md` entirely.** This explicitly replaces the standing requirement to read and update that file. Leave no stub, symlink, generated replacement or copy of the old document. Write a focused `docs/architecture.md` for enduring architectural principles. Keep unresolved planning work separately in `docs/planning-triage.md` until it can be triaged into the project planning app. Begin agent guidance at `CLAUDE.md` and disclose detail as the task demands.

This is an implementation brief. Deliver the changed repository, exercised safeguards and evidence of what improved. Use judgment on the design and order of the work.

## Starting evidence

Read [itl-documentation-renovation.md](/home/filip/code/in-the-loop/briefs/artifacts/itl-documentation-north-star/itl-documentation-renovation.md) for the audit, concrete examples, proposed checks and acceptance exercises. Use [itl-doc-audit.py](/home/filip/code/in-the-loop/briefs/artifacts/itl-documentation-north-star/itl-doc-audit.py) as a read-only diagnostic. These links resolve from the admitted copy. During intake both files are in `/home/filip/code/in-the-loop/briefs/inbox/manual/itl-documentation-north-star.artifacts/` beside the submission. After admission follow the attached artifact router (`/home/filip/code/in-the-loop/briefs/artifacts/itl-documentation-north-star/README.md`) if needed.

The [reviewed snapshot](https://github.com/pilifs/in-the-loop/tree/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5) had 106,674 bytes before the principal workflow in the root architecture page. Three shared files could require 642,747 bytes of reading before a tool change. The [existing front-page test](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/test_architecture.py#L255-L266) requires more than 30 distinct link targets. Recheck the current tree. The plan provides evidence and starting hypotheses. This brief sets the outcome.

Pin the actual base. Compare it with the candidate using the script from the checkout, passing the script's resolved path and Git revision IDs. With `--loop-review`, pass the pre-removal revision first. The script's report of an absent root page is expected after removal. Inspect incoming references and actual consumers separately. If paths or tools have changed, continue from current evidence.

## The work

### 1. Decide what deserves to survive

Review the entire old file in sections, including the long passages before and between headings. Split mixed paragraphs by purpose. Use a private working list to avoid losing unique decisions or leaving a new permanent inventory.

- **Principles.** Start from a blank page. Explain the few design choices that constrain future implementations, the reason for each and what breaks if violated. Verify candidates such as evidence versus authority, the limits of a qualified claim and private versus publishable records against the code. Distinguish the reusable engine from factory policy. Keep diagrams only where they illuminate a durable relationship.
- **Plans.** Preserve each distinct unresolved proposal, dependency, rollout condition or open question once. Include enough context and a pinned source to recover the reasoning. Separate hypotheses from observed limits. Preserve the reasoning behind unresolved questions even when the answer is unclear. Keep already resolved history with its evidence. Mark the temporary page for removal after transfer or explicit disposition. Keep it outside startup and ordinary feature updates. Do not turn it into a second tracker.
- **Agent rules.** Ask what goes wrong if the sentence disappears. Delete redundant instructions, stale advice and narration. Prefer a reliable guard when there is one. Retain the few permission boundaries and failure conditions that must be seen before action. Route exceptions, recovery and longer explanations from `CLAUDE.md` to their owner at the point of need.
- **Local knowledge.** Preserve hard-won trade-offs, examples, safety assumptions and proof qualifications with the responsible component. Let source, recorded history and existing queries answer mechanical questions. A list of every module, owner or possible future project has no place in the principles page.

### 2. Change what future agents are asked to do

Correct the promotion fallback, trial language, provider defaults and installation guidance identified in the plan where still stale. Shorten the unconditional read. Demonstrate the improvement on fresh-workspace recovery and Gradle readiness with and without a door. Keep independent first and continuation instructions usable.

Find live links, prose mandates, templates, generators, path constants and tests that presume the old file. Include `GEMINI.md`, the workflow guide, `llm-dlc/loops/product-planning-handoff.md`, fixer review, proof routes, `retired.py` and `test_architecture.py`. Retarget each task to its real destination. A question about running a proof belongs with the proof guide. A question about future adoption belongs with planning. Remove obsolete duties instead of swapping filenames.

Protect already admitted work. Inspect digest-bound handoffs before editing. Use the existing versioning or admission mechanism for future inputs and preserve prior bytes. Test old and new consumers. Recheck incoming changes before landing the deletion. Historical citations pinned to the old revision remain valid.

### 3. Make recurring failure cheap to detect

Build a small, fast, offline check for live documentation using the existing tooling. Cover broken local targets and incoming links on moves, including explicit HTML anchors. Validate known generated regions before writers touch them. Exercise role-specific template structure and handoff completeness through the real readers. Preserve the independent ownership checks. Replace link quotas and wording assertions only when their real regression remains detectable.

Demonstrate a compile-time check on a genuine public Rust example and use Rustdoc link checks where applicable. The graph example in the plan is a good candidate. Integrate with the current cost tiers and changed-file workflow. A damaged control should fail clearly. A harmless rewording, new exploratory guide or deliberately partial example should remain possible. Keep style, length, novelty and uncertain references advisory.

Use existing ITL questions, example search and run review where they remove a maintained list. Keep meaningful domain tags and judgment. Avoid building a new catalogue, retrieval service or second template system. Add a short cleanup practice to ordinary review and a lightweight periodic review of recurring drift. Give the reviewer freedom to make no changes.

## Verification

Compare the same tasks on base and candidate. Cover a fresh start and a continuation with realistic fixtures. Use matched conditions for live comparisons when available. Report exactly which exercises were simulated. Observe the first correct action, evidence consulted, wrong turns, extra reads and any loss of authority or recovery information. Treat file sizes as supporting evidence.

| Exercise | What must hold |
|---|---|
| Add a local CLI flag, then change a system guarantee | The local edit stays local. The changed guarantee is explained and enforced where it matters. |
| Resume a pinned plan and start a new one | Both can proceed. Frozen inputs retain their identity. New work has no dependency on the deleted page. |
| Recover a stale shared workspace and queue missing build inputs | Unrelated work survives. The correct Gradle mode and source approval boundary remain clear. |
| Interpret a blocked promotion dry run and an absent public selection | Both stop safely without live publication or a retired fallback. |
| Damage a generated marker, a link and a compilable example in disposable controls | Each applicable check detects its own failure. Valid generated anchors and editorial rephrasing pass. |
| Reopen a proof and locate an unresolved proposal | The proof retains its qualifications. Planning is recoverable without becoming a standing instruction. |

Keep the real client parity checks, including Codex shadowing and Antigravity's separate entry point. Do not introduce a root `AGENTS.md`. Run targeted tests and the relevant lint and build checks. Use the existing job path for heavy work and the normal traced commit workflow.

## Stopping point

Finish when the root file is gone, live routes work without it, the principles and temporary planning pages serve distinct purposes, and routine edits incur less reading and less repeated maintenance. Resolve any lost permission rule, broken attribution or unusable pinned admission before claiming success. Do not stop after a pilot or another assessment.

Use the normal run result to record the base and final revisions, important decisions, before-and-after exercises, checks run, unresolved limitations and the temporary planning page's eventual destination. Keep the report concise. Leave findings conversion, tracker writes, historical rewrites, publication and new scheduled services outside this run. Preserve the freedom to invent a better explanation when the task calls for one.

<!-- brief-artifacts:start -->
## Attached artifacts

Read `briefs/artifacts/itl-documentation-north-star/README.md` from the repository root for the supporting files.

Start with itl-documentation-renovation.md (audit, examples, proposed checks, acceptance exercises); itl-doc-audit.py is a read-only diagnostic.
<!-- brief-artifacts:end -->

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "itl-documentation-north-star",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "ef8b62025487b714e9ecf017cf6ae6bfafd5cbc6a5599e1339ea0ccb1839e80c",
    "queueName": "itl-documentation-north-star",
    "revision": 4
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to build towards the goals described below.\n\nOur last few runs have been very successful. The next one is more focused on hygiene and establishing a foundation of best practices to enable our product to continue to grow in a sustainable way. The {brief} and its companion artifacts describe the opportunity.\n\nThe ability for agents of various types to navigate our project efficiently on the path to completing their tasks is critical to our long-term success. In addition to clean up, I want you to deeply consider how an agent with no previous context is able to execute its intended task as efficiently and safely as possible.\n\nBuild the foundation for clear, concise and efficient operations. Some initial work has already been done to provide direction. Use your judgment to maximize outcomes and value from what you do. Feel free to spin up agents (prefer Sol or Opus on \"medium\" thinking) with various tasks found in the codebase to test navigation paths as needed.",
      "continueInline": true,
      "first": "Build towards the goals described below.\n\nOur last few runs have been very successful. The next one is more focused on hygiene and establishing a foundation of best practices to enable our product to continue to grow in a sustainable way. The {brief} and its companion artifacts describe the opportunity.\n\nThe ability for agents of various types to navigate our project efficiently on the path to completing their tasks is critical to our long-term success. In addition to clean up, I want you to deeply consider how an agent with no previous context is able to execute its intended task as efficiently and safely as possible.\n\nBuild the foundation for clear, concise and efficient operations. Some initial work has already been done to provide direction. Use your judgment to maximize outcomes and value from what you do. Feel free to spin up agents (prefer Sol or Opus on \"medium\" thinking) with various tasks found in the codebase to test navigation paths as needed.",
      "firstInline": true,
      "inlineContinue": "Continue to build towards the goals described below.\n\nOur last few runs have been very successful. The next one is more focused on hygiene and establishing a foundation of best practices to enable our product to continue to grow in a sustainable way. The {brief} and its companion artifacts describe the opportunity.\n\nThe ability for agents of various types to navigate our project efficiently on the path to completing their tasks is critical to our long-term success. In addition to clean up, I want you to deeply consider how an agent with no previous context is able to execute its intended task as efficiently and safely as possible.\n\nBuild the foundation for clear, concise and efficient operations. Some initial work has already been done to provide direction. Use your judgment to maximize outcomes and value from what you do. Feel free to spin up agents (prefer Sol or Opus on \"medium\" thinking) with various tasks found in the codebase to test navigation paths as needed.",
      "inlineFirst": "Build towards the goals described below.\n\nOur last few runs have been very successful. The next one is more focused on hygiene and establishing a foundation of best practices to enable our product to continue to grow in a sustainable way. The {brief} and its companion artifacts describe the opportunity.\n\nThe ability for agents of various types to navigate our project efficiently on the path to completing their tasks is critical to our long-term success. In addition to clean up, I want you to deeply consider how an agent with no previous context is able to execute its intended task as efficiently and safely as possible.\n\nBuild the foundation for clear, concise and efficient operations. Some initial work has already been done to provide direction. Use your judgment to maximize outcomes and value from what you do. Feel free to spin up agents (prefer Sol or Opus on \"medium\" thinking) with various tasks found in the codebase to test navigation paths as needed.",
      "placeholders": [
        "brief"
      ],
      "templateName": "verbatim",
      "templatePath": "llm-dlc/loops/domain-prompt-verbatim.md",
      "templateSha256": null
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
        "enabled": false,
        "handover": {
          "bindingPoint": "review-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "profile": {
          "bindingPoint": "review-start",
          "rule": "disabled"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "reviewClient": "auto"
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
      "enabled": true,
      "pins": {
        "README.md": "d710fc4e79dba2950a9dd307296c733cb84b3e97595c9ce1fec45f182e52fc99",
        "itl-doc-audit.py": "891fe0673262f4e460410670772182c6ed8abdcead509a7e6d9e867f8c971c8a",
        "itl-documentation-renovation.md": "18e4fcd5caa84b73a3b68651338f9c9d825599d3dce69557959a85782f50f2d2"
      },
      "router": "briefs/artifacts/itl-documentation-north-star/README.md",
      "text": "Start with itl-documentation-renovation.md (audit, examples, proposed checks, acceptance exercises); itl-doc-audit.py is a read-only diagnostic."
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
      "memory": "30G",
      "placement": {
        "other": "boot-u11-u15-messages",
        "position": "after"
      },
      "workspace": "foundation-domain-streams"
    },
    "launchArgs": {},
    "origins": {
      "aimsToUnblock": "built-in",
      "client": "review override",
      "continue": "amended",
      "cycles": "review override",
      "earlySetup": "built-in",
      "effort": "review override",
      "first": "amended",
      "generate": "front matter",
      "generateClient": "built-in",
      "generateCompactAt": "built-in",
      "generateEffort": "built-in",
      "generateKind": "built-in",
      "generateSession": "built-in",
      "generatedBrief": "built-in",
      "handover": "review override",
      "handoverCompactAt": "review override",
      "holdAfter": "review override",
      "kind": "front matter",
      "memory": "review override",
      "model": "review override",
      "prompt": "amended",
      "proofMode": "review override",
      "review": "review override",
      "reviewClient": "kind product",
      "reviewCompactAt": "kind product",
      "reviewContinue": "built-in",
      "reviewCycles": "kind product",
      "reviewEffort": "kind product",
      "reviewFirst": "built-in",
      "reviewHandover": "kind product",
      "reviewSession": "kind product",
      "session": "amended",
      "setup": "kind product",
      "setupClient": "built-in",
      "setupContinue": "built-in",
      "setupEffort": "kind product",
      "setupFirst": "built-in",
      "workspace": "built-in"
    },
    "phases": {
      "domain": {
        "client": "codex",
        "effort": "ultra",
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
        "client": "auto",
        "compactAt": "450k",
        "cycles": "1",
        "effort": "auto",
        "enabled": false,
        "handover": "compact",
        "model": "none",
        "raw": {
          "client": "auto",
          "effort": "auto",
          "model": "none"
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
      "memory": "30G",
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

- **Brief ID:** `itl-documentation-north-star` · **Revision:** `4` · **Record kind:** `runnable`
- **Definition SHA-256:** `a57e3883a1ce0312e9d60f9c3c7c02b2bbce5d141835bba9c2254ed73dd93dad` · **Predecessor:** `ef8b62025487b714e9ecf017cf6ae6bfafd5cbc6a5599e1339ea0ccb1839e80c`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `0fec2d1641d1f4e02c188f0bb83a834b2c5992a3`

Domain run itl-documentation-north-star-r6aadea8ad17b landed at 0fec2d1641d1f4e02c188f0bb83a834b2c5992a3.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | stopped | codex / gpt-6.3-astra (ultra) | `1a970fa2-6ae` | unknown | `rownlrvvlsxw` |
| domain | 1 | restart | established | codex / gpt-6.3-astra (ultra) | `33cde24c-762` | $162.17 | `0fec2d1641d1` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | stopped | new | phase-start | `1a970fa2-6aeb-4105-b295-c003a12d70de` | — |
| domain | completed | new | phase-start | `33cde24c-762e-49af-ab20-2ffdbff8385a` | — |
| review | inactive | disabled | admission | `—` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-21T13:59:58Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | The user's documentation north star, queued after Boot u11 with the settings of the earlier long-running north stars. |
| 2026-12-21T14:18:54Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | body, identity.lineage.kind | The user asked for absolute paths on this machine in place of the brief's relative attachment links. |
| 2026-12-21T17:53:25Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | prompts.domain.continue, prompts.domain.continueInline, prompts.domain.first, prompts.domain.firstInline, prompts.domain.inlineContinue, pro… | The user's start and continue texts for the documentation foundation run |
| 2026-12-21T18:14:44Z | 3 → 4 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | prompts.domain.templateName, prompts.domain.templatePath, prompts.domain.templateSha256, settings.origins.prompt, settings.origins.session, … | Use the supplied texts and allow native subagents |
| 2026-12-21T21:32:54Z | 4 → 4 | result-recorded | brief_queue.py | result-recorded | Landed itl-documentation-north-star-r6aadea8ad17b at 0fec2d1641d1f4e02c188f0bb83a834b2c5992a3 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [],
  "appliedEvents": {
    "ev-1316ccc03966493e": {
      "at": "2026-12-21T17:53:25Z",
      "kind": "settings-change"
    },
    "ev-35765a911bdbafc2": {
      "at": "2026-12-21T14:18:54Z",
      "kind": "settings-change"
    },
    "ev-aa74d982e87414d9": {
      "at": "2026-12-21T13:59:58Z",
      "kind": "created"
    },
    "ev-dc569ea178842091": {
      "at": "2026-12-21T18:14:44Z",
      "kind": "settings-change"
    },
    "land-bind-2f806a97e301f2": {
      "at": "2026-12-21T21:32:54Z",
      "causalOrder": [
        "2026-12-21T21:32:54Z",
        "1-land",
        "2f806a97e301f2"
      ],
      "kind": "runtime-binding"
    },
    "land-res-2f806a97e301f2": {
      "at": "2026-12-21T21:32:54Z",
      "causalOrder": [
        "2026-12-21T21:32:54Z",
        "land-res-2f806a97e301f2"
      ],
      "kind": "result-recorded"
    },
    "land-run-2f806a97e301f2": {
      "at": "2026-12-21T21:32:54Z",
      "causalOrder": [
        "2026-12-21T21:32:54Z",
        "1-land",
        "2f806a97e301f2"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-00b86957404141": {
      "at": "2026-12-21T18:15:06Z",
      "causalOrder": [
        "2026-12-21T18:15:06Z",
        "0-launch",
        "00b86957404141"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-4b5db581601ca4": {
      "at": "2026-12-21T17:53:55Z",
      "causalOrder": [
        "2026-12-21T17:53:55Z",
        "0-launch",
        "4b5db581601ca4"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-00b86957404141": {
      "at": "2026-12-21T18:15:06Z",
      "causalOrder": [
        "2026-12-21T18:15:06Z",
        "0-launch",
        "00b86957404141"
      ],
      "kind": "run-recorded"
    },
    "launch-run-4b5db581601ca4": {
      "at": "2026-12-21T17:53:55Z",
      "causalOrder": [
        "2026-12-21T17:53:55Z",
        "0-launch",
        "4b5db581601ca4"
      ],
      "kind": "run-recorded"
    },
    "restart-label-30f68c01b60928": {
      "at": "2026-12-21T21:32:54Z",
      "causalOrder": [
        "2026-12-21T21:32:54Z",
        "1-land",
        "2f806a97e301f2"
      ],
      "kind": "run-recorded"
    },
    "stop-bind-30f68c01b60928": {
      "at": "2026-12-21T17:56:34Z",
      "causalOrder": [
        "2026-12-21T17:56:34Z",
        "1-stop",
        "30f68c01b60928"
      ],
      "kind": "runtime-binding"
    },
    "stop-run-30f68c01b60928": {
      "at": "2026-12-21T17:56:34Z",
      "causalOrder": [
        "2026-12-21T17:56:34Z",
        "1-stop",
        "30f68c01b60928"
      ],
      "kind": "run-recorded"
    }
  },
  "briefId": "itl-documentation-north-star",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-21T13:59:58Z",
      "changes": [],
      "eventId": "ev-aa74d982e87414d9",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "12eae9cc18d4738b72ade4024422d9f6d8856fae301dcc9c8ce01cad11b82ff2",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "The user's documentation north star, queued after Boot u11 with the settings of the earlier long-running north stars."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "body",
        "identity.lineage.kind"
      ],
      "at": "2026-12-21T14:18:54Z",
      "bodyDiff": [
        "--- rev-1",
        "+++ rev-2",
        "@@ -10,7 +10,7 @@",
        " ",
        " ## Starting evidence",
        " ",
        "-Read [itl-documentation-renovation.md](../artifacts/itl-documentation-north-star/itl-documentation-renovation.md) for the audit, concrete examples, proposed checks and acceptance exercises. Use [itl-doc-audit.py](../artifacts/itl-documentation-north-star/itl-doc-audit.py) as a read-only diagnostic. These links resolve from the admitted copy. During intake both files are in `itl-documentation-north-star.artifacts/` beside the submission. After admission follow the attached artifact router if needed.",
        "+Read [itl-documentation-renovation.md](/home/filip/code/in-the-loop/briefs/artifacts/itl-documentation-north-star/itl-documentation-renovation.md) for the audit, concrete examples, proposed checks and acceptance exercises. Use [itl-doc-audit.py](/home/filip/code/in-the-loop/briefs/artifacts/itl-documentation-north-star/itl-doc-audit.py) as a read-only diagnostic. These links resolve from the admitted copy. During intake both files are in `/home/filip/code/in-the-loop/briefs/inbox/manual/itl-documentation-north-star.artifacts/` beside the submission. After admission follow the attached artifact router (`/home/filip/code/in-the-loop/briefs/artifacts/itl-documentation-north-star/README.md`) if needed.",
        " ",
        " The [reviewed snapshot](https://github.com/pilifs/in-the-loop/tree/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5) had 106,674 bytes before the principal workflow in the root architecture page. Three shared files could require 642,747 bytes of reading before a tool change. The [existing front-page test](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/test_architecture.py#L255-L266) requires more than 30 distinct link targets. Recheck the current tree. The plan provides evidence and starting hypotheses. This brief sets the outcome.",
        " "
      ],
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        }
      ],
      "eventId": "ev-35765a911bdbafc2",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "747220eeb975cd700fd9276acf1a27a7165470f601cc55fb40ebd55119f55ea4",
      "newRevision": 2,
      "priorDefinitionSha256": "12eae9cc18d4738b72ade4024422d9f6d8856fae301dcc9c8ce01cad11b82ff2",
      "priorRevision": 1,
      "reason": "The user asked for absolute paths on this machine in place of the brief's relative attachment links."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "prompts.domain.continue",
        "prompts.domain.continueInline",
        "prompts.domain.first",
        "prompts.domain.firstInline",
        "prompts.domain.inlineContinue",
        "prompts.domain.inlineFirst",
        "settings.origins.continue",
        "settings.origins.first"
      ],
      "at": "2026-12-21T17:53:25Z",
      "changes": [
        {
          "after": "Continue to build towards the goals described below.\n\nOur last few runs have been very successful. The next one is more focused on hygiene and establishing a foundation of best practices to enable our product to continue to grow in a sustainable way. The {brief} and its companion artifacts describe the opportunity.\n\nThe ability for agents of various types to navigate our project efficiently on the path to completing their tasks is critical to our long-term success. In addition to clean up, I want you to deeply consider how an agent with no previous context is able to execute its intended task as efficiently and safely as possible.\n\nBuild the foundation for clear, concise and efficient operations. Some initial work has already been done to provide direction. Use your judgment to maximize outcomes and value from what you do. Feel free to spin up agents (prefer Sol or Opus on \"medium\" thinking) with various tasks found in the codebase to test navigation paths as needed.",
          "before": "Continue to review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.",
          "field": "prompts.domain.continue"
        },
        {
          "after": true,
          "before": false,
          "field": "prompts.domain.continueInline"
        },
        {
          "after": "Build towards the goals described below.\n\nOur last few runs have been very successful. The next one is more focused on hygiene and establishing a foundation of best practices to enable our product to continue to grow in a sustainable way. The {brief} and its companion artifacts describe the opportunity.\n\nThe ability for agents of various types to navigate our project efficiently on the path to completing their tasks is critical to our long-term success. In addition to clean up, I want you to deeply consider how an agent with no previous context is able to execute its intended task as efficiently and safely as possible.\n\nBuild the foundation for clear, concise and efficient operations. Some initial work has already been done to provide direction. Use your judgment to maximize outcomes and value from what you do. Feel free to spin up agents (prefer Sol or Opus on \"medium\" thinking) with various tasks found in the codebase to test navigation paths as needed.",
          "before": "Review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.",
          "field": "prompts.domain.first"
        },
        {
          "after": true,
          "before": false,
          "field": "prompts.domain.firstInline"
        },
        {
          "after": "Continue to build towards the goals described below.\n\nOur last few runs have been very successful. The next one is more focused on hygiene and establishing a foundation of best practices to enable our product to continue to grow in a sustainable way. The {brief} and its companion artifacts describe the opportunity.\n\nThe ability for agents of various types to navigate our project efficiently on the path to completing their tasks is critical to our long-term success. In addition to clean up, I want you to deeply consider how an agent with no previous context is able to execute its intended task as efficiently and safely as possible.\n\nBuild the foundation for clear, concise and efficient operations. Some initial work has already been done to provide direction. Use your judgment to maximize outcomes and value from what you do. Feel free to spin up agents (prefer Sol or Opus on \"medium\" thinking) with various tasks found in the codebase to test navigation paths as needed.",
          "before": "",
          "field": "prompts.domain.inlineContinue"
        },
        {
          "after": "Build towards the goals described below.\n\nOur last few runs have been very successful. The next one is more focused on hygiene and establishing a foundation of best practices to enable our product to continue to grow in a sustainable way. The {brief} and its companion artifacts describe the opportunity.\n\nThe ability for agents of various types to navigate our project efficiently on the path to completing their tasks is critical to our long-term success. In addition to clean up, I want you to deeply consider how an agent with no previous context is able to execute its intended task as efficiently and safely as possible.\n\nBuild the foundation for clear, concise and efficient operations. Some initial work has already been done to provide direction. Use your judgment to maximize outcomes and value from what you do. Feel free to spin up agents (prefer Sol or Opus on \"medium\" thinking) with various tasks found in the codebase to test navigation paths as needed.",
          "before": "",
          "field": "prompts.domain.inlineFirst"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.continue"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.first"
        }
      ],
      "eventId": "ev-1316ccc03966493e",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "ef8b62025487b714e9ecf017cf6ae6bfafd5cbc6a5599e1339ea0ccb1839e80c",
      "newRevision": 3,
      "priorDefinitionSha256": "747220eeb975cd700fd9276acf1a27a7165470f601cc55fb40ebd55119f55ea4",
      "priorRevision": 2,
      "reason": "The user's start and continue texts for the documentation foundation run"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "prompts.domain.templateName",
        "prompts.domain.templatePath",
        "prompts.domain.templateSha256",
        "settings.origins.prompt",
        "settings.origins.session",
        "settings.phases.domain.prompt"
      ],
      "at": "2026-12-21T18:14:44Z",
      "changes": [
        {
          "after": "verbatim",
          "before": "aspirational-product",
          "field": "prompts.domain.templateName"
        },
        {
          "after": "llm-dlc/loops/domain-prompt-verbatim.md",
          "before": "llm-dlc/loops/domain-prompt-aspirational-product.md",
          "field": "prompts.domain.templatePath"
        },
        {
          "after": null,
          "before": "e86aca12b336281e47a37c5adc9fa11758e36fc5bc0355e029b6fd7eebad8229",
          "field": "prompts.domain.templateSha256"
        },
        {
          "after": "amended",
          "before": "review override",
          "field": "settings.origins.prompt"
        },
        {
          "after": "amended",
          "before": "review override",
          "field": "settings.origins.session"
        },
        {
          "after": "verbatim",
          "before": "aspirational-product",
          "field": "settings.phases.domain.prompt"
        }
      ],
      "eventId": "ev-dc569ea178842091",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "a57e3883a1ce0312e9d60f9c3c7c02b2bbce5d141835bba9c2254ed73dd93dad",
      "newRevision": 4,
      "priorDefinitionSha256": "ef8b62025487b714e9ecf017cf6ae6bfafd5cbc6a5599e1339ea0ccb1839e80c",
      "priorRevision": 3,
      "reason": "Use the supplied texts and allow native subagents"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-21T21:32:54Z",
      "causalOrder": [
        "2026-12-21T21:32:54Z",
        "land-res-2f806a97e301f2"
      ],
      "changes": [],
      "eventId": "land-res-2f806a97e301f2",
      "eventRef": "land-res-2f806a97e301f2",
      "kind": "result-recorded",
      "newDefinitionSha256": "a57e3883a1ce0312e9d60f9c3c7c02b2bbce5d141835bba9c2254ed73dd93dad",
      "newRevision": 4,
      "priorDefinitionSha256": "a57e3883a1ce0312e9d60f9c3c7c02b2bbce5d141835bba9c2254ed73dd93dad",
      "priorRevision": 4,
      "reason": "Landed itl-documentation-north-star-r6aadea8ad17b at 0fec2d1641d1f4e02c188f0bb83a834b2c5992a3"
    }
  ],
  "definitionSha256": "a57e3883a1ce0312e9d60f9c3c7c02b2bbce5d141835bba9c2254ed73dd93dad",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-21T21:32:54Z",
        "land-res-2f806a97e301f2"
      ],
      "consumedRevision": [
        "2026-12-21T21:32:54Z",
        "land-res-2f806a97e301f2"
      ],
      "publicationState": [
        "2026-12-21T21:32:54Z",
        "land-res-2f806a97e301f2"
      ],
      "resultRevision": [
        "2026-12-21T21:32:54Z",
        "land-res-2f806a97e301f2"
      ],
      "status": [
        "2026-12-21T21:32:54Z",
        "land-res-2f806a97e301f2"
      ],
      "summary": [
        "2026-12-21T21:32:54Z",
        "land-res-2f806a97e301f2"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "a57e3883a1ce0312e9d60f9c3c7c02b2bbce5d141835bba9c2254ed73dd93dad",
    "consumedRevision": 4,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "0fec2d1641d1f4e02c188f0bb83a834b2c5992a3",
    "scope": null,
    "status": "completed",
    "summary": "Domain run itl-documentation-north-star-r6aadea8ad17b landed at 0fec2d1641d1f4e02c188f0bb83a834b2c5992a3."
  },
  "runs": [
    {
      "at": "2026-12-21T17:56:34Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "rownlrvvlsxwlrlsulnywlruuwlslkxq",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-21T17:56:34Z",
        "1-stop",
        "30f68c01b60928"
      ],
      "client": "codex",
      "definitionSha256": "ef8b62025487b714e9ecf017cf6ae6bfafd5cbc6a5599e1339ea0ccb1839e80c",
      "effort": "ultra",
      "endedAt": "2026-12-21T17:56:34Z",
      "eventId": "stop-run-30f68c01b60928",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "runId": "itl-documentation-north-star",
      "session": "1a970fa2-6aeb-4105-b295-c003a12d70de",
      "startedAt": "2026-12-21T17:53:55Z",
      "status": "stopped",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-21T21:32:54Z",
      "attempt": 1,
      "attemptKind": "restart",
      "baseRevision": "nlouwnvluupzvwpqlrlkquoqvwnrpzrn",
      "briefRevision": 4,
      "causalOrder": [
        "2026-12-21T21:32:54Z",
        "1-land",
        "2f806a97e301f2"
      ],
      "client": "codex",
      "definitionSha256": "a57e3883a1ce0312e9d60f9c3c7c02b2bbce5d141835bba9c2254ed73dd93dad",
      "effort": "ultra",
      "endedAt": "2026-12-21T21:17:32Z",
      "eventId": "restart-label-30f68c01b60928",
      "landedRevision": "0fec2d1641d1f4e02c188f0bb83a834b2c5992a3",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "runId": "itl-documentation-north-star-r6aadea8ad17b",
      "session": "33cde24c-762e-49af-ab20-2ffdbff8385a",
      "startedAt": "2026-12-21T18:15:06Z",
      "status": "established",
      "usage": {
        "source": "single-itl-documentation-north-star-r6aadea8ad17b/turns.jsonl",
        "unknownTurns": 0,
        "usd": 162.1674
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
      "at": "2026-12-21T17:56:34Z",
      "attempt": 1,
      "baseRevision": "rownlrvvlsxwlrlsulnywlruuwlslkxq",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-21T17:56:34Z",
        "1-stop",
        "30f68c01b60928"
      ],
      "client": "codex",
      "definitionSha256": "ef8b62025487b714e9ecf017cf6ae6bfafd5cbc6a5599e1339ea0ccb1839e80c",
      "effort": "ultra",
      "eventId": "stop-bind-30f68c01b60928",
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "30G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "30G"
        }
      },
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "codex",
        "session": "1a970fa2-6aeb-4105-b295-c003a12d70de"
      },
      "revision": 3,
      "run": "itl-documentation-north-star",
      "selectionRule": "new",
      "state": "stopped",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-21T21:32:54Z",
      "attempt": 1,
      "baseRevision": "nlouwnvluupzvwpqlrlkquoqvwnrpzrn",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-21T21:32:54Z",
        "1-land",
        "2f806a97e301f2"
      ],
      "client": "codex",
      "definitionSha256": "a57e3883a1ce0312e9d60f9c3c7c02b2bbce5d141835bba9c2254ed73dd93dad",
      "effort": "ultra",
      "eventId": "land-bind-2f806a97e301f2",
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "30G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "30G"
        }
      },
      "landedRevision": "0fec2d1641d1f4e02c188f0bb83a834b2c5992a3",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "codex",
        "session": "33cde24c-762e-49af-ab20-2ffdbff8385a"
      },
      "revision": 4,
      "run": "itl-documentation-north-star-r6aadea8ad17b",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "bindingPoint": "admission",
      "phase": "review",
      "selectionRule": "disabled",
      "state": "inactive"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
