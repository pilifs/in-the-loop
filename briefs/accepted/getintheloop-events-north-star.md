---
format: durable-brief/v1
briefId: getintheloop-events-north-star
revision: 2
definitionSha256: 762466caba26b59d297a9b0681d2de636e4bab04c9118c3ce916cf295e013e13
predecessor: edf56d373338b18c3ed14fdacfe212436725de4e03521edf18cefe6ec3e041dd
recordKind: runnable
---

# getintheloop.org — Watch the factory work

**A north star for Git for inference**

A developer uses an agent to understand a bug. Later, in another session, they make the change and commit it. They have never heard of loop engineering. Give them a reason to install `itl` today.

They should be able to open the first session and follow what happened. From the commit, they should see the work that led to it across both sessions. If the agent carried a file or instructions from one step to the next, make that handoff visible. When they return to the second session tomorrow, today's commit should still tell today's story.

Now show them the Java formal verification factory. A merged PR prompted a brief. An agent registered a claim, requested work and used a result. A review landed. Some evidence became available to others. The same basic experience should let a curious person follow this much larger process, including which actions an agent chose and which happened automatically.

**Build the events that make this possible.** Migrate the Java factory's ordinary workflow to ITL across the full path below. Let someone watch it work and learn how to build their own.

## Make the smallest useful loop work out of the box

Start from an ordinary Git checkout and a supported agent. Make recording simple and local, with a useful first view before the user writes a schema or learns the project's vocabulary. Let them reopen a session, follow an action to its result and move between commits and contributing sessions. Offer the next useful step when a link needs confirmation. Keep observation, an explicit assertion and a guess distinguishable.

Use the history the user already has where a permitted adapter can read it. Give them a good experience even if all they have is one new session. Recording an entire private transcript should never be the price of entry.

## Make application events ordinary to implement

Make adoption fit the way people and agents already work. A familiar command to estimate test costs, admit a brief, run a job or sync a change should remain a good interface. Record the meaningful event where the application actually knows it occurred. Let a program use the same capability directly. Show how an application installs a reaction such as redacting the next completed portion of a session log or refreshing a view when a result lands.

Make it easy to work at different levels. One application may keep its own scheduler and use ITL for history. Another may use ITL to drive a sequence of decisions and deliveries. The Java factory is our opportunity to build both styles in one working product. Let the application choose its phases, vocabulary, execution policy and degree of adoption.

## Migrate the factory across these nine families

| Event family | Primary owner | What ITL provides |
|---|---|---|
| PR merged, revision discovered | Source adapter | Identity and provenance |
| Brief admitted, settings resolved | Factory | Reproducible decision history |
| Agent launched, context supplied | Agent adapter | Inference history and dependencies |
| Job queued, admitted, retried | Factory runtime | Replay and policy comparison |
| Claim registered, checker executed | Java application | Evidence relationships |
| Claim established, refuted or open | Java application | Consequence analysis |
| Commit landed, review accepted | Git and factory adapters | Durable causal history |
| Finding approved, evidence published | Release policy and destination | Decision and delivery receipts |
| Metrics, dashboards, viewer | Projections | Rebuildable views |

Treat the right column as the value the events enable over time. Spend this run making the facts available, connected and useful in the working application. The table describes responsibilities. A setup job can serve several claims. An open claim can appear in an accepted review. Publication can stop at an approval boundary. Another application may use entirely different phases.

## What counts as migration

