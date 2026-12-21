---
format: durable-brief/v1
briefId: getintheloop-causal-graph-north-star
revision: 1
definitionSha256: 176b3a7e97a36a02ec0ff5d5d0f2c05037f717d31da81c87318feceb7d14ae11
predecessor: null
recordKind: runnable
---

# getintheloop.org — Make consequences part of the programming model

**A north star for the causal graph · 16 December 2026**
For the people and agents building `in-the-loop` and the runtime behind getintheloop.org

> Give every agent the ability to ask “What would this change?”, follow the answer back to evidence, and find a better way to achieve its goal before committing to new work.

## The ambition

Imagine opening a pull request that changes how an autonomous system works. The author has cut model effort, adjusted a retry rule and changed the instructions for a reviewer. The diff is twelve lines. It affects months of accumulated work.

A maintainer selects one conclusion they cannot afford to lose and asks **“Can we still defend this?”** The system shows the earliest decision that matters, identifies which pieces of evidence survive and suggests a narrower edit. The author tries the alternative. A teammate reproduces the comparison offline. Together they authorize the one experiment that would resolve their disagreement.

Give an agent that same experience inside its development loop. It should be able to try twenty ideas, discard eighteen on evidence, explain the trade-off between the remaining two and leave the next agent a verifiable record of what it learned.

**Make the causal graph a first-class abstraction in the Rust engine and the principal way people and agents explore a run.** The journal records what happened. The graph explains which decisions depended on it. A fork lets us investigate what could change. A verified experiment expands what we can say on the next fork.

