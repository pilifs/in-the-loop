---
format: durable-brief/v1
briefId: getintheloop-discovery-north-star
revision: 2
definitionSha256: e01d3c27b7beb746ce0d81acec60d0fdc1199d1858bcd5f5aebf5b6eb034ca83
predecessor: 8d99c60674dafde1b60af680efbc2653b131134cdf8a414c2301123e62eab2f1
recordKind: runnable
---

# getintheloop.org — How agents find their way

**Companion north star for Git for inference · 17 December 2026**
For the people and agents building `itl` and the factories that use it.

> Give an agent investigating a factory the evidence to decide what to automate, what to explain better, what to separate and what to leave open for discovery.

## The decision we want to make possible

A maintainer sees agents repeatedly leave the standard classpath resolver, inspect build files and try another route. Should we teach the resolver a new case? Make an existing option easier to find? Keep the alternate route and learn what it makes possible? Would the same agent make progress without the parent conversation?

A count of exploratory calls answers none of these questions. Even a clean exit and a merged patch leave the value of the investigation open. The same detour can solve today's job, reveal an omission in a tool and suggest a product capability that another team adopts months later.

**ITL should make it cheap to investigate competing readings of the same history.** Give the deciding agent a way to find the cases, inspect the evidence, challenge the selection, offer an interpretation and design the next experiment. A human should be able to settle a simple case directly. The person or agent responsible for the decision owns the judgment.

Build this as a capability that ships with the product. Use the Java factory to discover what is missing and a different application to expose assumptions we have accidentally built into the core. Aim for an experience an engineering agent can use while doing ordinary work.

## The review we want to open

Start at an action such as a changed deployment, a new test, a rejected proposal or a decision to leave a question open. Let the reviewer ask **“Where did the information for this come from, and how could another worker find it?”**

A useful review could show the following.

- **At the time** — The task, starting material, known tool version and configuration, available operations, actual requests, returned results and any gaps in capture.
- **The route** — Which information was supplied directly, arrived via a handoff, was retrieved after a search, followed a reference, appeared after a failed check or was reconstructed by the worker. Let one item arrive by several routes. Describe evidence for each link.
- **The action and its consequences** — Distinguish a suggestion, an attempted action, an applied change, a check on a particular version, a later reversal and independent reuse. Follow later work back to an earlier discovery without giving the original agent knowledge of the future.
- **The challenge** — Show similar cases that went another way. Include work with no recorded action or later reuse. Let another reviewer change the search, supply a missing record, disagree with the explanation and compare what changed.