Work from current [develop](https://github.com/pilifs/in-the-loop/tree/develop). Build on the existing ITL journal, standard observations, adapters and local tools. Preserve the useful behavior of the Python writer. Move through the whole ordinary workflow early, then deepen the parts that still require custom reconstruction.

For each family connect a real application interface or authoritative record to durable ITL history and give that history a working consumer. Prefer changing the actual producer and reader. Where another system owns the record, a maintained adapter can be the right permanent design. Demonstrate both an agent-initiated action and an automatic reaction using the real integration code in isolation. Make at least one existing writer or factory consumer depend on the new events and retire its redundant reconstruction on that path. For example, let a current job or brief view advance on events while the factory continues to use its existing scheduler. Rebuild that view from the same history. Show what became simpler.

Extend the existing writer where it helps. Simplify or replace a part when the same events can do its job more directly. Keep one owner for each external effect.

Let the implementation reveal the right boundary between common history and application behavior. Try a small application-specific event and reaction that Java does not need. Adding them should be routine work for an agent using the product. Keep any common abstraction that earns its place. Leave the rest with the application.

## How to work

The companion is at `~/code/scripts/analysis/getintheloop-events-north-star.zip`. It is admitted unpacked at `briefs/artifacts/getintheloop-events-north-star/` in this repository (`~/code/in-the-loop/briefs/artifacts/getintheloop-events-north-star/` in the default checkout). Start with its `README.md`. It includes working source locations, a disposable writer example and suggestions for experiments. Choose the interfaces, representation, tests and order of work.

Design and monitor your own local pseudo-briefs or smaller workflows as needed. Use disposable repositories, local workers, recorded inputs, stand-ins and local destinations. Keep the existing operational writer, live queue, external services and publication settings untouched. No live campaign or production cutover is part of this brief.

Where existing records help, build import adapters that normalize copies, preserve their origins and can be run again safely. Keep what would help an agent guide a future installation. A full installer can wait.

This direction supersedes the earlier writer brief for this run. Follow the ordinary path first. Fix obstacles to adoption or correctness as you encounter them. Leave exhaustive failure campaigns, performance tuning, new analytical questions, workflow forking and transfer to other people for later work.

## Stopping point

Ship a usable local session and commit experience and a working Java integration spanning all nine families. Leave a short walkthrough that shows how the factory works, how to add an event and reaction, and how to rebuild a useful view from history without repeating the work. Include a repeatable local demonstration, focused checks, a concise account of what moved to ITL and an honest list of remaining legacy paths or simulated boundaries.

The best outcome is that a developer can start small, understand a complex factory by watching it and build something quite different with the same primitives.

<!-- brief-artifacts:start -->
## Attached artifacts

Read `briefs/artifacts/getintheloop-events-north-star/README.md` from the repository root for the supporting files.

Start at README.md. Build the ordinary path from one session to a commit, then make the Java factory work through ITL events.
<!-- brief-artifacts:end -->

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "getintheloop-events-north-star",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "edf56d373338b18c3ed14fdacfe212436725de4e03521edf18cefe6ec3e041dd",
    "queueName": "getintheloop-events-north-star",
    "revision": 2
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to build towards the goals described below.\n\nOur last few runs have been very successful. The next one adds more core capabilities in the form of events. The {brief} and its companion artifacts describe how they should be represented in our product.\n\nOur ability to track open thinking and answer questions is limited if we do not have robust events. The initial implementation with adapters for core domains should provide users value out of the box, while giving them the power and freedom to continue to build how they see fit. Consider the powerful abstractions that Git has enabled in the form of GitOps or pipelines -- our event suite should enable users to build extensions of this nature seamlessly.\n\nImplement in a way that results in a highly performant core, an opinionated yet flexible adapter layer, and extension points that allow for frictionless domain modeling",
      "continueInline": true,
      "first": "Build towards the goals described below.\n\nOur last few runs have been very successful. The next one adds more core capabilities in the form of events. The {brief} and its companion artifacts describe how they should be represented in our product.\n\nOur ability to track open thinking and answer questions is limited if we do not have robust events. The initial implementation with adapters for core domains should provide users value out of the box, while giving them the power and freedom to continue to build how they see fit. Consider the powerful abstractions that Git has enabled in the form of GitOps or pipelines -- our event suite should enable users to build extensions of this nature seamlessly.\n\nImplement in a way that results in a highly performant core, an opinionated yet flexible adapter layer, and extension points that allow for frictionless domain modeling",
      "firstInline": true,
      "inlineContinue": "Continue to build towards the goals described below.\n\nOur last few runs have been very successful. The next one adds more core capabilities in the form of events. The {brief} and its companion artifacts describe how they should be represented in our product.\n\nOur ability to track open thinking and answer questions is limited if we do not have robust events. The initial implementation with adapters for core domains should provide users value out of the box, while giving them the power and freedom to continue to build how they see fit. Consider the powerful abstractions that Git has enabled in the form of GitOps or pipelines -- our event suite should enable users to build extensions of this nature seamlessly.\n\nImplement in a way that results in a highly performant core, an opinionated yet flexible adapter layer, and extension points that allow for frictionless domain modeling",
      "inlineFirst": "Build towards the goals described below.\n\nOur last few runs have been very successful. The next one adds more core capabilities in the form of events. The {brief} and its companion artifacts describe how they should be represented in our product.\n\nOur ability to track open thinking and answer questions is limited if we do not have robust events. The initial implementation with adapters for core domains should provide users value out of the box, while giving them the power and freedom to continue to build how they see fit. Consider the powerful abstractions that Git has enabled in the form of GitOps or pipelines -- our event suite should enable users to build extensions of this nature seamlessly.\n\nImplement in a way that results in a highly performant core, an opinionated yet flexible adapter layer, and extension points that allow for frictionless domain modeling",
      "placeholders": [
        "brief"
      ],
      "templateName": "aspirational-product",
      "templatePath": "llm-dlc/loops/domain-prompt-aspirational-product.md",
      "templateSha256": "e86aca12b336281e47a37c5adc9fa11758e36fc5bc0355e029b6fd7eebad8229"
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
        "README.md": "cc471e45f427ac88d8da6e044067a79db04d2f61db3d88b35493dffea20f6945",
        "applications.md": "dfe7a372644a9911f7868e32830d49256e5cce01cf702e044eaaab1565164dbb",
        "demonstration.md": "64791e1d0f3dcd7400886b4da28a0beacc8797bec6c04607a11295b419439d76",
        "factory.md": "04a9c5fbe8c817238d95ffc4239737f3a015b92adb29cda8b222f1f48c028967",
        "lab/README.md": "18e79151b6cecd6aae761018298c7f25a2efcecba997a7901c011cb778db463b",
        "lab/writer_example.py": "2472f7f670b35ce2e92ec5efce73c5f91b80aa9e0c50fd847977e44407320fbf",
        "sessions.md": "afb0e6310872f964567ac7f468c6c14620619adc682a62bbd71937c2487038b6"
      },
      "router": "briefs/artifacts/getintheloop-events-north-star/README.md",
      "text": "Start at README.md. Build the ordinary path from one session to a commit, then make the Java factory work through ITL events."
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
        "other": "boot-u06-u10-json-conversion",
        "position": "before"
      },
      "workspace": "foundation-domain-streams"
    },
    "launchArgs": {},
    "origins": {
      "aimsToUnblock": "built-in",
      "client": "review override",
      "continue": "amended",
      "cycles": "front matter",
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
      "handover": "kind product",
      "handoverCompactAt": "kind product",
      "holdAfter": "review override",
      "kind": "front matter",
      "memory": "review override",
      "model": "review override",
      "prompt": "front matter",
      "proofMode": "front matter",
      "review": "review override",
      "reviewClient": "kind product",
      "reviewCompactAt": "kind product",
      "reviewContinue": "built-in",
      "reviewCycles": "kind product",
      "reviewEffort": "kind product",
      "reviewFirst": "built-in",
      "reviewHandover": "kind product",
      "reviewSession": "kind product",
      "session": "review override",
      "setup": "front matter",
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
        "prompt": "aspirational-product",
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

- **Brief ID:** `getintheloop-events-north-star` · **Revision:** `2` · **Record kind:** `runnable`
- **Definition SHA-256:** `762466caba26b59d297a9b0681d2de636e4bab04c9118c3ce916cf295e013e13` · **Predecessor:** `edf56d373338b18c3ed14fdacfe212436725de4e03521edf18cefe6ec3e041dd`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `8131f419987355f34ee81c3e61d65505ce963949`

Domain run getintheloop-events-north-star landed at 8131f419987355f34ee81c3e61d65505ce963949.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | codex / gpt-6.3-astra (ultra) | `065dec3b-f10` | $570.43 | `8131f4199873` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | new | phase-start | `065dec3b-f100-47c4-a0fa-e17dba441517` | — |
| review | inactive | disabled | admission | `—` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-19T22:02:07Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Next product north star after the questions run, with the same settings as that run (Codex Astra 6.3 ultra, new session, no review, 30G, hol… |
| 2026-12-19T22:59:11Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | identity.lineage.kind, prompts.domain.continue, prompts.domain.continueInline, prompts.domain.first, prompts.domain.firstInline, prompts.dom… | The user's first and continue texts for the events north star, given before launch. |
| 2026-12-20T22:19:33Z | 2 → 2 | result-recorded | brief_queue.py | result-recorded | Landed getintheloop-events-north-star at 8131f419987355f34ee81c3e61d65505ce963949 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [],
  "appliedEvents": {
    "ev-078033ab080575d3": {
      "at": "2026-12-19T22:59:11Z",
      "kind": "settings-change"
    },
    "ev-8e99934f37cb1d79": {
      "at": "2026-12-19T22:02:07Z",
      "kind": "created"
    },
    "land-bind-6835d5958d9921": {
      "at": "2026-12-20T22:19:33Z",
      "causalOrder": [
        "2026-12-20T22:19:33Z",
        "1-land",
        "6835d5958d9921"
      ],
      "kind": "runtime-binding"
    },
    "land-res-6835d5958d9921": {
      "at": "2026-12-20T22:19:33Z",
      "causalOrder": [
        "2026-12-20T22:19:33Z",
        "land-res-6835d5958d9921"
      ],
      "kind": "result-recorded"
    },
    "land-run-6835d5958d9921": {
      "at": "2026-12-20T22:19:33Z",
      "causalOrder": [
        "2026-12-20T22:19:33Z",
        "1-land",
        "6835d5958d9921"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-9db5c17b540512": {
      "at": "2026-12-19T23:28:13Z",
      "causalOrder": [
        "2026-12-19T23:28:13Z",
        "0-launch",
        "9db5c17b540512"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-9db5c17b540512": {
      "at": "2026-12-19T23:28:13Z",
      "causalOrder": [
        "2026-12-19T23:28:13Z",
        "0-launch",
        "9db5c17b540512"
      ],
      "kind": "run-recorded"
    }
  },
  "briefId": "getintheloop-events-north-star",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-19T22:02:07Z",
      "changes": [],
      "eventId": "ev-8e99934f37cb1d79",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "edf56d373338b18c3ed14fdacfe212436725de4e03521edf18cefe6ec3e041dd",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Next product north star after the questions run, with the same settings as that run (Codex Astra 6.3 ultra, new session, no review, 30G, hold after); the user supplies the first and continue texts before launch."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "identity.lineage.kind",
        "prompts.domain.continue",
        "prompts.domain.continueInline",
        "prompts.domain.first",
        "prompts.domain.firstInline",
        "prompts.domain.inlineContinue",
        "prompts.domain.inlineFirst",
        "settings.origins.continue",
        "settings.origins.first"
      ],
      "at": "2026-12-19T22:59:11Z",
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        },
        {
          "after": "Continue to build towards the goals described below.\n\nOur last few runs have been very successful. The next one adds more core capabilities in the form of events. The {brief} and its companion artifacts describe how they should be represented in our product.\n\nOur ability to track open thinking and answer questions is limited if we do not have robust events. The initial implementation with adapters for core domains should provide users value out of the box, while giving them the power and freedom to continue to build how they see fit. Consider the powerful abstractions that Git has enabled in the form of GitOps or pipelines -- our event suite should enable users to build extensions of this nature seamlessly.\n\nImplement in a way that results in a highly performant core, an opinionated yet flexible adapter layer, and extension points that allow for frictionless domain modeling",
          "before": "Continue to review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.",
          "field": "prompts.domain.continue"
        },
        {
          "after": true,
          "before": false,
          "field": "prompts.domain.continueInline"
        },
        {
          "after": "Build towards the goals described below.\n\nOur last few runs have been very successful. The next one adds more core capabilities in the form of events. The {brief} and its companion artifacts describe how they should be represented in our product.\n\nOur ability to track open thinking and answer questions is limited if we do not have robust events. The initial implementation with adapters for core domains should provide users value out of the box, while giving them the power and freedom to continue to build how they see fit. Consider the powerful abstractions that Git has enabled in the form of GitOps or pipelines -- our event suite should enable users to build extensions of this nature seamlessly.\n\nImplement in a way that results in a highly performant core, an opinionated yet flexible adapter layer, and extension points that allow for frictionless domain modeling",
          "before": "Review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.",
          "field": "prompts.domain.first"
        },
        {
          "after": true,
          "before": false,
          "field": "prompts.domain.firstInline"
        },
        {
          "after": "Continue to build towards the goals described below.\n\nOur last few runs have been very successful. The next one adds more core capabilities in the form of events. The {brief} and its companion artifacts describe how they should be represented in our product.\n\nOur ability to track open thinking and answer questions is limited if we do not have robust events. The initial implementation with adapters for core domains should provide users value out of the box, while giving them the power and freedom to continue to build how they see fit. Consider the powerful abstractions that Git has enabled in the form of GitOps or pipelines -- our event suite should enable users to build extensions of this nature seamlessly.\n\nImplement in a way that results in a highly performant core, an opinionated yet flexible adapter layer, and extension points that allow for frictionless domain modeling",
          "before": "",
          "field": "prompts.domain.inlineContinue"
        },
        {
          "after": "Build towards the goals described below.\n\nOur last few runs have been very successful. The next one adds more core capabilities in the form of events. The {brief} and its companion artifacts describe how they should be represented in our product.\n\nOur ability to track open thinking and answer questions is limited if we do not have robust events. The initial implementation with adapters for core domains should provide users value out of the box, while giving them the power and freedom to continue to build how they see fit. Consider the powerful abstractions that Git has enabled in the form of GitOps or pipelines -- our event suite should enable users to build extensions of this nature seamlessly.\n\nImplement in a way that results in a highly performant core, an opinionated yet flexible adapter layer, and extension points that allow for frictionless domain modeling",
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
      "eventId": "ev-078033ab080575d3",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "762466caba26b59d297a9b0681d2de636e4bab04c9118c3ce916cf295e013e13",
      "newRevision": 2,
      "priorDefinitionSha256": "edf56d373338b18c3ed14fdacfe212436725de4e03521edf18cefe6ec3e041dd",
      "priorRevision": 1,
      "reason": "The user's first and continue texts for the events north star, given before launch."
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-20T22:19:33Z",
      "causalOrder": [
        "2026-12-20T22:19:33Z",
        "land-res-6835d5958d9921"
      ],
      "changes": [],
      "eventId": "land-res-6835d5958d9921",
      "eventRef": "land-res-6835d5958d9921",
      "kind": "result-recorded",
      "newDefinitionSha256": "762466caba26b59d297a9b0681d2de636e4bab04c9118c3ce916cf295e013e13",
      "newRevision": 2,
      "priorDefinitionSha256": "762466caba26b59d297a9b0681d2de636e4bab04c9118c3ce916cf295e013e13",
      "priorRevision": 2,
      "reason": "Landed getintheloop-events-north-star at 8131f419987355f34ee81c3e61d65505ce963949"
    }
  ],
  "definitionSha256": "762466caba26b59d297a9b0681d2de636e4bab04c9118c3ce916cf295e013e13",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-20T22:19:33Z",
        "land-res-6835d5958d9921"
      ],
      "consumedRevision": [
        "2026-12-20T22:19:33Z",
        "land-res-6835d5958d9921"
      ],
      "publicationState": [
        "2026-12-20T22:19:33Z",
        "land-res-6835d5958d9921"
      ],
      "resultRevision": [
        "2026-12-20T22:19:33Z",
        "land-res-6835d5958d9921"
      ],
      "status": [
        "2026-12-20T22:19:33Z",
        "land-res-6835d5958d9921"
      ],
      "summary": [
        "2026-12-20T22:19:33Z",
        "land-res-6835d5958d9921"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "762466caba26b59d297a9b0681d2de636e4bab04c9118c3ce916cf295e013e13",
    "consumedRevision": 2,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "8131f419987355f34ee81c3e61d65505ce963949",
    "scope": null,
    "status": "completed",
    "summary": "Domain run getintheloop-events-north-star landed at 8131f419987355f34ee81c3e61d65505ce963949."
  },
  "runs": [
    {
      "at": "2026-12-20T22:19:33Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "oyvqpwsrqwlqrptutmwzsolmzwoqyvuv",
      "briefRevision": 2,
      "causalOrder": [
        "2026-12-20T22:19:33Z",
        "1-land",
        "6835d5958d9921"
      ],
      "client": "codex",
      "definitionSha256": "762466caba26b59d297a9b0681d2de636e4bab04c9118c3ce916cf295e013e13",
      "effort": "ultra",
      "endedAt": "2026-12-20T19:52:04Z",
      "eventId": "land-run-6835d5958d9921",
      "landedRevision": "8131f419987355f34ee81c3e61d65505ce963949",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "runId": "getintheloop-events-north-star",
      "session": "065dec3b-f100-47c4-a0fa-e17dba441517",
      "startedAt": "2026-12-19T23:28:13Z",
      "status": "established",
      "usage": {
        "source": "single-getintheloop-events-north-star/turns.jsonl",
        "unknownTurns": 0,
        "usd": 570.428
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
      "at": "2026-12-20T22:19:33Z",
      "attempt": 1,
      "baseRevision": "oyvqpwsrqwlqrptutmwzsolmzwoqyvuv",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-20T22:19:33Z",
        "1-land",
        "6835d5958d9921"
      ],
      "client": "codex",
      "definitionSha256": "762466caba26b59d297a9b0681d2de636e4bab04c9118c3ce916cf295e013e13",
      "effort": "ultra",
      "eventId": "land-bind-6835d5958d9921",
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
      "landedRevision": "8131f419987355f34ee81c3e61d65505ce963949",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "codex",
        "session": "065dec3b-f100-47c4-a0fa-e17dba441517"
      },
      "revision": 2,
      "run": "getintheloop-events-north-star",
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