This extends the [original product vision](https://github.com/pilifs/in-the-loop/blob/2304d0404c391d1d6e96fdd5c49183ccdf551bd5/briefs/accepted/getintheloop-north-star.md#the-first-release) and the [direction for the runtime and Python interface](https://github.com/pilifs/in-the-loop/blob/2304d0404c391d1d6e96fdd5c49183ccdf551bd5/briefs/accepted/getintheloop-north-star-2.md#L389-L396). Choose the engineering sequence that best advances the experience. The examples below illustrate the destination. The team owns the design. Start where the current implementation ends and work through one real decision from live capture to a verified alternative. Keep the current factory authoritative while the new path earns trust in shadow.

## The review we want to open

Here is a real reason to build this. In one factory session, work on Apache Pulsar paused while the agent worked on Resilience4j. Later, the agent resumed the Pulsar review and the published assessment cited a different test. Here is how we want the product to explain the proposed reduction in effort on Resilience4j.

> **Why would changing Resilience4j reopen nine Pulsar conclusions?**
>
> Both Pulsar tests had already been requested. Their requests still match. The final choice of which result to cite came after the edited turn in a shared conversation. We can keep the measurements. We need fresh support for the review that selected them.

```mermaid
flowchart TD
    A["Pulsar review begins"] --> B["Two tests requested"]
    A --> C["Session continues on Resilience4j"]
    E["Proposed effort change"] --> C
    B --> D["Recorded test results"]
    C --> F["Pulsar review resumes"]
    D --> F
    F --> G["Select evidence to cite"]
    G --> H["Nine publication links need support"]
    D --> I["Measurements remain available"]
```

The [recorded experiment](https://github.com/pilifs/in-the-loop/blob/2304d0404c391d1d6e96fdd5c49183ccdf551bd5/llm-dlc/loops/getintheloop-north-star-results.md#L802-L836) establishes this dependency. How the agent would actually choose after the edit remains open. That distinction should be obvious from the first screen.

A reviewer should be able to follow the nine conclusions back to the intervention, continue forward to every other affected project, then ask a harder question. **Could we isolate the two conversations in future runs and preserve the useful context through an explicit handoff?** The graph should help design the next version of the loop.

## Four ways to use the same graph

| What the user asks | What a useful answer contains |
|---|---|
| **Explain** — Why do we believe this? | The deciding rule, exact observations, relevant context, evidence sources and any assumptions needed to reach the conclusion. |
| **Predict impact** — What would this edit disturb? | The first differences on each independent path, outcomes we can recompute, evidence that still applies, and the first point on each path where knowledge runs out. |
| **Design a change** — How can I achieve this goal while protecting these conclusions? | Implementable alternatives, their collateral effects and the constraints that make some requests impossible. |
| **Learn** — What is worth running next? | A proposed experiment, the uncertainty it can resolve, which competing plans would benefit, what it may cost and what will remain open either way. |

A maintainer may start with a surprising verdict. An agent may start with a budget. Both should reach the same evidence and be able to challenge the same assumptions.

## Let agents program with consequences

A small vocabulary should compose into work the runtime authors never anticipated. Keep Python expressive enough for agents to build their own analyses and share the useful ones as ordinary versioned code.

The following is an **illustrative interface**. It describes the capabilities we want to make natural.

```python
history = loop.open("factory", at=revision).verify()
protected = history.claims.where(verdict="refuted")

candidate = history.fork(policy={"review.effort": "medium"})
impact = candidate.analyze()

for change in impact.first_divergences():
    print(change.request, change.affected_conclusions)

print(impact.explain(claim, through="publication"))
print(impact.reusable_evidence())
print(impact.unresolved())

plans = history.plan(
    goal=reduce_review_cost,
    preserve=protected.including("publication"),
    choices=allowed_policy_edits,
    minimize="fresh_execution_cost",
)
for plan in plans:
    print(plan.tradeoffs, plan.next_experiment())

comparison = history.compare(candidate, *plans)
comparison.verify(mode="full_replay")
```

A developer should be able to write a dozen lines that answer a question we never thought to put in the CLI. The UI, an agent session and an independent offline reader should agree on the answer. A preview must say what remains to be checked. A successful comparison must distinguish matching intent, supported outcomes, evidence gaps and permission to act.

The planning call returns proposals. Historical analysis performs no external work. When an authorized worker returns a receipt, attach it to its own branch. Show what the new evidence resolved, where it contradicted a prediction and which other proposals can now benefit.

## What the runtime needs to know

**Make each consequential decision explainable at the moment it happens.** A future reviewer should be able to reconstruct what the decision could see, what rule it used, what it chose and what it asked the outside world to do.

```mermaid
flowchart TD
    A["Ordered inputs and observations"] --> B["Versioned decision rule"]
    B --> C["Commit decision, dependencies and requests"]
    C --> D["Causal graph at a pinned revision"]
    C --> E["Authorized live dispatch"]
    E --> F["Worker or model receipt"]
    F --> A
    D --> G["Explain a conclusion"]
    D --> H["Fork a proposed change"]
    G --> I["Compare evidence and gaps"]
    H --> I
    I --> J["Propose the next experiment"]
```

Record the facts that establish a dependency as part of the same commit as the decision. For older histories, distinguish links reconstructed from receipts from those recorded at execution. The journal should contain enough information to rebuild the graph. Indexes, snapshots and materialized views should make it fast to navigate. Keep large artifacts in immutable storage and bind them by digest. A branch identifies its parent, fork point, intervention and new evidence. The original run stays intact. Preserve the identity of an external action across retries and changes in batching. If an acknowledgement was lost, reconcile the original attempt before asking a worker to repeat it.

| Layer | Responsibility |
|---|---|
| **Rust runtime** | Own ordered histories, stable identities, committed dependencies, replay, branching, impact propagation and incremental evaluation. Give each atomic decision one owner. Make cross-owner dependencies explicit. |
| **Versioned rules and adapters** | Define the meaning of inputs, actions, observations and equivalence for a domain. Keep Java proof terminology in the factory. Preserve old rule versions so historical decisions retain their meaning. |
| **Python** | Express goals, compose queries, test hypotheses, propose policies and coordinate authorized experiments. Keep an independent comparison during migration. |
| **Review surfaces** | Show the consequential difference first. Let the reader inspect supporting paths, evidence and omissions on demand, and return a verified alternative to the author. |

Build on the [existing Rust owner](https://github.com/pilifs/in-the-loop/blob/2304d0404c391d1d6e96fdd5c49183ccdf551bd5/engine/src/lib.rs), [journal](https://github.com/pilifs/in-the-loop/blob/2304d0404c391d1d6e96fdd5c49183ccdf551bd5/engine/src/journal.rs) and [turn rule](https://github.com/pilifs/in-the-loop/blob/2304d0404c391d1d6e96fdd5c49183ccdf551bd5/engine/src/turns.rs). Use the [Python graph](https://github.com/pilifs/in-the-loop/blob/2304d0404c391d1d6e96fdd5c49183ccdf551bd5/llm-dlc/tools/loop_review/path_graph.py), [evidence matching](https://github.com/pilifs/in-the-loop/blob/2304d0404c391d1d6e96fdd5c49183ccdf551bd5/llm-dlc/tools/loop_review/finite_match.py) and [planner](https://github.com/pilifs/in-the-loop/blob/2304d0404c391d1d6e96fdd5c49183ccdf551bd5/llm-dlc/tools/loop_review/finite_forks.py) as working references. Reconcile with the latest checkout before extending them. Move a complete behaviour across the boundary, establish agreement, then retire the duplicate production path.

## The hard part is knowing when a difference matters

### A decision depends on what it could see

Suppose a reviewer selects the first qualifying result. Recording only the winner loses an essential input. What else had arrived by then? Which alternatives were absent, ineligible or still pending? A new result arriving earlier can change the selection even when every byte of the original winner is intact.

Record the observable set or a verifiable way to reconstruct it, the selection rule and the ordering facts it relied on. Apply the same principle to queues, timers, shared budgets, retries and the context visible when a conversation resumes. Where the evidence cannot establish ordering, expose the ambiguity. Independent branches can have different first divergences.

### A changed request can leave an unchanged conclusion

Start conservatively. Reuse an observation only when the relevant request and context match under an explicit rule. A changed prompt cannot inherit its old reply. A missing record stays unknown. Evidence can survive even when the rule that interprets it changes.

Then push further. Imagine two different setup procedures that produce byte-identical artifacts. A downstream checker that only consumes those bytes under the same configuration may be able to reuse its result. An agent that also read the setup logs may need another turn. **Allow the paths to converge for one consumer while they remain distinct for the other.**

Make each justification inspectable. Prefer exact matching where sufficient. Explore bounded equivalence proofs where a conservative invalidation is expensive. Retain both histories and the assumptions under which the result transfers. A newly observed branch can also introduce work the old graph never contained. Discover those dependencies as execution proceeds.

### A verified claim has a scope

A conclusion can remain refuted, become unsupported, or be reconsidered under a new rule. Those are different outcomes. Preserve who observed each fact, what they attested to, which inputs were withheld and which facts came from reconstruction. A local signature attests to a local observation. Any stronger claim needs its own evidence.

A shared explanation should remain useful when a recipient lacks access to part of the history. Reveal the boundary of what they can independently verify without disclosing private inputs. Make the cost of uncertainty visible to the person deciding whether to obtain more evidence.

## Teach the system to work backwards

Two plans in the [four-project experiment](https://github.com/pilifs/in-the-loop/blob/2304d0404c391d1d6e96fdd5c49183ccdf551bd5/llm-dlc/loops/getintheloop-north-star-results.md#L38-L60) each changed four requests and reached the same eleven questions. One could support three decisions with earlier experiments. The other could support all eleven. The difference was already present in the evidence the team owned.

Let an agent declare a goal, the conclusions it promises to preserve, the interventions it may make and the resources it can spend. Search for a small set of defensible alternatives. A useful plan may change more requests and require fewer new executions. One shared experiment may resolve uncertainty for several plans.

Require every proposal to correspond to a rule someone could actually deploy. A list of historical job IDs can explain a result while offering no rule for tomorrow. If two indistinguishable inputs require contradictory choices, show the pair to the author. They may need to expose a new input, relax a constraint or abandon the change.

Distinguish the cheapest plan found from a proven minimum over a stated search space. When future cost depends on unknown model behaviour, show the assumptions and the next observation that could change the ranking. Historical elapsed time is useful context. It cannot establish the savings of a hypothetical run.

## The demonstration to aim for

**Can we spend less on reviews without losing a single supported refutation or the evidence behind its publication?**

Freeze the reader. Give a teammate a newly collected factory history from projects outside the examples, including a shared session and at least one supported refutation. Supply the cohort, rule versions, evidence references, parent reviews and trust policy as data. The December examples should keep working as regression cases.

Let the teammate choose the proposed edit. We should be able to watch them discover a surprising dependency, challenge its basis and ask for an alternative. If the goal is infeasible within the allowed edits, a reproducible explanation of the conflict is a successful review. If the best answer depends on fresh work, show what is worth authorizing and why.

Follow one approved experiment back into the comparison. Have another machine reproduce the updated answer from the permitted evidence and return a competing fork. The same reader should handle both histories without editing source code or adding another command. Check that a deliberate omission leaves a visible gap and that incremental evaluation agrees with full replay, including the unknowns.

Then let the factory use the same machinery to review its own development process. When should two briefs share a session? Where would an explicit handoff save more in future re-verification than it costs in lost context? Which later decisions would need fresh support? The more of that investigation a team can express in a short script, the more general the engine has become.

## How to steer the work

Our primary measure remains **time from a proposed change to a trustworthy account of its consequences**. Aim for a checked incremental review in under a second on a representative history. Make exploration fast enough that an agent can compare alternatives while writing the change. The existing [179 ms repeated check and 4.01 s first verification](https://github.com/pilifs/in-the-loop/blob/2304d0404c391d1d6e96fdd5c49183ccdf551bd5/llm-dlc/loops/getintheloop-north-star-results.md#L53-L60) give us two useful starting measurements on one prepared example.

Report the first verified difference, complete comparison and initial history load separately. Keep the denominator visible alongside latency. Track which protected conclusions retained support, which were reopened, what was outside the analysis, and the actual cost of fresh work. Count avoided execution only against a defined comparison. Never reward a faster answer obtained by dropping the difficult cases.

Use judgment about where to push next. Favor advances that make a new kind of consequence explainable, eliminate a source of disagreement between live work and replay, reduce the evidence needed to settle a real decision, or let an unfamiliar workflow use the same primitives. Preserve a small set of decisive counterexamples alongside the historical runs. A new example earns its place when it changes what the general system can do.

**The long-term opportunity is for a team to accumulate knowledge that survives changes to the loop itself.** Every well-recorded experiment should make a future decision easier to defend. The clearest sign we have succeeded will be an agent that discovers a consequence we never programmed a report for, proposes a better change, and hands us the evidence to check it ourselves.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "getintheloop-causal-graph-north-star",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "commissioned"
    },
    "predecessor": null,
    "queueName": "getintheloop-causal-graph-north-star",
    "revision": 1
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to work towards the goals below\n\nLast run moved us significantly closer to our north star goals by building out a performant core engine. We have also made a smaller, foundational investment in laying the foundation towards our future user-facing architecture built out on top of this core engine.\n\nI'd like to shift focus now to driving product value while keeping end user experience in mind. There are three major goals: (1) Make consequences a first-class primitive of the programming model, enabling simple and extremely complex queries against agentic workflows. The attached brief ({brief}) primarily covers this goal. (2) Build this out, and refactor existing capabilities, in a way that aligns with our user / agent experience aspirations. Installing and using the product for the first time should be incredibly simple and feel accessible. Scaling it out to unlock industry-leading solutions should be performant and feel empowering. This is represented in the foundational investment we've made towards the future architecture after the last brief completed, with more details in the private handoff referenced below. (3) Address any issues or tech debt left by previous work. You can find most of this in reviews referenced below.\n\nThis work is intended to be a north star, not a checklist. Use your judgement on how you approach it. Focus on capturing the intent of the strategic direction and on advancing our transformative product capability. At times, next steps may appear to call for external input, but you should work through stuff yourself whenever possible. I trust you and want you to go as far as you can within the spirit of the opportunity. Be aspirational with how you approach the work to maximize quality and efficiency.\n\nInternal advisor reviews:\n\n~/.cache/in-the-loop/advisor/north-star-2-progress-2026-12-16.md\n~/.gemini/antigravity-cli/brain/4e845798-efd9-4e2e-98ee-f174cf5c2176/north-star-2-review-log.md\n\nExternal expert review:\n\n~/code/scripts/analysis/getintheloop-engineering-review-2026-12-17.md\n~/code/scripts/analysis/getintheloop-review-checks.py\n\nPrivate handoff from foundational architecture refactor:\n\n/home/filip/.codex/memories/in-the-loop/engine-foundation.md\n\nLast north star brief run:\n\n~/code/in-the-loop/.git/itl-writer-v1/run-inputs/0edef6107be5815e3804b2d94747f70c43202cd8f04c4d9b5080504e9be66e93",
      "continueInline": true,
      "first": "Last run moved us significantly closer to our north star goals by building out a performant core engine. We have also made a smaller, foundational investment in laying the foundation towards our future user-facing architecture built out on top of this core engine.\n\nI'd like to shift focus now to driving product value while keeping end user experience in mind. There are three major goals: (1) Make consequences a first-class primitive of the programming model, enabling simple and extremely complex queries against agentic workflows. The attached brief ({brief}) primarily covers this goal. (2) Build this out, and refactor existing capabilities, in a way that aligns with our user / agent experience aspirations. Installing and using the product for the first time should be incredibly simple and feel accessible. Scaling it out to unlock industry-leading solutions should be performant and feel empowering. This is represented in the foundational investment we've made towards the future architecture after the last brief completed, with more details in the private handoff referenced below. (3) Address any issues or tech debt left by previous work. You can find most of this in reviews referenced below.\n\nThis work is intended to be a north star, not a checklist. Use your judgement on how you approach it. Focus on capturing the intent of the strategic direction and on advancing our transformative product capability. At times, next steps may appear to call for external input, but you should work through stuff yourself whenever possible. I trust you and want you to go as far as you can within the spirit of the opportunity. Be aspirational with how you approach the work to maximize quality and efficiency.\n\nInternal advisor reviews:\n\n~/.cache/in-the-loop/advisor/north-star-2-progress-2026-12-16.md\n~/.gemini/antigravity-cli/brain/4e845798-efd9-4e2e-98ee-f174cf5c2176/north-star-2-review-log.md\n\nExternal expert review:\n\n~/code/scripts/analysis/getintheloop-engineering-review-2026-12-17.md\n~/code/scripts/analysis/getintheloop-review-checks.py\n\nPrivate handoff from foundational architecture refactor:\n\n/home/filip/.codex/memories/in-the-loop/engine-foundation.md\n\nLast north star brief run:\n\n~/code/in-the-loop/.git/itl-writer-v1/run-inputs/0edef6107be5815e3804b2d94747f70c43202cd8f04c4d9b5080504e9be66e93",
      "firstInline": true,
      "inlineContinue": "Continue to work towards the goals below\n\nLast run moved us significantly closer to our north star goals by building out a performant core engine. We have also made a smaller, foundational investment in laying the foundation towards our future user-facing architecture built out on top of this core engine.\n\nI'd like to shift focus now to driving product value while keeping end user experience in mind. There are three major goals: (1) Make consequences a first-class primitive of the programming model, enabling simple and extremely complex queries against agentic workflows. The attached brief ({brief}) primarily covers this goal. (2) Build this out, and refactor existing capabilities, in a way that aligns with our user / agent experience aspirations. Installing and using the product for the first time should be incredibly simple and feel accessible. Scaling it out to unlock industry-leading solutions should be performant and feel empowering. This is represented in the foundational investment we've made towards the future architecture after the last brief completed, with more details in the private handoff referenced below. (3) Address any issues or tech debt left by previous work. You can find most of this in reviews referenced below.\n\nThis work is intended to be a north star, not a checklist. Use your judgement on how you approach it. Focus on capturing the intent of the strategic direction and on advancing our transformative product capability. At times, next steps may appear to call for external input, but you should work through stuff yourself whenever possible. I trust you and want you to go as far as you can within the spirit of the opportunity. Be aspirational with how you approach the work to maximize quality and efficiency.\n\nInternal advisor reviews:\n\n~/.cache/in-the-loop/advisor/north-star-2-progress-2026-12-16.md\n~/.gemini/antigravity-cli/brain/4e845798-efd9-4e2e-98ee-f174cf5c2176/north-star-2-review-log.md\n\nExternal expert review:\n\n~/code/scripts/analysis/getintheloop-engineering-review-2026-12-17.md\n~/code/scripts/analysis/getintheloop-review-checks.py\n\nPrivate handoff from foundational architecture refactor:\n\n/home/filip/.codex/memories/in-the-loop/engine-foundation.md\n\nLast north star brief run:\n\n~/code/in-the-loop/.git/itl-writer-v1/run-inputs/0edef6107be5815e3804b2d94747f70c43202cd8f04c4d9b5080504e9be66e93",
      "inlineFirst": "Last run moved us significantly closer to our north star goals by building out a performant core engine. We have also made a smaller, foundational investment in laying the foundation towards our future user-facing architecture built out on top of this core engine.\n\nI'd like to shift focus now to driving product value while keeping end user experience in mind. There are three major goals: (1) Make consequences a first-class primitive of the programming model, enabling simple and extremely complex queries against agentic workflows. The attached brief ({brief}) primarily covers this goal. (2) Build this out, and refactor existing capabilities, in a way that aligns with our user / agent experience aspirations. Installing and using the product for the first time should be incredibly simple and feel accessible. Scaling it out to unlock industry-leading solutions should be performant and feel empowering. This is represented in the foundational investment we've made towards the future architecture after the last brief completed, with more details in the private handoff referenced below. (3) Address any issues or tech debt left by previous work. You can find most of this in reviews referenced below.\n\nThis work is intended to be a north star, not a checklist. Use your judgement on how you approach it. Focus on capturing the intent of the strategic direction and on advancing our transformative product capability. At times, next steps may appear to call for external input, but you should work through stuff yourself whenever possible. I trust you and want you to go as far as you can within the spirit of the opportunity. Be aspirational with how you approach the work to maximize quality and efficiency.\n\nInternal advisor reviews:\n\n~/.cache/in-the-loop/advisor/north-star-2-progress-2026-12-16.md\n~/.gemini/antigravity-cli/brain/4e845798-efd9-4e2e-98ee-f174cf5c2176/north-star-2-review-log.md\n\nExternal expert review:\n\n~/code/scripts/analysis/getintheloop-engineering-review-2026-12-17.md\n~/code/scripts/analysis/getintheloop-review-checks.py\n\nPrivate handoff from foundational architecture refactor:\n\n/home/filip/.codex/memories/in-the-loop/engine-foundation.md\n\nLast north star brief run:\n\n~/code/in-the-loop/.git/itl-writer-v1/run-inputs/0edef6107be5815e3804b2d94747f70c43202cd8f04c4d9b5080504e9be66e93",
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
      "client": "review override",
      "continue": "review override",
      "cycles": "built-in",
      "earlySetup": "built-in",
      "effort": "review override",
      "first": "review override",
      "generate": "built-in",
      "generateClient": "built-in",
      "generateCompactAt": "built-in",
      "generateEffort": "built-in",
      "generateKind": "built-in",
      "generateSession": "built-in",
      "generatedBrief": "built-in",
      "handover": "kind product",
      "handoverCompactAt": "kind product",
      "holdAfter": "review override",
      "kind": "inferred from content",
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

- **Brief ID:** `getintheloop-causal-graph-north-star` · **Revision:** `1` · **Record kind:** `runnable`
- **Definition SHA-256:** `176b3a7e97a36a02ec0ff5d5d0f2c05037f717d31da81c87318feceb7d14ae11`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `dc97b3bd9cc724faf94121642cfef1cc9a7216c1`

Domain run getintheloop-causal-graph-north-star landed at dc97b3bd9cc724faf94121642cfef1cc9a7216c1.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | codex / gpt-6.3-astra (ultra) | `c0428e51-cac` | $283.26 | `dc97b3bd9cc7` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | new | phase-start | `c0428e51-cac6-479d-b90f-3bb80969d0b3` | — |
| review | inactive | disabled | admission | `—` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-17T14:52:07Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Third north-star pass for getintheloop.org: make consequences (the causal graph) a first-class primitive of the engine and its Python interf… |
| 2026-12-18T03:43:18Z | 1 → 1 | result-recorded | brief_queue.py | result-recorded | Landed getintheloop-causal-graph-north-star at dc97b3bd9cc724faf94121642cfef1cc9a7216c1 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [],
  "appliedEvents": {
    "ev-dc78f6dad338c716": {
      "at": "2026-12-17T14:52:07Z",
      "kind": "created"
    },
    "land-bind-f2e5bf8a74117a": {
      "at": "2026-12-18T03:43:18Z",
      "causalOrder": [
        "2026-12-18T03:43:18Z",
        "1-land",
        "f2e5bf8a74117a"
      ],
      "kind": "runtime-binding"
    },
    "land-res-f2e5bf8a74117a": {
      "at": "2026-12-18T03:43:18Z",
      "causalOrder": [
        "2026-12-18T03:43:18Z",
        "land-res-f2e5bf8a74117a"
      ],
      "kind": "result-recorded"
    },
    "land-run-f2e5bf8a74117a": {
      "at": "2026-12-18T03:43:18Z",
      "causalOrder": [
        "2026-12-18T03:43:18Z",
        "1-land",
        "f2e5bf8a74117a"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-4e206bc92a84fa": {
      "at": "2026-12-17T14:53:52Z",
      "causalOrder": [
        "2026-12-17T14:53:52Z",
        "0-launch",
        "4e206bc92a84fa"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-4e206bc92a84fa": {
      "at": "2026-12-17T14:53:52Z",
      "causalOrder": [
        "2026-12-17T14:53:52Z",
        "0-launch",
        "4e206bc92a84fa"
      ],
      "kind": "run-recorded"
    }
  },
  "briefId": "getintheloop-causal-graph-north-star",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-17T14:52:07Z",
      "changes": [],
      "eventId": "ev-dc78f6dad338c716",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "176b3a7e97a36a02ec0ff5d5d0f2c05037f717d31da81c87318feceb7d14ae11",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Third north-star pass for getintheloop.org: make consequences (the causal graph) a first-class primitive of the engine and its Python interface, build toward the user and agent experience on the new architecture, and address leftovers from earlier reviews; the user reviews on develop (no review phase)."
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-18T03:43:18Z",
      "causalOrder": [
        "2026-12-18T03:43:18Z",
        "land-res-f2e5bf8a74117a"
      ],
      "changes": [],
      "eventId": "land-res-f2e5bf8a74117a",
      "eventRef": "land-res-f2e5bf8a74117a",
      "kind": "result-recorded",
      "newDefinitionSha256": "176b3a7e97a36a02ec0ff5d5d0f2c05037f717d31da81c87318feceb7d14ae11",
      "newRevision": 1,
      "priorDefinitionSha256": "176b3a7e97a36a02ec0ff5d5d0f2c05037f717d31da81c87318feceb7d14ae11",
      "priorRevision": 1,
      "reason": "Landed getintheloop-causal-graph-north-star at dc97b3bd9cc724faf94121642cfef1cc9a7216c1"
    }
  ],
  "definitionSha256": "176b3a7e97a36a02ec0ff5d5d0f2c05037f717d31da81c87318feceb7d14ae11",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-18T03:43:18Z",
        "land-res-f2e5bf8a74117a"
      ],
      "consumedRevision": [
        "2026-12-18T03:43:18Z",
        "land-res-f2e5bf8a74117a"
      ],
      "publicationState": [
        "2026-12-18T03:43:18Z",
        "land-res-f2e5bf8a74117a"
      ],
      "resultRevision": [
        "2026-12-18T03:43:18Z",
        "land-res-f2e5bf8a74117a"
      ],
      "status": [
        "2026-12-18T03:43:18Z",
        "land-res-f2e5bf8a74117a"
      ],
      "summary": [
        "2026-12-18T03:43:18Z",
        "land-res-f2e5bf8a74117a"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "176b3a7e97a36a02ec0ff5d5d0f2c05037f717d31da81c87318feceb7d14ae11",
    "consumedRevision": 1,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "dc97b3bd9cc724faf94121642cfef1cc9a7216c1",
    "scope": null,
    "status": "completed",
    "summary": "Domain run getintheloop-causal-graph-north-star landed at dc97b3bd9cc724faf94121642cfef1cc9a7216c1."
  },
  "runs": [
    {
      "at": "2026-12-18T03:43:18Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "knuwslvrlsttupzsxkpmnmkzzxtmrvrk",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-18T03:43:18Z",
        "1-land",
        "f2e5bf8a74117a"
      ],
      "client": "codex",
      "definitionSha256": "176b3a7e97a36a02ec0ff5d5d0f2c05037f717d31da81c87318feceb7d14ae11",
      "effort": "ultra",
      "endedAt": "2026-12-17T22:58:34Z",
      "eventId": "land-run-f2e5bf8a74117a",
      "landedRevision": "dc97b3bd9cc724faf94121642cfef1cc9a7216c1",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "runId": "getintheloop-causal-graph-north-star",
      "session": "c0428e51-cac6-479d-b90f-3bb80969d0b3",
      "startedAt": "2026-12-17T14:53:52Z",
      "status": "established",
      "usage": {
        "source": "single-getintheloop-causal-graph-north-star/turns.jsonl",
        "unknownTurns": 0,
        "usd": 283.2589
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
      "at": "2026-12-18T03:43:18Z",
      "attempt": 1,
      "baseRevision": "knuwslvrlsttupzsxkpmnmkzzxtmrvrk",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-18T03:43:18Z",
        "1-land",
        "f2e5bf8a74117a"
      ],
      "client": "codex",
      "definitionSha256": "176b3a7e97a36a02ec0ff5d5d0f2c05037f717d31da81c87318feceb7d14ae11",
      "effort": "ultra",
      "eventId": "land-bind-f2e5bf8a74117a",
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
      "landedRevision": "dc97b3bd9cc724faf94121642cfef1cc9a7216c1",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "codex",
        "session": "c0428e51-cac6-479d-b90f-3bb80969d0b3"
      },
      "revision": 1,
      "run": "getintheloop-causal-graph-north-star",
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
