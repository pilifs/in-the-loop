---
format: durable-brief/v1
briefId: getintheloop-north-star-2
revision: 1
definitionSha256: 53257d40232e981a8f83ce5b2eedf0b49b7fae1b2a8f8208264957d7b3a427af
predecessor: null
recordKind: runnable
---

# getintheloop.org — GitHub for Loop Engineering

**Product and engineering north star** · 15 December 2026 · Proposal for discussion

> Give every team the ability to review a change to an autonomous loop in seconds, trace a decision back to its evidence, and fork the run at the moment they would have chosen differently.

A loop is a versioned set of instructions, tools, policies and stopping conditions that guides an agent through repeated decisions. The source tells us what the author intended. The run tells us what happened. **We want people to collaborate on both.**

Imagine an agent spending 30 seconds writing a change and 15 minutes waiting to find out whether it helped. Cutting that wait to seconds changes how many ideas a team can test, how small a change can be and how quickly the next agent can learn. Our primary performance measure is **time from a proposed change to a trustworthy account of its consequences**.

The first customer is our own [in-the-loop Java proof factory](https://github.com/pilifs/in-the-loop/blob/develop/ARCHITECTURE.md). It already turns pull requests into claims, runs checks, keeps evidence and distinguishes what changed from what held. We can apply that discipline to the factory itself.

[The product](#the-art-of-the-possible) · [Replay](#one-engine-for-live-work-and-replay) · [Trust](#who-said-what) · [Infrastructure](#how-to-host-it) · [Engineering choices](#engineering-choices-to-test) · [First release](#the-first-release)

## The art of the possible

### A pull request that shows its consequences

A maintainer proposes cutting the job timeout from 20 minutes to 10. Before merging, they see this review.

> **131 recorded jobs crossed the proposed deadline while finishing within the old one. Of those, 127 passed.**
> Another 1,254 jobs lack duration evidence. We cannot say what cancellation, retries or changed queue order would have done.

These are measured counts from the [9 December viewer snapshot](https://github.com/pilifs/in-the-loop-viewer/blob/5b185a6bdf24aa6a58be8e0ed3551af15ea29943/raw/in-the-loop/manifest.json). The policy change is hypothetical. One affected [Spring Framework build](https://github.com/pilifs/in-the-loop-viewer/blob/5b185a6bdf24aa6a58be8e0ed3551af15ea29943/raw/in-the-loop/segments/records/job/000003784-000004530.ndjson#L23) took 19 minutes 26 seconds and passed. A reviewer could fork that run and give upstream builds a longer budget while leaving ordinary jobs at ten minutes. The next review would show which of the 127 historical passes that exception covers and which jobs still need attention.

| Recorded duration | Jobs | What a reviewer knows |
|---|---:|---|
| At most 10 minutes | 1,902 | Within both limits |
| Over 10 through 20 minutes | 131 | Newly over the proposed limit, including 127 passes |
| Over 20 minutes | 55 | Over both limits |
| Unknown | 1,254 | No comparison possible |
| **Total** | **3,342** | **2,088 with recorded durations** |

**The product we want** lets the reviewer open the first changed decision, fork the history there, compare alternative policies and authorize only the new work needed to resolve an uncertainty. A teammate can pull the same evidence and reproduce the comparison locally.

```mermaid
flowchart TD
    PR["Proposed loop change"] --> D["Compare against recorded runs"]
    D --> P["Preserved behaviour"]
    D --> C["Changed decisions"]
    D --> U["Missing evidence"]
    C --> F["Open first divergence"]
    F --> I{"Within declared intent?"}
    I -->|Yes| E["Review supporting evidence"]
    I -->|No| B["Fork at that decision"]
    U --> B
    B --> R["Collect new evidence on the branch"]
    R --> E
    P --> E
```

A mature review might read as follows. **Illustrative only** — these counts describe 48,392 hypothetical runs, classified once each.

| Review outcome | Runs | Reviewer action |
|---|---:|---|
| Preserved on the observations checked | 47,981 | Inspect coverage and exceptions |
| Changed as intended | 372 | Confirm the new behaviour |
| Unexpected difference | 11 | Open the smallest example and investigate |
| Fresh execution needed | 28 | Review cost, permissions and missing inputs |

An invariant violation deserves its own alert regardless of category. A replay can faithfully preserve a bug.

### What teams should be able to do

| Action | Experience |
|---|---|
| **Clone** | Take a loop definition, its permitted history, receipts and evidence offline. Verify what is available and see what is withheld. |
| **Fork** | Start at a recorded decision, change a budget or prompt, and keep the original run intact. |
| **Review** | Declare what may change. See intended differences, surprises, unchanged observations and unexamined cases side by side. |
| **Publish** | Share live progress while sensitive evidence stays private. Reveal eligible material later without rewriting history. |
| **Verify** | Trace an output to its source, a tool result to its evidence and a claim to the checker and bounds that support it. |
| **Improve** | Let the next agent reuse an accepted fix, a failure case or a proof. Make each consequential run a candidate regression test. |

Git remains the home of source and review. A commit can pin a run by digest. The event journal can record thousands of decisions without adding thousands of generated commits to a developer’s history.

## One engine for live work and replay

The runtime owns time, ordering, storage and delivery. Application code decides what should happen next. An illustrative Rust interface captures the boundary.

```rust
fn transition(state: &mut State, input: Event) -> Vec<Effect>
```

A timer firing, random choice, model reply, configuration change, GitHub response or worker completion enters as an explicit input. An effect is a request for outside work, such as starting a build. The decision function never performs that work itself.

```mermaid
flowchart TD
    A["Commands and external results"] --> B["Order and validate inputs"]
    B --> J["Durable event journal"]
    J --> L["Live transition"]
    L --> S["In-memory state and snapshots"]
    L --> O["Committed effect requests"]
    O --> W["Models, tools and workers"]
    W -->|Recorded results| A
    J --> V["Publication rules and read views"]
    V --> UI["Website and live feed"]
    J --> D["Replay pinned history"]
    D --> R["Same transition under two revisions"]
    R --> X["Decision diff and invariant checks"]
```

**Live execution.** Give each ordered history one writer. Persist enough information to recover every committed decision and pending effect. Dispatch only committed requests. Use stable effect IDs, deduplication and reconciliation where an external operation may have completed before a crash. Display an uncertain outcome explicitly when a retry could repeat a real action.

**Recovery.** Restore a compatible snapshot, apply the remaining committed inputs under the pinned rules and check the state digest. Rebuild projections independently. A snapshot records its schema, code version and journal position.

**Comparison.** Reproduce the baseline first. Run the candidate against the same admissible inputs. Compare decisions, emitted requests and observable state against the declared change. An old snapshot can seed a new revision only when compatibility is established. Otherwise replay from an earlier valid point.

### The most important boundary in replay

Suppose a change sends a different prompt. Feeding the old answer to the new prompt would make a fast, convincing and invalid test. The historical response is evidence for the request that actually produced it.

```mermaid
flowchart TD
    A["Candidate requests outside work"] --> M{"Equivalent request and context?"}
    M -->|Yes| H{"Matching result available?"}
    H -->|Yes| R["Reuse as a recorded observation"]
    R --> C["Continue replay"]
    M -->|No| D["Mark first unsupported decision"]
    H -->|No| D
    D --> B{"Authorize a new branch?"}
    B -->|No| U["Leave dependent outcomes open"]
    B -->|Yes| F["Execute separately and record new results"]
    F --> C
```

Compare the full relevant context, including model or tool version, parameters, conversation history and input artifacts. Matching requests allow historical replay. They give no guarantee a fresh model call will answer identically. Independent histories can continue when one branch stops.

### One testing framework, multiple sources of evidence

| Input to the engine | What it can catch |
|---|---|
| Historical runs | Regressions in decisions previously exercised |
| Generated histories | Cases production has never encountered |
| Seeded failure simulations | Lost acknowledgements, worker restarts, delayed messages, duplicate deliveries and leadership changes |
| Explicit invariants evaluated throughout | Violations such as spending beyond a budget or publishing withheld evidence |

Keep a small real integration suite for durable storage, failover, provider adapters, deployment and actual side effects. Where feasible, send critical rules to a formal checker. Report a historical observation, a simulated outcome and a theorem with stated bounds as distinct kinds of evidence.

The longer-term optimization is to record which state and rules each decision depended on, then replay only affected histories. Require conservative invalidation and regular comparison against full replay before relying on that shortcut.

### What we measured and what we want to measure

A single-threaded Node.js experiment scanned the 3,342 decoded job records against 300 candidate limits from 600 through 1,198 seconds in two-second steps. It made 1,002,600 simple comparisons over the same sample. The original run used five warm-ups and 31 measured trials on an AMD EPYC 9V74.

| Operation | Median |
|---|---:|
| Parse the in-memory JSON text | 7.36 ms |
| Evaluate all policies on decoded records | 2.51 ms |
| Parse and evaluate together | 9.55 ms |

Parsing dominated this small experiment. The measurement excluded startup, disk reads, hash checks, replication, external work and output validation. It tells us to study data layout and reuse before changing compilers. **End-to-end replay speed remains an open question.**

| Proposed engineering target | Conditions to publish with the result |
|---|---|
| Useful incremental review in under 1 second | End-to-end latency, revision, corpus size, coverage and cold versus warm state |
| At least 1 million simple transitions per core per second | Event definition, hardware, memory use and state size |
| 10 million events in under 2 seconds | Independent histories, core count and longest sequential dependency |
| Fork from a warm snapshot in under 100 ms | Time until the branch can accept its first input |
| Local startup in under 1 second | Snapshot size and catch-up work |
| Zero external calls during historical replay | Enforce and test isolation from live dispatch |

These are experiments to run. Only the policy scan above has been measured.

## Who said what

**The machine publishing a transcript may belong to the person misrepresenting it.** A local signature can establish that a particular key signed a file. The same person could have written the entire file before signing it. Adding replicas would faithfully preserve the misattribution.

Even a genuine model response can be misleading. Someone could hide a roleplay instruction, publish one exceptional run from a thousand attempts, or supply a fabricated tool result. We need separate answers to five questions.

| Question | Evidence to show |
|---|---|
| **Authenticity** — Who produced or witnessed this message? | Signer identity, scope and trust basis |
| **Integrity** — Has the disclosed content changed? | Verification against the signed commitment |
| **Completeness** — What is missing? | Sequence, declared boundaries, missing ranges, forks and known attempts |
| **Context** — What was the model responding to? | Bound request, prior turns, instructions, tools and explicit omissions |
| **Execution** — Did the action happen? | Independent worker receipt, resulting artifact, external acknowledgement or replay |

A signature on a tool request establishes that someone issued the request. A worker can separately attest to running it. A checker can separately establish a property of the resulting artifact. The interface should let a reader follow each link and see where evidence ends.

In the proof factory, a reviewer might see a **provider-authenticated** request to run a test, a **runner-reported** pass, and an **independently reproduced** JVM observation. A proof, if one exists, names the exact bytecode, property and input bounds. Each label answers a different question.

### The attribution we can support today

| Source | What we can use | What remains open |
|---|---|---|
| [Anthropic thinking blocks](https://platform.claude.com/docs/en/build-with-claude/thinking) and [Gemini thought signatures](https://docs.cloud.google.com/gemini/platform/models/capabilities/thinking/thought-signatures) | Opaque state that the provider uses across turns | No documented public verification of the full visible transcript through these fields |
| [Claude Enterprise session transcripts](https://platform.claude.com/docs/en/manage-claude/compliance-sessions) | Provider-side records distinguish captured Claude Code replies from client-asserted history | Thinking blocks and system prompt content are omitted. Local actions outside the API remain unseen. |
| [OpenAI Responses](https://developers.openai.com/api/reference/resources/responses/methods/retrieve) and [input items](https://developers.openai.com/api/reference/resources/responses/subresources/input_items/methods/list) | An authorized integration can compare available stored outputs and inputs with a submission | Retrieval depends on access and retention. [Encrypted reasoning](https://developers.openai.com/api/docs/guides/reasoning) serves continuity. |
| [NEAR AI verification](https://github.com/nearai/nearai/blob/main/docs/cloud/verification.md) | A precedent for signed request and response hashes tied to an attested environment | Check the model, deployment and exact scope of each attestation. |

For **open thinking**, label published summaries as summaries, model text as model text and publisher commentary as commentary. A receipt can authenticate only what its issuer covered. It cannot reveal or certify an inaccessible internal reasoning process.

### Keep execution local and make witnessing optional

Start by accepting historical imports with honest labels. Add independent provider retrieval where available. For new runs, an opt-in gateway can witness an exchange while the agent, tools and files remain on the user's machine.

```mermaid
sequenceDiagram
    participant A as Local agent
    participant W as Witness
    participant M as Provider
    participant J as Journal
    A->>W: Request and run reference
    W->>M: Forward permitted request
    M-->>W: Stream response
    W-->>A: Relay content as it arrives
    W->>W: Bind request, response and completion status
    W->>J: Record signed receipt
    W-->>A: Return receipt for export
```

The gateway sees plaintext in transit and adds a dependency to inference. Obtain consent, respect provider terms and minimize retention. Mark live output provisional until the witness closes the receipt. Preserve interrupted streams as incomplete. If witnessing is unavailable, either stop or continue with a visibly lower assurance level according to the loop's policy.

Two research directions could reduce dependence on the platform. [TLSNotary](https://tlsnotary.org/docs/protocol/notarization/) explores proving selected contents of an HTTPS exchange without disclosing plaintext to the notary. It requires participation during the session. Test streaming, overhead and whether disclosed fields establish the claimed context. Provider-native signatures could support offline verification with trusted public keys. The [Trusted LLM Response Signatures Internet-Draft](https://www.ietf.org/ietf-ftp/internet-drafts/draft-liu-trusted-llm-signatures-00.html) is an early proposal that may change before adoption.

### An open receipt format

A portable receipt should bind the provider and reported model, request ID, time, canonical request and response commitments, covered fields, completion status, signer and key ID. Bind run, branch, sequence and parent receipt wherever the signer can attest to them. Specify encoding, version, signature algorithm, key rotation and verification policy. Preserve the original issuer’s scope when adding a platform witness.

```mermaid
flowchart TD
    A["Imported event and evidence"] --> B{"Supported receipt present?"}
    B -->|No| U["Unverified"]
    B -->|Yes| V{"Signature, trust and scope checks"}
    V -->|Mismatch| X["Invalid attribution"]
    V -->|Cannot establish| U
    V -->|Pass| S{"Who signed the covered content?"}
    S --> P["Provider"]
    S --> W["Independent witness"]
    S --> G["Platform witness"]
    S --> L["Publisher"]
```

Show the issuer **per event** alongside an independent disclosure status such as *complete within the declared range*, *partly withheld*, *truncated* or *unknown*. A verifier can detect gaps inside a committed range. A publisher may still omit entire runs. For experiments that claim success rates, register the cohort and its start before collecting outcomes, then account for every registered attempt.

### Publish now and disclose later

Commit to the ordered content before public redaction. One candidate is a Merkle tree whose leaves bind position, role, content and a fresh private random value. The witness signs the root and the declared shape of the session. A reader can check a disclosed block using its opening and a short inclusion proof.

```mermaid
flowchart TD
    R["Signed root and declared range"] --> A["Turns 1 and 2"]
    R --> B["Turns 3 and 4"]
    A --> P["1 · Prompt disclosed"]
    A --> M["2 · Model reply disclosed"]
    B --> T["3 · Tool result withheld"]
    B --> F["4 · Follow-up disclosed"]
    T -.->|Approved later| D["Reveal block and verify against original root"]
```

For the proof factory, publish safe progress as work happens. Hold sensitive details privately under the disclosure policy. When confirmation clears a finding for release, publish the eligible evidence and its proof against the earlier commitment. Escalate uncertain cases for review. A withheld prompt can materially change interpretation, so show the omission beside the quotation.

A platform that constructs a tree from a later upload can attest to the upload alone. Preserve the original evidence through every export.

## How to host it

**Design for one machine to run the whole system and three independent machines to keep it available through a single failure.** Scale each writer vertically first. Replicate for availability. Add independent partitions when measured load or isolation demands it. Give compute-heavy jobs their own worker pool.

```mermaid
flowchart TD
    U["Users and agents"] --> E["Cloudflare edge"]
    E -->|Read| V["Cached public views and artifacts"]
    E -->|Command| A["API and partition routing"]
    A --> J["Replicated execution engine"]
    J --> P["Publication and redaction"]
    P --> V
    J --> Q["Work scheduler"]
    Q --> H["Team hardware"]
    Q --> D["Rented compute"]
    Q --> C["Customer runners"]
    J --> B["Independent backups"]
```

An organization, repository or loop could own an ordered partition. Keep decisions that must be atomic together, especially shared budgets. Make coordination across partitions explicit. An organization with one very busy history will still face a sequential limit.

```mermaid
flowchart TD
    A["Route command to its partition"] --> L["Elected leader in zone A"]
    L --> F["Local durable log"]
    L --> B["Replica log in zone B"]
    L --> C["Replica log in zone C"]
    F --> Q{"Consensus commit confirmed?"}
    B --> Q
    C --> Q
    Q -->|Majority confirmed| Y["Acknowledge and apply in order"]
    Q -->|Majority unavailable| N["Pause writes"]
```

This diagram shows the availability goal. Use an established consensus implementation for elections, ordering and recovery. Three voting members can tolerate one failure when the remaining two can communicate. Test leader loss during a write, stale writers, duplicate requests and full restoration from independent backups. A replica will also replicate a mistaken deletion.

For a first cluster, evaluate [rqlite](https://rqlite.io/docs/clustering/general-guidelines/) with ordinary consensus-backed writes and ordered batches. Measure [disk flush and network latency](https://rqlite.io/docs/guides/performance/) under load. Historical replay can run locally without a consensus round trip per event.

### What lives where

| Data | Proposed home |
|---|---|
| Active working state | Typed in-memory structures, recoverable from snapshots and the journal |
| Decisions and receipts | Append-only binary segments on SSD or NVMe, replicated for production |
| Transcripts, builds and proof artifacts | Immutable objects referenced by digest, with separate private and public access |
| Search, metrics, viewer pages and live feeds | Rebuildable projections that can show their last processed event |
| Disaster recovery | Independently retained copies of journal segments, snapshots and referenced artifacts |

The [factory archive](https://github.com/pilifs/in-the-loop-viewer/blob/5b185a6bdf24aa6a58be8e0ed3551af15ea29943/raw/in-the-loop/segments/records/trace-archive/000000047-000000047.ndjson) counted **994 sessions and 8,694 snapshots**. Latest compressed logs totalled 576 MB. All compressed snapshots totalled 93.26 GB. That 162× ratio makes incremental log segments worth testing. Actual savings depend on overlap. Verify reconstruction of historical versions before changing retention.

### A budget that preserves the architecture

Approximate monthly planning figures in Canadian dollars, before tax, using [C$1.4428 per US dollar](https://www.bankofcanada.ca/rates/exchange/daily-exchange-rates-lookup/?dF=2026-09-14&dT=2026-12-14&lP=lookup_daily_exchange_rates_2017.php&rangeType=dates&rangeValue=&sR=2010-04-26&se=FXUSDCAD) on 14 December 2026. These are scenarios based on advertised rates. Confirm price, availability and placement before buying.

| Stage | Suggested configuration | Monthly planning figure |
|---|---|---:|
| Prototype | One [OVH Canada VPS](https://www.ovhcloud.com/en-ca/vps/vps-canada/) with 12 GB RAM and 100 GB NVMe, existing team worker and basic edge hosting | Under C$30 |
| Public beta | Three [Lightsail](https://aws.amazon.com/lightsail/pricing/) 4 GB instances, load balancer, edge, public objects, backup and monitoring | About C$156 |
| Growth | Increase memory or move sustained work to [dedicated hardware](https://eco.ovhcloud.com/en-ca/) after profiling | Review at C$500 |
| Dedicated cluster | Three high-frequency machines with independent placement, mirrored NVMe and 128–256 GB ECC each | Explore C$600–1,200, subject to quotes |

The beta estimate allows C$104 for instances, C$26 for routing, C$7 for [Workers](https://developers.cloudflare.com/workers/platform/pricing/), C$3 for 100 GB of [R2](https://developers.cloudflare.com/r2/pricing/), C$1 for 100 GB of [B2](https://www.backblaze.com/cloud-storage/pricing) and C$15 for monitoring and incidentals. Budget inference, paid workers, electricity, domains and overages separately. Check residency requirements before choosing storage locations.

Verify that [Lightsail exposes three zones](https://docs.aws.amazon.com/lightsail/latest/userguide/understanding-regions-and-availability-zones-in-amazon-lightsail.html) in the target account and test sustained CPU and storage performance. [OVH Toronto and Beauharnois](https://www.ovhcloud.com/en-ca/about-us/global-infrastructure/expansion-regions-az/) each list one zone. Three servers in one facility share a failure domain.

Use the existing 128 GB GEEKOM as a trusted worker for builds, proofs, simulations and replay. The service should keep accepting work while it is offline. Let customers attach their own runners. Isolate third-party jobs from trusted workspaces, credentials and other tenants.

## Engineering choices to test

The most promising long-term bet is a programming model that makes state changes, effects and evidence explicit. Imagine an author writing one retry rule and getting a durable event schema, live execution, replay, a behavioural diff and a set of proof obligations from the same definition.

| Choice | Starting position | Evidence that would change it |
|---|---|---|
| Language | Prototype the core in Rust. Go is a good alternative for a fast first implementation. | Compare realistic transition throughput, memory locality, build time and how easily people can express rules. |
| Other runtimes | Study Erlang/OTP for supervision and [Ra](https://github.com/rabbitmq/ra) for replication, Zig for memory control and the JVM for mature performance tooling. | A representative workload demonstrates a material advantage in reliability, iteration speed or sustained performance. |
| Language integration | Begin with typed events and a restricted transition API. Generate serializers, snapshots and invariant checks where useful. | A recurring class of mistakes justifies a compiler check, a small domain language or an intermediate representation. |
| Storage | Let the runtime own the persistence contract. Start with an existing engine. Study [WiredTiger](https://source.wiredtiger.com/develop/overview.html) for checkpoints and durability. | Profiles isolate a storage bottleneck after batching, layout and caching have been measured. |
| Deployment | Linux services on named hosts with repeatable deployment and recovery. | Adopt [Kubernetes](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) if scheduling and fleet operations justify it, especially for elastic workers. |

A compiler or database fork is a research option. First show which limit requires it, benchmark an alternative and account for the cost of maintaining the fork.

Three systems offer useful precedents. [LMAX](https://martinfowler.com/articles/lmax.html) shows how much work a single in-memory writer can do. [Temporal](https://docs.temporal.io/develop/go/best-practices/testing-suite) shows how to test workflow changes against recorded histories. [TigerBeetle](https://docs.tigerbeetle.com/concepts/safety/) shows how to run real code under simulated failures. Our opportunity is to put those capabilities into a collaborative review that includes the provenance of each observation.

## The first release

**Demonstrate a reviewer changing one real factory policy, finding the first consequential difference and sharing a reproducible explanation with a teammate.** Keep the current factory authoritative while the new engine observes it.

1. **Capture one complete path.** Follow brief admission, queue ordering, worker assignment, a retry or budget decision, completion and publication. Record versions, causal inputs, decisions, requests and results. Import older records with explicit gaps.
2. **Reproduce the baseline offline.** Recover the same decisions and observable state from a pinned history. Restart from a snapshot and compare digests. Repeat with external dispatch disabled.
3. **Review a change.** Compare two timeout or retry policies. Show the first difference and the affected runs. Introduce a changed model prompt and demonstrate that replay stops at the unsupported response. Authorize a new branch without altering the original.
4. **Share and verify.** Export a portable history and open it on a second machine. Demonstrate a publisher-signed import, a witnessed response, a withheld block and a deliberately edited copy that fails verification. Keep publication asynchronous.
5. **Prove recovery before relying on it.** Exercise a three-member cluster under failure. Confirm that committed decisions survive, a lost majority pauses writes and a restored worker reconciles outstanding effects. Measure steady-state and recovery costs.

A possible command-line interface for that demonstration follows. These commands describe the proposed experience.

```sh
loop replay history
loop diff main proposed-change
loop simulate --seed 42 --failures
```

The team should report review latency alongside the share of histories assessed, unresolved dependencies, unexpected differences, invariant violations and fresh execution cost. A faster review that quietly drops difficult cases is a regression.

**The end state** is an open format that independent tools can read and verify, a runtime small enough to run locally, and a hosted service where teams can collaborate on the evidence. A maintainer should be able to ask *what changed, who observed it, what remains uncertain, and can I run it myself?* Every part of the system should make one of those answers better.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "getintheloop-north-star-2",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "commissioned"
    },
    "predecessor": null,
    "queueName": "getintheloop-north-star-2",
    "revision": 1
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue with implementing {brief}, with a focus on carving a performant core and addressing feedback from the first implementation.\n\nYou can find the building blocks for the core in `./engine`. Your goals here are three-fold. (a) Build an aspirational, robust, highly performant core engine implementation that is de-coupled from the workflow itself. (b) Shift core Python engine and event-handling logic over to the performant core. Our process-related Python code should be an LLM script interface on top of this engine. (c) Address some technical debt and issues leftover from the first implementation, from the advisor notes.\n\nThis work is intended to be a north star, not a checklist. Use your judgement on how you approach it. Focus on capturing the intent of the strategic direction and on advancing our transformative product capability. At times, next steps may appear to call for external input, but you should work through stuff yourself whenever possible. I trust you and want you to go as far as you can within the spirit of the opportunity. Be aspirational with how you approach the work to maximize quality and efficiency.\n\nSee two sets of advisor notes:\n\n~/.cache/in-the-loop/advisor/north-star-cleanup-handoff-2026-12-16.md.\n~/.gemini/antigravity-cli/brain/4e845798-efd9-4e2e-98ee-f174cf5c2176/north-star-cleanup-brief.md",
      "continueInline": true,
      "first": "Our initial development cycles on {brief} were very successful, but have started to trend too tactical. I'd like you to continue implementing it, with a focus on carving a performant core and addressing feedback from the first implementation.\n\nYou can find the building blocks for the core in `./engine`. Your goals here are three-fold. (a) Build an aspirational, robust, highly performant core engine implementation that is de-coupled from the workflow itself. (b) Shift core Python engine and event-handling logic over to the performant core. Our process-related Python code should be an LLM script interface on top of this engine. (c) Address some technical debt and issues leftover from the first implementation, from the advisor notes.\n\nThis work is intended to be a north star, not a checklist. Use your judgement on how you approach it. Focus on capturing the intent of the strategic direction and on advancing our transformative product capability. At times, next steps may appear to call for external input, but you should work through stuff yourself whenever possible. I trust you and want you to go as far as you can within the spirit of the opportunity. Be aspirational with how you approach the work to maximize quality and efficiency.\n\nSee two sets of advisor notes:\n\n~/.cache/in-the-loop/advisor/north-star-cleanup-handoff-2026-12-16.md.\n~/.gemini/antigravity-cli/brain/4e845798-efd9-4e2e-98ee-f174cf5c2176/north-star-cleanup-brief.md",
      "firstInline": true,
      "inlineContinue": "Continue with implementing {brief}, with a focus on carving a performant core and addressing feedback from the first implementation.\n\nYou can find the building blocks for the core in `./engine`. Your goals here are three-fold. (a) Build an aspirational, robust, highly performant core engine implementation that is de-coupled from the workflow itself. (b) Shift core Python engine and event-handling logic over to the performant core. Our process-related Python code should be an LLM script interface on top of this engine. (c) Address some technical debt and issues leftover from the first implementation, from the advisor notes.\n\nThis work is intended to be a north star, not a checklist. Use your judgement on how you approach it. Focus on capturing the intent of the strategic direction and on advancing our transformative product capability. At times, next steps may appear to call for external input, but you should work through stuff yourself whenever possible. I trust you and want you to go as far as you can within the spirit of the opportunity. Be aspirational with how you approach the work to maximize quality and efficiency.\n\nSee two sets of advisor notes:\n\n~/.cache/in-the-loop/advisor/north-star-cleanup-handoff-2026-12-16.md.\n~/.gemini/antigravity-cli/brain/4e845798-efd9-4e2e-98ee-f174cf5c2176/north-star-cleanup-brief.md",
      "inlineFirst": "Our initial development cycles on {brief} were very successful, but have started to trend too tactical. I'd like you to continue implementing it, with a focus on carving a performant core and addressing feedback from the first implementation.\n\nYou can find the building blocks for the core in `./engine`. Your goals here are three-fold. (a) Build an aspirational, robust, highly performant core engine implementation that is de-coupled from the workflow itself. (b) Shift core Python engine and event-handling logic over to the performant core. Our process-related Python code should be an LLM script interface on top of this engine. (c) Address some technical debt and issues leftover from the first implementation, from the advisor notes.\n\nThis work is intended to be a north star, not a checklist. Use your judgement on how you approach it. Focus on capturing the intent of the strategic direction and on advancing our transformative product capability. At times, next steps may appear to call for external input, but you should work through stuff yourself whenever possible. I trust you and want you to go as far as you can within the spirit of the opportunity. Be aspirational with how you approach the work to maximize quality and efficiency.\n\nSee two sets of advisor notes:\n\n~/.cache/in-the-loop/advisor/north-star-cleanup-handoff-2026-12-16.md.\n~/.gemini/antigravity-cli/brain/4e845798-efd9-4e2e-98ee-f174cf5c2176/north-star-cleanup-brief.md",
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

- **Brief ID:** `getintheloop-north-star-2` · **Revision:** `1` · **Record kind:** `runnable`
- **Definition SHA-256:** `53257d40232e981a8f83ce5b2eedf0b49b7fae1b2a8f8208264957d7b3a427af`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `622b16db4b0fa2b4bb8836c9fdaf3d081d6e30af`

Domain run getintheloop-north-star-2 landed at 622b16db4b0fa2b4bb8836c9fdaf3d081d6e30af.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | codex / gpt-6.3-astra (ultra) | `38baa771-9c0` | $1073.02 | `622b16db4b0f` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | new | phase-start | `38baa771-9c06-4860-bfcd-4dd72c5d9a3e` | — |
| review | inactive | disabled | admission | `—` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-16T14:06:06Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Second north-star pass for getintheloop.org: carve a performant core engine out of the workflow, move core engine and event handling onto it… |
| 2026-12-17T14:52:56Z | 1 → 1 | result-recorded | brief_queue.py | result-recorded | Landed getintheloop-north-star-2 at 622b16db4b0fa2b4bb8836c9fdaf3d081d6e30af |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [],
  "appliedEvents": {
    "ev-8461f7d6db715e43": {
      "at": "2026-12-16T14:06:06Z",
      "kind": "created"
    },
    "land-bind-191b4e2fcea293": {
      "at": "2026-12-17T14:52:56Z",
      "causalOrder": [
        "2026-12-17T14:52:56Z",
        "1-land",
        "191b4e2fcea293"
      ],
      "kind": "runtime-binding"
    },
    "land-res-191b4e2fcea293": {
      "at": "2026-12-17T14:52:56Z",
      "causalOrder": [
        "2026-12-17T14:52:56Z",
        "land-res-191b4e2fcea293"
      ],
      "kind": "result-recorded"
    },
    "land-run-191b4e2fcea293": {
      "at": "2026-12-17T14:52:56Z",
      "causalOrder": [
        "2026-12-17T14:52:56Z",
        "1-land",
        "191b4e2fcea293"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-42fbd5373419dc": {
      "at": "2026-12-16T14:58:44Z",
      "causalOrder": [
        "2026-12-16T14:58:44Z",
        "0-launch",
        "42fbd5373419dc"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-42fbd5373419dc": {
      "at": "2026-12-16T14:58:44Z",
      "causalOrder": [
        "2026-12-16T14:58:44Z",
        "0-launch",
        "42fbd5373419dc"
      ],
      "kind": "run-recorded"
    }
  },
  "briefId": "getintheloop-north-star-2",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-16T14:06:06Z",
      "changes": [],
      "eventId": "ev-8461f7d6db715e43",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "53257d40232e981a8f83ce5b2eedf0b49b7fae1b2a8f8208264957d7b3a427af",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Second north-star pass for getintheloop.org: carve a performant core engine out of the workflow, move core engine and event handling onto it, and address the first pass's leftovers; the user reviews on develop (no review phase)."
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-17T14:52:56Z",
      "causalOrder": [
        "2026-12-17T14:52:56Z",
        "land-res-191b4e2fcea293"
      ],
      "changes": [],
      "eventId": "land-res-191b4e2fcea293",
      "eventRef": "land-res-191b4e2fcea293",
      "kind": "result-recorded",
      "newDefinitionSha256": "53257d40232e981a8f83ce5b2eedf0b49b7fae1b2a8f8208264957d7b3a427af",
      "newRevision": 1,
      "priorDefinitionSha256": "53257d40232e981a8f83ce5b2eedf0b49b7fae1b2a8f8208264957d7b3a427af",
      "priorRevision": 1,
      "reason": "Landed getintheloop-north-star-2 at 622b16db4b0fa2b4bb8836c9fdaf3d081d6e30af"
    }
  ],
  "definitionSha256": "53257d40232e981a8f83ce5b2eedf0b49b7fae1b2a8f8208264957d7b3a427af",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-17T14:52:56Z",
        "land-res-191b4e2fcea293"
      ],
      "consumedRevision": [
        "2026-12-17T14:52:56Z",
        "land-res-191b4e2fcea293"
      ],
      "publicationState": [
        "2026-12-17T14:52:56Z",
        "land-res-191b4e2fcea293"
      ],
      "resultRevision": [
        "2026-12-17T14:52:56Z",
        "land-res-191b4e2fcea293"
      ],
      "status": [
        "2026-12-17T14:52:56Z",
        "land-res-191b4e2fcea293"
      ],
      "summary": [
        "2026-12-17T14:52:56Z",
        "land-res-191b4e2fcea293"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "53257d40232e981a8f83ce5b2eedf0b49b7fae1b2a8f8208264957d7b3a427af",
    "consumedRevision": 1,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "622b16db4b0fa2b4bb8836c9fdaf3d081d6e30af",
    "scope": null,
    "status": "completed",
    "summary": "Domain run getintheloop-north-star-2 landed at 622b16db4b0fa2b4bb8836c9fdaf3d081d6e30af."
  },
  "runs": [
    {
      "at": "2026-12-17T14:52:56Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "ovwumskruptnnvsqlsvrsqryyxqyxmxt",
      "briefRevision": 1,
      "causalOrder": [
        "2026-12-17T14:52:56Z",
        "1-land",
        "191b4e2fcea293"
      ],
      "client": "codex",
      "definitionSha256": "53257d40232e981a8f83ce5b2eedf0b49b7fae1b2a8f8208264957d7b3a427af",
      "effort": "ultra",
      "endedAt": "2026-12-17T13:57:10Z",
      "eventId": "land-run-191b4e2fcea293",
      "landedRevision": "622b16db4b0fa2b4bb8836c9fdaf3d081d6e30af",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "runId": "getintheloop-north-star-2",
      "session": "38baa771-9c06-4860-bfcd-4dd72c5d9a3e",
      "startedAt": "2026-12-16T14:58:44Z",
      "status": "established",
      "usage": {
        "source": "single-getintheloop-north-star-2/turns.jsonl",
        "unknownTurns": 0,
        "usd": 1073.0209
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
      "at": "2026-12-17T14:52:56Z",
      "attempt": 1,
      "baseRevision": "ovwumskruptnnvsqlsvrsqryyxqyxmxt",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-17T14:52:56Z",
        "1-land",
        "191b4e2fcea293"
      ],
      "client": "codex",
      "definitionSha256": "53257d40232e981a8f83ce5b2eedf0b49b7fae1b2a8f8208264957d7b3a427af",
      "effort": "ultra",
      "eventId": "land-bind-191b4e2fcea293",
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
      "landedRevision": "622b16db4b0fa2b4bb8836c9fdaf3d081d6e30af",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "codex",
        "session": "38baa771-9c06-4860-bfcd-4dd72c5d9a3e"
      },
      "revision": 1,
      "run": "getintheloop-north-star-2",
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