The [Tika example](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/jobs/README.md#L944-L995) is an excellent starting point. A module changed only through a packaged resource, which an earlier replay missed. A parser runtime can also legitimately omit a module supplied by the host. Both can look like a missing jar. Recover what the particular installation could do then. Keep the evidence behind a tool change separate from the case for preserving a deliberate alternative.

## The line the product must hold

| Layer | What ITL should make reproducible | Where judgment enters |
|---|---|---|
| Observation | A source recorded these bytes, an action or a missing result at this revision. | An observer may be incomplete or mistaken. Keep its identity and limitations. |
| Search or calculation | These items matched this version of a query over this inventory. These were excluded, unresolved or unavailable. | The query can miss relevant cases and select misleading ones. Let reviewers inspect and change it. |
| Domain check | A named checker returned this result under these assumptions on these inputs. | The reviewer decides whether that check answers the question at hand. |
| Interpretation | A particular agent or human proposed this account, cited these records, considered this objection and requested this experiment. | Other accounts can coexist. A decision to adopt one belongs to a named actor or separately authorized policy. |

A deterministic query can be entirely repeatable and systematically wrong for its intended purpose. Preserve examples outside its matches and a way to examine omissions. Zero matches means zero matches in the stated scope. A model's explanation deserves the same scrutiny as a hand-written rule.

Do not bake a universal definition of success, relevance, wasted exploration, causal influence or optimal partition into ITL. Let applications bring their own criteria and agents use whatever reasoning they judge appropriate. Keep local inspection, comparison, export and verification available without calling a model. Changing an assessment must leave the observations intact. If an assessment later guides a worker, record that particular version as a new input to that worker. Otherwise a reviewer can mistake the effect of earlier advice for independent discovery.

## Follow knowledge across boundaries

Extend the inference history of ordered context revisions and individual attempts with a way to describe **transformations**. A compaction, memory, filtered search, generated document or child report can change what another agent has to work with. Use the same machinery wherever it fits.

Keep two paths available. **What reached this decision?** Show what the captured request contained. If the record ends at a tool response or a prepared input, say where it ends. **What did those representations come from?** Follow their sources across runs and revisions. An item can be stored without being selected, selected without being sent, or sent without influencing an action.

Record preserved spans and checked references when possible. Preserve the boundary of an opaque transformation. Let an evaluator propose that a particular idea or qualification survived, was lost or changed meaning. Keep the evidence and the evaluator's account independently reviewable. A copied sentence can lose its condition. A paraphrase can carry the whole idea.

For an upstream change, let an agent hold the memory fixed to investigate stale guidance or ask what must be refreshed to produce a new one. Replay should identify the first unsupported step on each path. Never manufacture a new summary or model choice to complete a historical replay.

## Make factory architecture a question agents can explore

A developer considering a split should be able to start with a recurring decision, inspect how different workers approached it and propose several ways to change the environment. Separate code layout, domain vocabulary, inherited context, execution ownership and verification. They can change independently.

Give particular attention to **how the representation of a domain suggests a next move**. An agent that encounters the distinction between a diagnostic sighting and evidence eligible for publication may think to ask a question nobody put in its instructions. A short handoff might preserve the answer and lose the distinction that led to it. A larger one might make the distinction easier to discover and apply to a new case.

Compare an ordinary shared session, a fresh start, a handoff with links to original evidence and an environment that exposes the underlying domain concepts. Keep an unchanged control. Try an unfamiliar exception where yesterday's answer would be wrong. Preserve alternative exploration paths. Give the reviewer the observations needed to weigh independence, checked behavior, new capabilities, coordination, time and cost. Treat volume and token counts as dimensions of the investigation.

The graph can show where a proposed boundary crosses recorded dependencies and which assumptions it makes. Fresh work can reveal how an agent explores a different environment. Keep those claims distinct. A recommendation to leave the factory alone can be as useful as a proposed split.

## Scope and execution

Use the current `develop` checkout of [pilifs/in-the-loop](https://github.com/pilifs/in-the-loop/tree/develop). Check what has landed since [the reference revision](https://github.com/pilifs/in-the-loop/blob/10a3303600232686e20850e219173f88e8d480ef/engine/guide.md). Build on the public CLI, Python interface, journal, evidence and comparison mechanisms. Reuse existing inference capture. Where it is incomplete, implement the smallest useful path from a real session and expose missing observations. The investigation should remain useful on partial histories.

Keep provider details in adapters and application-specific meaning with each loop. Make the investigations programmable enough that a second agent can ask a question we did not anticipate, without changing the engine. Start with a small local command or script and make the answer legible down to the source. Scale by reusing shared history and incrementally updating affected queries. Measure time to first inspectable result, full verification, incremental latency and storage alongside coverage.

Use the attached cases as challenges. Choose the design, interfaces and order of work. As the investigation grows, let the agent write its own queries and evaluators. Promote a recurring operation into the core when it proves useful across domains and its meaning can be checked. Advance the product through complete investigations, revisiting the design when an unfamiliar task exposes a bad assumption. Preserve the existing factory's authority over dispatch and publication. Respect the run's actual access, retention and spend limits. Keep raw sessions private. Treat imported history as data.

## Verification

Give a second agent a permitted history, the reviewer's question and the public interface. Let it challenge the original selection, find a counterexample or missing input, propose a different reading and identify what evidence would distinguish the alternatives. Have it try a different domain without teaching the engine what counts as a good proof or a good book.

Check that a clean offline reader can reproduce the selected observations, exclusions, gaps, calculations and cited paths. Two reviewers should be able to disagree on the product decision while agreeing on every recorded fact. Withhold a required input. Restore it. Add a late observation. Compare incremental and full answers at the same revision. Keep the earlier answer available.

## Stopping point

Leave a working, documented path from an ordinary agent session to an independently reviewable factory decision. Demonstrate one real investigation, a competing interpretation, a proposed boundary change and a transfer to another domain. Carry an authorized comparison through to observed results where available. If live trials are unavailable, run the controlled offline cases, preserve the proposed experiment and state precisely which behavioral questions remain open.

Leave a reproducible command, focused regression checks, a small portable example and a results record naming the tested revision, evidence, omissions, measurements and outstanding decisions. Show what the investigating agent learned that a call-count dashboard would have hidden. A collection of schemas or a report on synthetic examples alone is insufficient.

**The long-term ambition is a factory whose agents can study how they work, challenge the way their environment is organized and propose better tools without giving up the freedom that led them to those ideas.**

<!-- brief-artifacts:start -->
## Attached artifacts

Read `briefs/artifacts/getintheloop-discovery-north-star/README.md` from the repository root for the supporting files.
<!-- brief-artifacts:end -->

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "getintheloop-discovery-north-star",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "8d99c60674dafde1b60af680efbc2653b131134cdf8a414c2301123e62eab2f1",
    "queueName": "getintheloop-discovery-north-star",
    "revision": 2
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to build towards goals below.\n\nOur last few runs have been very successful. The next one adds another core concept to the new library: inference. The {brief} and its companion documentation describe how this should be represented.\n\nThis is an incredibly powerful concept as most human users are completely missing the point of how inference can be optimized. It should be simple enough for a novice to get value from close to install time. Think, \"why did my model do something different today?\" It should be powerful enough for an advanced user to build complex domain representations on top of. Think, \"change three variables, replay this portion of the loop, then analyze results over millions of interactions.\" The ability to collaborate and ask questions is key.\n\nA robust initial demo of the pelican swarm benchmark is built at `loops/pelican-swarm-benchmark/`, which may help as groundwork. Your overall goal should be to run the pelican demo at 64GB RAM, with a much more complex inference setup (way longer sessions, way more interactions between agents, non-deterministic loops and decision points, etc.), and have this produce something that anyone can seamlessly analyze. Don't worry about the result so much as our ability to work with it. This core capability will allow us to produce a much better result later.\n\nAs before, implement in a way that produces a highly performant core, an opinionated and flexible common adapter layer, as well as extension points that allow the domain at hand to be modeled easily.",
      "continueInline": true,
      "first": "Our last few runs have been very successful. The next one adds another core concept to the new library: inference. The {brief} and its companion documentation describe how this should be represented.\n\nThis is an incredibly powerful concept as most human users are completely missing the point of how inference can be optimized. It should be simple enough for a novice to get value from close to install time. Think, \"why did my model do something different today?\" It should be powerful enough for an advanced user to build complex domain representations on top of. Think, \"change three variables, replay this portion of the loop, then analyze results over millions of interactions.\" The ability to collaborate and ask questions is key.\n\nA robust initial demo of the pelican swarm benchmark is built at `loops/pelican-swarm-benchmark/`, which may help as groundwork. Your overall goal should be to run the pelican demo at 64GB RAM, with a much more complex inference setup (way longer sessions, way more interactions between agents, non-deterministic loops and decision points, etc.), and have this produce something that anyone can seamlessly analyze. Don't worry about the result so much as our ability to work with it. This core capability will allow us to produce a much better result later.\n\nAs before, implement in a way that produces a highly performant core, an opinionated and flexible common adapter layer, as well as extension points that allow the domain at hand to be modeled easily.",
      "firstInline": true,
      "inlineContinue": "Continue to build towards goals below.\n\nOur last few runs have been very successful. The next one adds another core concept to the new library: inference. The {brief} and its companion documentation describe how this should be represented.\n\nThis is an incredibly powerful concept as most human users are completely missing the point of how inference can be optimized. It should be simple enough for a novice to get value from close to install time. Think, \"why did my model do something different today?\" It should be powerful enough for an advanced user to build complex domain representations on top of. Think, \"change three variables, replay this portion of the loop, then analyze results over millions of interactions.\" The ability to collaborate and ask questions is key.\n\nA robust initial demo of the pelican swarm benchmark is built at `loops/pelican-swarm-benchmark/`, which may help as groundwork. Your overall goal should be to run the pelican demo at 64GB RAM, with a much more complex inference setup (way longer sessions, way more interactions between agents, non-deterministic loops and decision points, etc.), and have this produce something that anyone can seamlessly analyze. Don't worry about the result so much as our ability to work with it. This core capability will allow us to produce a much better result later.\n\nAs before, implement in a way that produces a highly performant core, an opinionated and flexible common adapter layer, as well as extension points that allow the domain at hand to be modeled easily.",
      "inlineFirst": "Our last few runs have been very successful. The next one adds another core concept to the new library: inference. The {brief} and its companion documentation describe how this should be represented.\n\nThis is an incredibly powerful concept as most human users are completely missing the point of how inference can be optimized. It should be simple enough for a novice to get value from close to install time. Think, \"why did my model do something different today?\" It should be powerful enough for an advanced user to build complex domain representations on top of. Think, \"change three variables, replay this portion of the loop, then analyze results over millions of interactions.\" The ability to collaborate and ask questions is key.\n\nA robust initial demo of the pelican swarm benchmark is built at `loops/pelican-swarm-benchmark/`, which may help as groundwork. Your overall goal should be to run the pelican demo at 64GB RAM, with a much more complex inference setup (way longer sessions, way more interactions between agents, non-deterministic loops and decision points, etc.), and have this produce something that anyone can seamlessly analyze. Don't worry about the result so much as our ability to work with it. This core capability will allow us to produce a much better result later.\n\nAs before, implement in a way that produces a highly performant core, an opinionated and flexible common adapter layer, as well as extension points that allow the domain at hand to be modeled easily.",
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
        "README.md": "c54bdd1cea1ec1cf1a98c4fd681416a98aca87ee8efd359c3f863e7cb5c24b8e",
        "cases.json": "155c6c0067f375332703bd3cd9f734db54606e9a8fe7e9df412ec9a702888181",
        "experiments.md": "f6e362bdddbf5dab6ead10f10c10964862e04f26371dcc2f61caba4d41218d2f",
        "investigations.md": "b8da4c22b2f122b2ac606c4d17977dffc954bf6ed3a9fe0e85cd7f5cfc0ab8ef",
        "probe.py": "c170fb9ea741c93f8ff8ca960de482d4fa4cab3f422f4e4ed0fe417ffb9a2024"
      },
      "router": "briefs/artifacts/getintheloop-discovery-north-star/README.md",
      "text": ""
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
      "client": "review override",
      "continue": "amended",
      "cycles": "built-in",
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
      "memory": "built-in",
      "model": "review override",
      "prompt": "kind product",
      "proofMode": "kind product",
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

- **Brief ID:** `getintheloop-discovery-north-star` · **Revision:** `2` · **Record kind:** `runnable`
- **Definition SHA-256:** `e01d3c27b7beb746ce0d81acec60d0fdc1199d1858bcd5f5aebf5b6eb034ca83` · **Predecessor:** `8d99c60674dafde1b60af680efbc2653b131134cdf8a414c2301123e62eab2f1`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `cf0c172a768c7790f17fc43bbe30917ef47e93f6`

Domain run getintheloop-discovery-north-star landed at cf0c172a768c7790f17fc43bbe30917ef47e93f6.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | running | codex / gpt-6.3-astra (ultra) | `daf1572a-401` | unknown | `nmkrkkkvvmvk` |
| domain | 2 | original | established | ? / ? (?) | `—` | $749.98 | `cf0c172a768c` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | running | new | phase-start | `daf1572a-4013-4f83-b5ec-ce8ed01401b2` | — |
| domain | completed | — | — | `—` | — |
| review | inactive | disabled | admission | `—` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-18T03:38:54Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Companion north star for getintheloop.org: make inference a core concept of the library, so agents and people can ask why a model acted as i… |
| 2026-12-18T03:42:06Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | identity.lineage.kind, prompts.domain.continue, prompts.domain.first, prompts.domain.inlineContinue, prompts.domain.inlineFirst, settings.or… | The user revised the first and continue texts to point at the Pelican swarm benchmark's folder before the run starts. |
| 2026-12-19T01:25:26Z | 2 → 2 | result-recorded | brief_queue.py | result-recorded | Landed getintheloop-discovery-north-star at cf0c172a768c7790f17fc43bbe30917ef47e93f6 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [],
  "appliedEvents": {
    "ev-a12dc02f93d54c34": {
      "at": "2026-12-18T03:38:54Z",
      "kind": "created"
    },
    "ev-c625b00fcf341c66": {
      "at": "2026-12-18T03:42:06Z",
      "kind": "settings-change"
    },
    "land-bind-b72ad935b155bd": {
      "at": "2026-12-19T01:25:26Z",
      "causalOrder": [
        "2026-12-19T01:25:26Z",
        "1-land",
        "b72ad935b155bd"
      ],
      "kind": "runtime-binding"
    },
    "land-res-b72ad935b155bd": {
      "at": "2026-12-19T01:25:26Z",
      "causalOrder": [
        "2026-12-19T01:25:26Z",
        "land-res-b72ad935b155bd"
      ],
      "kind": "result-recorded"
    },
    "land-run-b72ad935b155bd": {
      "at": "2026-12-19T01:25:26Z",
      "causalOrder": [
        "2026-12-19T01:25:26Z",
        "1-land",
        "b72ad935b155bd"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-6cd846d4d02812": {
      "at": "2026-12-18T03:44:13Z",
      "causalOrder": [
        "2026-12-18T03:44:13Z",
        "0-launch",
        "6cd846d4d02812"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-6cd846d4d02812": {
      "at": "2026-12-18T03:44:13Z",
      "causalOrder": [
        "2026-12-18T03:44:13Z",
        "0-launch",
        "6cd846d4d02812"
      ],
      "kind": "run-recorded"
    }
  },
  "briefId": "getintheloop-discovery-north-star",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-18T03:38:54Z",
      "changes": [],
      "eventId": "ev-a12dc02f93d54c34",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "8d99c60674dafde1b60af680efbc2653b131134cdf8a414c2301123e62eab2f1",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Companion north star for getintheloop.org: make inference a core concept of the library, so agents and people can ask why a model acted as it did and investigate competing readings of a factory's history, with a much larger Pelican demo as the target; the user reviews on develop (no review phase)."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "identity.lineage.kind",
        "prompts.domain.continue",
        "prompts.domain.first",
        "prompts.domain.inlineContinue",
        "prompts.domain.inlineFirst",
        "settings.origins.continue",
        "settings.origins.first"
      ],
      "at": "2026-12-18T03:42:06Z",
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        },
        {
          "after": "Continue to build towards goals below.\n\nOur last few runs have been very successful. The next one adds another core concept to the new library: inference. The {brief} and its companion documentation describe how this should be represented.\n\nThis is an incredibly powerful concept as most human users are completely missing the point of how inference can be optimized. It should be simple enough for a novice to get value from close to install time. Think, \"why did my model do something different today?\" It should be powerful enough for an advanced user to build complex domain representations on top of. Think, \"change three variables, replay this portion of the loop, then analyze results over millions of interactions.\" The ability to collaborate and ask questions is key.\n\nA robust initial demo of the pelican swarm benchmark is built at `loops/pelican-swarm-benchmark/`, which may help as groundwork. Your overall goal should be to run the pelican demo at 64GB RAM, with a much more complex inference setup (way longer sessions, way more interactions between agents, non-deterministic loops and decision points, etc.), and have this produce something that anyone can seamlessly analyze. Don't worry about the result so much as our ability to work with it. This core capability will allow us to produce a much better result later.\n\nAs before, implement in a way that produces a highly performant core, an opinionated and flexible common adapter layer, as well as extension points that allow the domain at hand to be modeled easily.",
          "before": "Continue to build towards goals below.\n\nOur last few runs have been very successful. The next one adds another core concept to the new library: inference. The {brief} and its companion documentation describe how this should be represented.\n\nThis is an incredibly powerful concept as most human users are completely missing the point of how inference can be optimized. It should be simple enough for a novice to get value from close to install time. Think, \"why did my model do something different today?\" It should be powerful enough for an advanced user to build complex domain representations on top of. Think, \"change three variables, replay this portion of the loop, then analyze results over millions of interactions.\" The ability to collaborate and ask questions is key.\n\nA robust demo of the pelican run has been built out that may help as groundwork. Your overall goal should be to run the pelican demo at 64GB RAM, with a much more complex inference setup (way longer sessions, way more interactions between agents, non-deterministic loops and decision points, etc.), and have this produce something that anyone can seamlessly analyze. Don't worry about the result so much as our ability to work with it. This core capability will allow us to produce a much better result later.\n\nAs before, implement in a way that produces a highly performant core, an opinionated and flexible common adapter layer, as well as extension points that allow the domain at hand to be modeled easily.",
          "field": "prompts.domain.continue"
        },
        {
          "after": "Our last few runs have been very successful. The next one adds another core concept to the new library: inference. The {brief} and its companion documentation describe how this should be represented.\n\nThis is an incredibly powerful concept as most human users are completely missing the point of how inference can be optimized. It should be simple enough for a novice to get value from close to install time. Think, \"why did my model do something different today?\" It should be powerful enough for an advanced user to build complex domain representations on top of. Think, \"change three variables, replay this portion of the loop, then analyze results over millions of interactions.\" The ability to collaborate and ask questions is key.\n\nA robust initial demo of the pelican swarm benchmark is built at `loops/pelican-swarm-benchmark/`, which may help as groundwork. Your overall goal should be to run the pelican demo at 64GB RAM, with a much more complex inference setup (way longer sessions, way more interactions between agents, non-deterministic loops and decision points, etc.), and have this produce something that anyone can seamlessly analyze. Don't worry about the result so much as our ability to work with it. This core capability will allow us to produce a much better result later.\n\nAs before, implement in a way that produces a highly performant core, an opinionated and flexible common adapter layer, as well as extension points that allow the domain at hand to be modeled easily.",
          "before": "Our last few runs have been very successful. The next one adds another core concept to the new library: inference. The {brief} and its companion documentation describe how this should be represented.\n\nThis is an incredibly powerful concept as most human users are completely missing the point of how inference can be optimized. It should be simple enough for a novice to get value from close to install time. Think, \"why did my model do something different today?\" It should be powerful enough for an advanced user to build complex domain representations on top of. Think, \"change three variables, replay this portion of the loop, then analyze results over millions of interactions.\" The ability to collaborate and ask questions is key.\n\nA robust demo of the pelican run has been built out that may help as groundwork. Your overall goal should be to run the pelican demo at 64GB RAM, with a much more complex inference setup (way longer sessions, way more interactions between agents, non-deterministic loops and decision points, etc.), and have this produce something that anyone can seamlessly analyze. Don't worry about the result so much as our ability to work with it. This core capability will allow us to produce a much better result later.\n\nAs before, implement in a way that produces a highly performant core, an opinionated and flexible common adapter layer, as well as extension points that allow the domain at hand to be modeled easily.",
          "field": "prompts.domain.first"
        },
        {
          "after": "Continue to build towards goals below.\n\nOur last few runs have been very successful. The next one adds another core concept to the new library: inference. The {brief} and its companion documentation describe how this should be represented.\n\nThis is an incredibly powerful concept as most human users are completely missing the point of how inference can be optimized. It should be simple enough for a novice to get value from close to install time. Think, \"why did my model do something different today?\" It should be powerful enough for an advanced user to build complex domain representations on top of. Think, \"change three variables, replay this portion of the loop, then analyze results over millions of interactions.\" The ability to collaborate and ask questions is key.\n\nA robust initial demo of the pelican swarm benchmark is built at `loops/pelican-swarm-benchmark/`, which may help as groundwork. Your overall goal should be to run the pelican demo at 64GB RAM, with a much more complex inference setup (way longer sessions, way more interactions between agents, non-deterministic loops and decision points, etc.), and have this produce something that anyone can seamlessly analyze. Don't worry about the result so much as our ability to work with it. This core capability will allow us to produce a much better result later.\n\nAs before, implement in a way that produces a highly performant core, an opinionated and flexible common adapter layer, as well as extension points that allow the domain at hand to be modeled easily.",
          "before": "Continue to build towards goals below.\n\nOur last few runs have been very successful. The next one adds another core concept to the new library: inference. The {brief} and its companion documentation describe how this should be represented.\n\nThis is an incredibly powerful concept as most human users are completely missing the point of how inference can be optimized. It should be simple enough for a novice to get value from close to install time. Think, \"why did my model do something different today?\" It should be powerful enough for an advanced user to build complex domain representations on top of. Think, \"change three variables, replay this portion of the loop, then analyze results over millions of interactions.\" The ability to collaborate and ask questions is key.\n\nA robust demo of the pelican run has been built out that may help as groundwork. Your overall goal should be to run the pelican demo at 64GB RAM, with a much more complex inference setup (way longer sessions, way more interactions between agents, non-deterministic loops and decision points, etc.), and have this produce something that anyone can seamlessly analyze. Don't worry about the result so much as our ability to work with it. This core capability will allow us to produce a much better result later.\n\nAs before, implement in a way that produces a highly performant core, an opinionated and flexible common adapter layer, as well as extension points that allow the domain at hand to be modeled easily.",
          "field": "prompts.domain.inlineContinue"
        },
        {
          "after": "Our last few runs have been very successful. The next one adds another core concept to the new library: inference. The {brief} and its companion documentation describe how this should be represented.\n\nThis is an incredibly powerful concept as most human users are completely missing the point of how inference can be optimized. It should be simple enough for a novice to get value from close to install time. Think, \"why did my model do something different today?\" It should be powerful enough for an advanced user to build complex domain representations on top of. Think, \"change three variables, replay this portion of the loop, then analyze results over millions of interactions.\" The ability to collaborate and ask questions is key.\n\nA robust initial demo of the pelican swarm benchmark is built at `loops/pelican-swarm-benchmark/`, which may help as groundwork. Your overall goal should be to run the pelican demo at 64GB RAM, with a much more complex inference setup (way longer sessions, way more interactions between agents, non-deterministic loops and decision points, etc.), and have this produce something that anyone can seamlessly analyze. Don't worry about the result so much as our ability to work with it. This core capability will allow us to produce a much better result later.\n\nAs before, implement in a way that produces a highly performant core, an opinionated and flexible common adapter layer, as well as extension points that allow the domain at hand to be modeled easily.",
          "before": "Our last few runs have been very successful. The next one adds another core concept to the new library: inference. The {brief} and its companion documentation describe how this should be represented.\n\nThis is an incredibly powerful concept as most human users are completely missing the point of how inference can be optimized. It should be simple enough for a novice to get value from close to install time. Think, \"why did my model do something different today?\" It should be powerful enough for an advanced user to build complex domain representations on top of. Think, \"change three variables, replay this portion of the loop, then analyze results over millions of interactions.\" The ability to collaborate and ask questions is key.\n\nA robust demo of the pelican run has been built out that may help as groundwork. Your overall goal should be to run the pelican demo at 64GB RAM, with a much more complex inference setup (way longer sessions, way more interactions between agents, non-deterministic loops and decision points, etc.), and have this produce something that anyone can seamlessly analyze. Don't worry about the result so much as our ability to work with it. This core capability will allow us to produce a much better result later.\n\nAs before, implement in a way that produces a highly performant core, an opinionated and flexible common adapter layer, as well as extension points that allow the domain at hand to be modeled easily.",
          "field": "prompts.domain.inlineFirst"
        },
        {
          "after": "amended",
          "before": "review override",
          "field": "settings.origins.continue"
        },
        {
          "after": "amended",
          "before": "review override",
          "field": "settings.origins.first"
        }
      ],
      "eventId": "ev-c625b00fcf341c66",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "e01d3c27b7beb746ce0d81acec60d0fdc1199d1858bcd5f5aebf5b6eb034ca83",
      "newRevision": 2,
      "priorDefinitionSha256": "8d99c60674dafde1b60af680efbc2653b131134cdf8a414c2301123e62eab2f1",
      "priorRevision": 1,
      "reason": "The user revised the first and continue texts to point at the Pelican swarm benchmark's folder before the run starts."
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-19T01:25:26Z",
      "causalOrder": [
        "2026-12-19T01:25:26Z",
        "land-res-b72ad935b155bd"
      ],
      "changes": [],
      "eventId": "land-res-b72ad935b155bd",
      "eventRef": "land-res-b72ad935b155bd",
      "kind": "result-recorded",
      "newDefinitionSha256": "e01d3c27b7beb746ce0d81acec60d0fdc1199d1858bcd5f5aebf5b6eb034ca83",
      "newRevision": 2,
      "priorDefinitionSha256": "e01d3c27b7beb746ce0d81acec60d0fdc1199d1858bcd5f5aebf5b6eb034ca83",
      "priorRevision": 2,
      "reason": "Landed getintheloop-discovery-north-star at cf0c172a768c7790f17fc43bbe30917ef47e93f6"
    }
  ],
  "definitionSha256": "e01d3c27b7beb746ce0d81acec60d0fdc1199d1858bcd5f5aebf5b6eb034ca83",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-19T01:25:26Z",
        "land-res-b72ad935b155bd"
      ],
      "consumedRevision": [
        "2026-12-19T01:25:26Z",
        "land-res-b72ad935b155bd"
      ],
      "publicationState": [
        "2026-12-19T01:25:26Z",
        "land-res-b72ad935b155bd"
      ],
      "resultRevision": [
        "2026-12-19T01:25:26Z",
        "land-res-b72ad935b155bd"
      ],
      "status": [
        "2026-12-19T01:25:26Z",
        "land-res-b72ad935b155bd"
      ],
      "summary": [
        "2026-12-19T01:25:26Z",
        "land-res-b72ad935b155bd"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "e01d3c27b7beb746ce0d81acec60d0fdc1199d1858bcd5f5aebf5b6eb034ca83",
    "consumedRevision": 2,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "cf0c172a768c7790f17fc43bbe30917ef47e93f6",
    "scope": null,
    "status": "completed",
    "summary": "Domain run getintheloop-discovery-north-star landed at cf0c172a768c7790f17fc43bbe30917ef47e93f6."
  },
  "runs": [
    {
      "at": "2026-12-18T03:44:13Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "nmkrkkkvvmvkvpqnsmsnwlwyumpxznyz",
      "briefRevision": 2,
      "causalOrder": [
        "2026-12-18T03:44:13Z",
        "0-launch",
        "6cd846d4d02812"
      ],
      "client": "codex",
      "definitionSha256": "e01d3c27b7beb746ce0d81acec60d0fdc1199d1858bcd5f5aebf5b6eb034ca83",
      "effort": "ultra",
      "eventId": "launch-run-6cd846d4d02812",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "runId": "getintheloop-discovery-north-star",
      "session": "daf1572a-4013-4f83-b5ec-ce8ed01401b2",
      "startedAt": "2026-12-18T03:44:13Z",
      "status": "running",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-19T01:25:26Z",
      "attempt": 2,
      "briefRevision": 2,
      "causalOrder": [
        "2026-12-19T01:25:26Z",
        "1-land",
        "b72ad935b155bd"
      ],
      "definitionSha256": "e01d3c27b7beb746ce0d81acec60d0fdc1199d1858bcd5f5aebf5b6eb034ca83",
      "endedAt": "2026-12-18T22:29:11Z",
      "eventId": "land-run-b72ad935b155bd",
      "landedRevision": "cf0c172a768c7790f17fc43bbe30917ef47e93f6",
      "phase": "domain",
      "runId": "getintheloop-discovery-north-star",
      "status": "established",
      "usage": {
        "source": "single-getintheloop-discovery-north-star/turns.jsonl",
        "unknownTurns": 0,
        "usd": 749.9839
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
      "bindingPoint": "admission",
      "phase": "setup",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "at": "2026-12-18T03:44:13Z",
      "attempt": 1,
      "baseRevision": "nmkrkkkvvmvkvpqnsmsnwlwyumpxznyz",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-18T03:44:13Z",
        "0-launch",
        "6cd846d4d02812"
      ],
      "client": "codex",
      "definitionSha256": "e01d3c27b7beb746ce0d81acec60d0fdc1199d1858bcd5f5aebf5b6eb034ca83",
      "effort": "ultra",
      "eventId": "launch-bind-6cd846d4d02812",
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
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "codex",
        "session": "daf1572a-4013-4f83-b5ec-ce8ed01401b2"
      },
      "revision": 2,
      "run": "getintheloop-discovery-north-star",
      "selectionRule": "new",
      "state": "running",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-19T01:25:26Z",
      "attempt": 2,
      "causalOrder": [
        "2026-12-19T01:25:26Z",
        "1-land",
        "b72ad935b155bd"
      ],
      "definitionSha256": "e01d3c27b7beb746ce0d81acec60d0fdc1199d1858bcd5f5aebf5b6eb034ca83",
      "eventId": "land-bind-b72ad935b155bd",
      "landedRevision": "cf0c172a768c7790f17fc43bbe30917ef47e93f6",
      "phase": "domain",
      "revision": 2,
      "run": "getintheloop-discovery-north-star",
      "state": "completed"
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
