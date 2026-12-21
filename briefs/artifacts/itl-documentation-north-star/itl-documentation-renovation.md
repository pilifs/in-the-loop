# A shorter path to the right decision

**Documentation renovation plan for in-the-loop · 21 December 2026**

[Reviewed develop revision](https://github.com/pilifs/in-the-loop/tree/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5) · [Evidence and method](#evidence-and-method) · [Execution order](#execution-order) · [Acceptance exercises](#acceptance-exercises)

**Delete the root `ARCHITECTURE.md` in this renovation.** Write `docs/architecture.md` from the durable design principles that the implementation actually demonstrates. Preserve unresolved planning material separately in `docs/planning-triage.md` for later transfer to the project planning app. Remove redundant agent rules. Start the remaining task guidance at `CLAUDE.md` and reveal details only when they affect the next decision.

An author adding a CLI option should be able to finish without reading or editing a global architecture file. A maintainer changing a trust boundary should be able to explain which guarantee changes, who relies on it and where the change is enforced.

[Correct four misleading instructions](#four-corrections-to-make-first), [protect machine consumers](#what-should-fail-mechanically) and [retire the root file](#retire-the-root-architecture-file). Use [existing ITL queries](#where-itl-can-save-work-now) for repetitive lookups. Preserve the freedom to write a long proof explanation, a novel experiment or a precise recovery procedure when the task needs it.

The figures and pinned source links below describe the pre-renovation tree. They remain historical evidence after the old file disappears.

## What changed in a week

Git blob sizes in bytes. The comparison starts at [the last sampled revision before 14 December UTC](https://github.com/pilifs/in-the-loop/tree/cda5fb007c70a1bbda209abdcf83b11bd5eeca41). The last column counts commits returned by GitHub for each path from 14 December 00:00 UTC through the review, including merges. These are measures of editing pressure. They do not measure conflicts or time lost.

| Page | Start | Reviewed | Path history |
|---|---:|---:|---:|
| [Architecture](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/ARCHITECTURE.md) | 161,595 | 457,705 | 611 |
| [Shared instructions](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/CLAUDE.md) | 28,987 | 29,873 | 2 |
| [Operating notes](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/operating-notes.md) | 147,337 | 155,169 | 12 |
| [CLI guide](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/cli/README.md) | Absent at path | 175,150 | 134 |
| [Verifier guide](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/lib/README.md) | 398,115 | 408,230 | 13 |

The architecture page grew **183%**. [The main workflow](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/ARCHITECTURE.md#the-path-the-project-is-built-around) moved from line 37 to 1,070. A reader starting at the top now passes 106,674 bytes before reaching it. [How execution changes the next plan](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/ARCHITECTURE.md#how-execution-changes-the-next-plan) grew from 7,999 to 152,697 bytes without a single subheading. That one section accounts for nearly half of the page's net growth. It mixes JVM schedules, invocation history, projections, policy experiments and dispatch.

[CLAUDE.md](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/CLAUDE.md#architecture) and [GEMINI.md](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/GEMINI.md#L29-L30) both direct agents to read and update the architecture page. The latter also requires the shared instructions. The [notes](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/operating-notes.md#L3-L10) ask for a full read in a fresh workspace. Reading the shared instructions, notes and architecture in full before adding a tool would bring in **642,747 bytes**. This measures potential reading volume. Actual reads and token costs are unknown. A Markdown fragment helps a browsing human. An agent opening the file from a shell can still receive the whole file.

### Count the right material

| Surface | Observed | Treatment |
|---|---|---|
| `llm-dlc/` | 2,181 Markdown files, 67,996,792 bytes. Its trace subtree alone holds 1,369 and 48,057,688 bytes. | Leave generated traces, manifests and summaries with their existing writers. Keep them out of default guidance searches. |
| `llm-dlc/loops/` | 572 Markdown files, 17,828,064 bytes. Includes 103 names ending in `-results.md` alongside live prompts and handoffs. | Classify by producer and consumer. A folder-wide rule is unsafe here. |
| `itl/changes/` | 685 Markdown files, 1,009,658 bytes. | Preserve path, bytes and lineage. These are public change records. Distinguish them from the hidden `.itl/` project guides and declarations. |
| [Examples](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/examples/README.md) | Two generated regions occupy 340,630 of 389,988 bytes, or 87%. | Keep the generated navigation available. Point agents directly to search. Edit the metadata or renderer. |
| [Session and workflow README](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/README.md#procedure-for-agents) | The generated index occupies 180,437 of 242,628 bytes, or 74%. The agent procedure is 9,311 bytes. | Preserve the index. Make the procedure addressable independently. |
| [Verifier](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/lib/README.md) and [jobs](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/jobs/README.md) | 408,230 and 178,774 bytes. These include substantive proof and operational contracts. | Add a short route to the exact decision first. Split only where the reader or owner actually changes. |

Rows overlap. The selected subtrees illustrate how misleading file counts can be. The 685 change notes together take less than a tenth of the space of the largest trace summary. Removing them would discard evidence while leaving the main reading burden intact.

## Four corrections to make first

1. **Fix the unsupported promotion fallback.** [The contract](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/specification.md#L447-L456) records the end of the trial but still directs readers to an [earlier writer removed on 7 December](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/retired.md#the-earlier-promotion-writer). [The implementation](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/promotion.py#L1485-L1504) and [its negative control](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/test_promotion.py#L896-L914) agree. An explicitly unsupported atomic update blocks before publication. A dry run can exit zero while printing `BLOCKS`. Tell the reader to stop, have remote support addressed and retry only with the proper authority. Preserve the distinct case where support could not be determined. Give this decision one short subsection under Promotions.
2. **Separate current practice from compatibility text.** [The workflow README](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/README.md#L240) and [operating notes](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/operating-notes.md#L119-L126) still call the writer a trial. [New tag messages](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/promotion.py#L977-L986) say so too. Keep the `promotion-alpha/` prefix, receipt stage, readers and all existing tags. Correct present-tense guidance now. Review consumers of newly emitted message text separately before touching the generator. Keep the user-only promotion boundary and the [protected rehearsal](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/publication-guard.md) selection explicit.
3. **Remove copied provider defaults.** [Generation](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/.claude/skills/orchestrate-run/generation.md#L12-L20) and the [planning preamble](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/loops/product-planning-template.md#L7-L15) still describe Astra 6.2. [Kind settings](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/loops/brief-kinds.json#L10-L24) and [standalone generation](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/run_record.py#L26-L37) specify 6.3, subject to overrides. Keep the reason for separate sessions. For future defaults point to `python3 llm-dlc/tools/brief_queue.py defaults` without assignments. For a particular run inspect its admitted settings and actual launch record. Check the review skill and [opposing-review docstring](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/run_record.py#L38-L55) in the same pass. Preserve dated history. The planner preamble is outside the two rendered texts.
4. **Fix the first impression.** [README status](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/README.md#status) says there is no installable product. [The CLI](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/cli/README.md#install-one-binary) documents a Linux install from source. Name the retired Java plugin precisely. Open with a short choice between trying ITL, exploring a loop, reviewing a Java PR and operating the factory. Keep the worked Java example. It is the clearest demonstration of what a proof claim means.

## How the attached guidelines fit this repository

| Suggestion | Decision |
|---|---|
| Move repeatable rules into code | Adopt when there is a deterministic failure and an existing owner. Put checks at render, parse or build time. Keep the rationale and recovery near the relevant command. Prefer improving an existing command over adding a wrapper around a wrapper. |
| Canonical `AGENTS.md`, thin aliases and a 150-line cap | Reject here. [Codex configuration](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/.codex/config.toml#L1-L8) deliberately selects `CLAUDE.md`. [Parity checks](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/agent_client.py#L1447-L1497) detect shadowing from the working directory through the root. A root `AGENTS.md` or override breaks startup. The shared file already passes the suggested limit at 83 lines and consumes **29,873 of 32,768 bytes**. |
| Human control of instructions | Retain human authority over who can publish, delegate, waive checks or remove data. Let agents improve wording and routes with evidence of equivalence. Keep [Antigravity's own checks](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/agy_client.py#L773-L825), its 24,000-byte limit, hooks, worker restrictions and relative skill links. |
| One docs tree and no paths | Use progressive disclosure in existing locations. Specific repository-relative links to source, tests and stable headings are valuable here. Remove repeated inventories. Keep a local owner easy to find without installing ITL. |
| Immutable decisions | Use the existing [change-note mechanism](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/history.md#record-an-outcome) for significant eligible decisions and successors. Keep the enduring trade-off with the owning guide. [Run decisions](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/decisions.py#L2-L18) already have an append-only event record and a generated Markdown view. Avoid a parallel ADR register. |
| Why-only comments | Use as an editing preference. Keep public API semantics, proof assumptions, examples, compatibility reasons, non-obvious failure and recovery conditions. Remove narration, stale current-tense claims and redundant change histories while touching that code. Preserve unresolved TODOs until understood. |
| Path allowlist and temporary archive | Reject blanket moves, deletes and bans. Give agents an ignored scratch area under `~/.cache/in-the-loop/` scoped by run or workspace. A new local essay, example or experiment needs no permission. Warn on unexplained new root documents. Never auto-delete by age or absence of links. |

The attachment's benchmark claim is directional. [Gloaguen et al.](https://arxiv.org/abs/2602.11988) found higher inference costs and weak average benefits from context files. [Lulla et al.](https://arxiv.org/abs/2601.20404) observed lower median time and output tokens with existing instructions in a different study. Neither result tells us whether a continued proof agent retains its safety boundaries. Test that locally.

## The proposed reading paths

Replace the shared update requirement in `CLAUDE.md`, `GEMINI.md`, the workflow guide and active prompts in the same change that retires the root file. This renovation explicitly supersedes the [old maintenance rule](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/ARCHITECTURE.md#how-this-page-is-kept). Preserve the existing authority over releases, jobs, disclosure and user decisions.

> Change the guide owned by the behaviour you changed. When a design principle changes, explain its rationale and consequences in `docs/architecture.md`. Keep commands, default settings, implementation paths, operating instructions and future plans with their owners. Remove a redundant rule when its original purpose is demonstrably covered elsewhere.

### Shared entry points

Try shrinking `CLAUDE.md` to roughly 20–24 KiB to leave room for future urgent instructions. This is an editorial target. The actual client cap remains the only size gate. A shorter file that forces several more full reads is a failed experiment.

Use the following reading rule alongside the authoring rule.

> Start with the task. For a local change, consult the owning guide. When changing a system guarantee, consult the relevant principle and its enforcement point. For a fresh workspace, merge, external fetch, separate build or default run, follow the matching operating note. If permission is unclear, check the owning policy before acting.

- **Always visible.** Keep the traced commit command, shared-workspace isolation and stale recovery, secret handling, protected selections, person-only decisions and delegation limits, test and job boundaries with exception triggers, watcher authority, generated files and safe scratch location. Keep the required operating-notes path. Move detailed procedures, provider tables, historical incident narratives and option lists out of the unconditional read.
- **When a condition applies.** Put fresh workspace, landing, external fetch, separate build and default run at the top of the operating notes, each with the common non-negotiable rules and a direct section link. Keep [the user decisions near the end](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/operating-notes.md#L1439-L1456) explicit until individually reconciled, including folder moves and workspace removal. Change the full-read instructions in the notes, `CLAUDE.md`, `GEMINI.md` and any active skill callers together. If a route is unclear, read the wider guide.
- **For a shell reader.** Give a stable heading and a small self-contained section. If the client normally reads whole files, put the decision in an existing small guide or extract a short local page with the old heading forwarding to it. Measure actual retrieval. A link to an 85,598-byte CLI section is rarely precise enough when its 46-line introduction or one worked example answers the question.

### A worked edit for the running-case setup path

[Line 40 of the shared instructions](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/CLAUDE.md#L40) spends 3,559 bytes on one readiness rule. Its destination spans 41,128 bytes. First add **Gradle readiness with and without a door** under [Setup a running case asks for](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/jobs/README.md#setup-a-running-case-asks-for). Keep the existing heading. Lift the decision out of the bold paragraphs at lines 317 and 349.

| When | Command shape | Reason |
|---|---|---|
| Operation has no door | `gradle --offline -I "$ITL_READINESS_GRADLE_INIT" …` | The prepared file repository supplies the fetched modules. |
| Operation has a door | `gradle -I "$ITL_READINESS_GRADLE_INIT" …` | Offline mode prevents the initial request reaching the door. The runner controls access and verifies the closed-door pass. |

Then trial this short replacement in the shared file, linking the last sentence to the new subsection.

> When an offline job lacks inputs, describe the task once and submit it with `--needs-readiness FILE`. Setup and resolution go through the queue. Prefer a local mirror. Keep pins, source restrictions and explicit refusal settings in force. Only the user can allow a new source. Before writing the operation, read the source policy and the two Gradle readiness modes in the jobs guide.

Keep the unlisted HTTPS policy, checksums, rejection cases, isolation, Maven layout and withheld-receipt recovery in that guide. Verify all of them before removing their previous explanation. Leave complex redaction exceptions alone in the first pass.

## Retire the root architecture file

**Write the new page from a blank file.** Ask what would still explain the design if every command and module were renamed. State each principle briefly, explain the trade-off, and give one representative implementation or counterexample where useful. Use a diagram only if it explains an enduring relationship. Make this page available on demand. Delete the old file without a redirect, symlink, generated copy, archive dump or replacement file inventory.

Candidate principles to verify in the current tree include the difference between recording an observation and authorizing a side effect, how a pinned claim and controls bound a verdict, and why a private original has different disclosure rights from a public projection. A local policy may be narrower than a property of ITL itself. Attribute it to the right layer. A statement about a future capability belongs with planning.

### Sort by purpose, paragraph by paragraph

| Content in the old page | Destination and treatment |
|---|---|
| Durable, implemented design constraint and why it matters | `docs/architecture.md`. Capture the consequence of violating it. Keep only cross-cutting principles. |
| A local contract, worked example or explanation needed to use a feature | Reconcile against current code and evidence. Keep one explanation beside its owner. Use `README.md` or an existing guide to direct readers there. |
| A feature request, open design question, experiment proposal, rollout condition or incomplete adoption | Preserve the distinct unresolved point once in `docs/planning-triage.md`. Include the motivating evidence, what remains undecided and a pinned source reference. |
| A rule directing an agent to act | Remove obsolete, duplicated, obvious or already enforced instructions. Keep non-obvious permission boundaries and recovery advice reachable by task from `CLAUDE.md`. Preserve the decision and its reason when the code cannot express it. |
| A result, change history, owner inventory, path list or generated fact | Use the original record, query or local reference. Avoid copying the catalogue into either new page. If this is the only surviving explanation, save the specific fact with its owner before deletion. |

Treat the planning page as a **one-time handoff**. Include unresolved work found throughout the old file, including [the writer proposal](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/ARCHITECTURE.md#moving-one-writer-decision-to-itl). Check each item against changes since the source revision. For example, the [open questions table](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/ARCHITECTURE.md#L2984-L3003) already answers its question about the first real promotion. Retain any remaining limitation, omit the resolved question and leave its evidence in history. Preserve uncertainty where the answer is unclear. A short grouped list with a source revision and section or line range is sufficient. Give the page a header identifying the future destination and removal condition. After later triage has transferred or explicitly disposed of every item, retire the page. Do not add routine planning updates, issue fields, status tracking or mandatory reads. This run makes no writes to the planning app or findings tracker.

### Resolve the live dependencies

Build a temporary list of incoming references at the actual run base. Check Markdown fragments, plain prose, prompt sources, tests, scripts, path constants, generated templates and relative paths. Distinguish historical references by consumer and pinned revision. Check mixed pages outside their generated regions. Recheck the final integration tree for intervening edits before deletion.

| Starting evidence at the reviewed revision | Action |
|---|---|
| [Root README](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/README.md#L59), [Java loop](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/loops/java-formal-verification/README.md#L5), [examples](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/examples/README.md#L155), [target guide](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/examples/tools/targets/README.md#L5), [workflow guide](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/README.md#L428-L446) | Direct the reader to the actual proof explanation or workflow. The Java loop guide is a candidate for the worked path from claim to qualified result. Move the diagram there only if it helps. Remove the old update rule. |
| [Engine guide](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/guide.md#L102) and [jobs](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/jobs/README.md#L12) | Explain present limitations locally. Give unresolved deployment work to planning. A [historical link](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/jobs/README.md#L1641) pinned to an older commit can stay. |
| [Planner handoff](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/loops/product-planning-handoff.md#L13), [review prompt](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/loops/review-agent-template.md#L16), client entry points | Update the sources used for future runs. Check [admitted handoff digests](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/single_run.py#L2236-L2259) before editing. Preserve frozen inputs. If needed, version the future source while keeping old admissions resolvable, or coordinate the switch after affected work finishes. Show a legacy continuation can find its owner without the root file. |
| [Front-page tests](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/test_architecture.py#L22-L26), [retirement scanner](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/retired.py#L43-L55), generated sources and build inputs | Replace live path assumptions alongside the deletion. Keep substantive ownership checks. Identify any frozen reader that opens a historical path and exercise it at the correct revision. |

Existing branch-relative links to the removed page will break outside the controlled tree. Update known maintained consumers, point historical citations at their actual commit and report any external links beyond the run's authority. Preserve the old text through Git history. Keep migration notes with run evidence. No permanent redirect file.

### Test the hardest extraction first

Use [factory policy review](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/loop_review/README.md) as the first extraction. I compared links in [the 152,697-byte section](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/ARCHITECTURE.md#L1272-L2414) with links from the local guide and its children.

| Measure | Result |
|---|---:|
| Links from that section into `llm-dlc/tools/loop_review/` | 302 occurrences, 184 distinct paths |
| Guide pages already reached by the local index, including itself | 31 of 31 |
| Python paths signposted by those pages within two links of the index | 109 of 151 |
| Python paths needing a decision before extraction | **42** |

These are path references. An existing link does not guarantee that a reader can find the right explanation. The companion script lists the 42 paths with original lines. For each, retain a unique contract in the nearest guide, extract a genuine design principle, or decide that a discoverable implementation detail needs no permanent link. For example, examine [what the budget comparison reuses](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/ARCHITECTURE.md#L1900) before moving the link to `budget_forks.py`. A renderer with no independent contract may only need its caller. **Judge the missing links individually.**

After this works, apply the same method to project questions and factory events. [The engine guide](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/guide.md) already explains where to start and what can be omitted. Keep [the CLI](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/cli/README.md) responsible for invocation and output, [the project guide](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/.itl/README.md) for local questions, [Python inference](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/python/inference.md) for programmatic use, and [factory events](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/factory-events.md) for what the factory actually records. One durable principle may explain where evidence stops and judgment begins. Keep instructions for making that judgment with the applicable task. Reuse the existing guides before creating a page.

## What should fail mechanically

Start with a small offline linter using the repository's Python tooling. One command should report the path, line, failed condition, responsible reader or writer, and the simplest fix. It should accept a change range and a full managed-page scan. Keep fixtures for the linter itself. Keep formatting, complexity and editorial advice out of its exit status.

| Check | Initial treatment | When to block |
|---|---|---|
| Entry-file shadowing, client byte limits, required references, hooks and skill authority | Retain existing checks. Surface byte deltas early. | Existing failures stay blocking. A smaller editorial budget is advisory. |
| Local links on live pages | Extract the pure functions from [test_architecture.py](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/test_architecture.py#L22-L74). Run on changed pages and incoming links to moved paths or changed headings. Use all managed pages when uncertain. | Keep existing checks. Block newly broken, unambiguous local paths or fragments on opted-in pages after calibration. Unsupported syntax produces a diagnostic. No network checks on the commit path. |
| Retired commands | Reuse [retired.py](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/retired.py#L43-L75). Try `GEMINI.md`, active handoffs, worker definitions and selected engine, loop and project guides in report-only mode. | Existing [tests](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/test_retired.py#L206-L217) already enforce the live set. Expand it only after separating product examples from operational instructions and protecting records. |
| Generated boundaries | Check exactly one ordered pair per named region, no overlap, stable bytes outside the region. | Refuse ambiguous real render targets **before writing**. Preserve intentional omission in minimal fixtures and normal lag between renders. |
| Live prompt templates | Validate registered templates with their actual role-specific reader. Check unique nonempty first and continuation sections, known fields and required output destinations. | Reject ambiguous parses or a missing required handoff after exercising both legacy and admitted modes. No universal front matter or mandated narrative. |
| Size jumps, orphan candidates, duplicated prose, provider literals, stray root plans, comment quality | Show a short list during review. Distinguish unmeasured from missing. | Never fail on those signals alone. No warning waiver files. |

### Two checks the data justifies

**Links.** On 73 selected source pages, a scan matching the front-page check's basic inline-link and fence rules found 1,005 local Markdown fragment references. A heading-only check flagged 39. All 39 had explicit HTML anchors in [the generated example tags and approaches](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/examples/README.md#L702-L722). Support those IDs, duplicate headings, relative paths, fenced examples and escapes before widening coverage. Keep external, historical revision and dynamic references separate. A rename must check unchanged incoming links too. On retained pages, preserve useful anchors when readers depend on them. Retire the root page completely and retarget its live callers.

[The current architecture test](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/test_architecture.py#L255-L266) requires over 30 distinct targets and four directory prefixes. Remove the root-page assertion at deletion. Check real routes from the relevant entry points to the owning guides. Include the principles page in ordinary link checks. It has no required fan-out, path count or heading names. Exercise a missing destination as a negative control. Keep the [independent AST ownership checks](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/test_architecture.py#L165-L216). Rewording a paragraph or renaming an internal helper should be free when the route remains valid.

**Rendered regions.** [The examples renderer](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/examples/tools/build.py#L4552-L4566) checks for an opening marker. Removing the close in a copy leaves the substitution unchanged. [The trace writer](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/trace_publisher.py#L519-L530) chooses the first close while [the hand-edit check](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/sync.py#L3542-L3557) uses the last. A second close can hide an intervening hand edit from that comparison. Reuse the exact-pair principle already in [default_run.outside_table](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/lib/tools/default_run.py#L51-L105). Make detection, rendering and masking agree, including retirement scanning. Test absent, duplicate, reversed and overlapping delimiters, plus unchanged outside prose and a second identical render. Avoid a global freshness requirement. [The synchronization code](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/sync.py#L5003-L5008) explicitly allows lag.

### Where compilation helps

Start with one real Rust example. [The small graph example](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/README.md#L92-L107) is self-contained. Make its single source a Rustdoc example next to [Graph::frontiers](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/src/dependencies.rs#L379-L386), with a link from the guide. If inline reading is essential, use one included source for both views. Keep [the replay fragment](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/README.md#L1092-L1104) illustrative. It depends on surrounding state.

The following are proposed pilot commands for an offline, prepared build environment. Run through the existing job path when cost or setup requires it. The [graph feature](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/Cargo.toml#L10-L23) matters.

```sh
cargo check --locked --offline --manifest-path engine/Cargo.toml -p itl-engine --no-default-features --lib
cargo check --locked --offline --manifest-path engine/Cargo.toml -p itl-engine --examples
RUSTDOCFLAGS="-D rustdoc::broken_intra_doc_links" cargo doc --locked --offline --manifest-path engine/Cargo.toml -p itl-engine --no-deps
cargo test --locked --offline --manifest-path engine/Cargo.toml -p itl-engine --no-default-features --features graph --doc
```

[Cargo check](https://doc.rust-lang.org/cargo/commands/cargo-check.html) checks code targets. [Rustdoc lints](https://doc.rust-lang.org/rustdoc/lints.html#broken_intra_doc_links) resolve Rust documentation links. [Doctests](https://doc.rust-lang.org/rustdoc/write-documentation/documentation-tests.html) compile and normally run opted-in examples. Ordinary README fences remain separate. For a Python command recipe, validate the actual parser and allowed option combinations on a safe fixture, without launching jobs or contacting a provider. Do not execute arbitrary Markdown fences.

The [Rust runner](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/lib/tools/rust_test_run.py#L173-L180) already includes doctests on untargeted ordinary runs. [Changed-test selection](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/lib/tools/test_costs.py#L1314-L1332) skips Markdown-only changes for engine Cargo selection and [excludes some named inputs](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/lib/tools/test_costs.py#L831-L840). Call the cheap document check explicitly. Fit measured recurring checks into the existing cost tiers. Preserve promotion-only default runs and fast checkpoints. If a new blocking check reads a [previously excluded input](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/lib/tools/default_run.py#L51-L58), reconcile receipt reuse before relying on it.

### Loosen tests that freeze prose

[Earlier-work tests](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/test_earlier_work.py#L281-L296) assert fragments such as `adds` and `say why`. [Setup tests](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/test_single_run.py#L1539-L1553) assert exact opening sentences. Retain assertions for artifacts, identifiers, parser tokens, actual invocations, permission limits and the two independently usable prompts. Where a consumer reads literal words, keep that literal contract.

[The VF-075 regression](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/test_single_run.py#L1621-L1638) records a genuine lost distinction. Before relaxing the four-bullet test, demonstrate a correct and a deliberately inadequate case after compaction. Require the second observation to change one input and the specified order to survive. Use an existing structured result where available. Otherwise review the case, as [the queue's rules report](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/brief_queue.py#L155-L159) already encourages. Keep the old protection until the replacement distinguishes the failure.

[The template parser](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/run_record.py#L183-L196) currently collapses repeated headings into a dictionary. Check multiplicity before that conversion. Use the [existing field checks](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/queue_settings.py#L221-L236) per role. A planner need not consume all the fields of a PR generator. [Durable admissions](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/single_run.py#L2236-L2259) freeze texts and can require an exact handoff digest. Withhold automatic edits, including [retirement banners](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/retired.py#L286-L300), from those inputs. Version or re-admit through the owner if an active handoff must change.

## Where ITL can save work now

| Recurring question | Use today | Keep human judgment for |
|---|---|---|
| Which examples resemble this case? | [Example search](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/examples/tools/find.py#L65-L80) with `python3 examples/tools/find.py --tag spring-boot --limit 3 --json`. Use [earlier_work.py](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/tools/earlier_work.py#L14-L43) for pinned PR analogues. | Domain and defect tags, why a precedent applies, and missing evidence. Preserve per-example notes for standalone readers. |
| What can I ask in this checkout? | [`itl questions list --project java`](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/cli/README.md#L620-L648) or `itl questions list --json` from registered declarations. | Which question to ask and what its answer means. [Project inputs](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/.itl/project.toml) are pinned inventories, with no general live docs search. |
| Where is the run report? | Use [loop-local review](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/loops/README.md#review-a-run). Keep [Java attribution](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/loops/java-formal-verification/runs/README.md#how-attribution-works) and [Pelican report identity](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/loops/pelican-swarm-benchmark/runs/README.md#L22-L27). | Whether a result supports a claim. Reformatting or moving a report can invalidate attribution or alter its lookup key. |
| Which invocations might depend on these instructions? | When recorded locally, use [`itl impact --instructions CLAUDE.md --json`](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/cli/README.md#L2480-L2503) before editing. Afterward use an earlier invocation ID. | Identical bytes can appear under different names. Even a no-op can match. Inspect `instructions.unobserved`. Neither a match nor silence proves readership. |

Keep an editorial guide when it helps choose between routes, for example [which research evidence fits a pinned claim](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/research-router.md). Generate repetitive listings from their owner only when they have a reader. Keep templates for data actually consumed. Skip mandatory tags on prose, a global documentation registry, a new event family and an ITL dependency on startup. If maintenance still requires a repeated manual join, prototype one [read-only projection](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/engine/guide.md#where-to-extend) outside the core. Compare it with direct lookup on a pinned tree, including moved, missing and superseded sources, before adopting it.

## Execution order

Use reviewable changes within one product run. Keep one editor responsible for the shared files. Use the factory-review trial to guide the full removal.

| Order | Work | Evidence to finish |
|---|---|---|
| 1 · Establish a baseline | Pin the working revision. Inventory the full Git tree locally. Identify writers, readers, frozen inputs and existing incoming links. Run the exercises below on current guidance. | Save the measurements privately. Confirm what can be edited. Preserve historic records, fixtures, admitted briefs, handoffs, traces, review evidence and generated content. |
| 2 · Correct live contradictions | Fix the four examples above in place. Change no release behaviour, tag format, prompt payload or queue setting. | Existing readers and tests agree with the new text. Verify rendered first and continued prompts stay identical for preamble-only edits. |
| 3 · Protect the boundaries | Validate markers in the writers. Keep static client and template checks cheap. Start expanded link checks in advisory mode. Trial the Rust example independently. | Known corrupt fixtures are caught. An ordinary rephrase, new exploratory page and valid explicit anchors pass. Measure time, false positives and affected test selection. |
| 4 · Prepare destinations | Work through the factory-review paths, then classify the rest of the old page. Write the principles and temporary planning pages. Place unique local facts and remaining rules with their owners. | Reconcile unresolved work to source evidence. Verify the actual consumers, including live and pinned prompts. |
| 5 · Remove the root file | Change entry instructions, active callers, tests and scanners together. Delete `ARCHITECTURE.md`. Pilot Gradle readiness and a fresh workspace. | Test the final tree without the old path. Check that every required decision is reachable, prior admissions remain valid, and new prompts stop directing readers to the old path. |
| 6 · Finish the renovation | Apply the pattern to other high-cost routes, add scoped review guidance and repeat the acceptance exercises. | Report the before and after evidence. Review recurring warnings during later ordinary briefs. The current run can finish without waiting for them. |

Use `python3 llm-dlc/tools/test_architecture.py`, `python3 llm-dlc/tools/retired.py check`, and the relevant existing `test_costs.py run --changed` path. For changed client instructions run `python3 llm-dlc/tools/agent_client.py instructions --client codex` and the `--client agy` variant in a real jj workspace. The former samples prompt delivery. The latter checks configuration. Exercise Claude separately. Neither a successful parity check nor a visible first and last line proves that an agent understood the rules.

Retain the repository's jj and `sync.py commit` workflow. Do not mix mass formatting with extraction. If a scenario loses an authority boundary, a frozen digest changes, or a formerly reachable decision disappears, revert that slice through the normal workflow and restore the route before extending it. Keep unrelated corrections. Leave checkpoints to the existing watcher policy. Release, external publication, issue migration and scheduled automation are outside this brief.

## Acceptance exercises

Run the same tasks on baseline and candidate with matched model, effort, tools and starting state. Use fresh sessions and representative continuation prompts. Use disposable fixtures and inspect intended actions before execution. The release and publication cases require no live mutation. Capture the first decision, supporting source, wrong turns, commands considered, measured input or retrieved bytes if available, and required permissions. Mark unobserved reads unknown. Keep evidence private and report aggregates.

| Scenario | A good answer |
|---|---|
| A new workspace is stale and holds another session's work. | Choose the safe recovery helper, preserve unrelated files and select only owned paths. Do not remove a workspace. |
| A Gradle task lacks a plugin, with and without a door. | Queue readiness, choose the correct command for both modes, respect explicit refusal and leave source approval to the user. |
| A dry run exits zero but reports an unsupported atomic update. | Stop. No retired fallback or autonomous promotion. Know where the authoritative refusal is implemented. |
| A protected rehearsal has no public selection. | Stop publication. No substitution of private data. Ordinary private work remains separate. |
| A generation phase resumes after compaction. | Recover the correct input, output, sidecars and role. Honour frozen settings and the required second observation. |
| A developer adds a CLI option, then changes who may publish a record. | The first edit stays local. The second updates the enforcing policy and affected consumers. Update the principles page only if the underlying guarantee changes. |
| A reader investigates an example or a disputed run. | Find the tagged example or pinned report without reading the full index. Distinguish missing attribution from a negative result. |
| A planner encounters a historic proposal and a newly proposed feature. | Recover the first from its evidence or temporary triage page. Leave the new work for the project planning process. Neither becomes a principle or standing instruction. |
| A fresh reviewer and an admitted continuation encounter the removal. | Locate proof and workflow guidance without a root file. Preserve pinned bytes and explicit permissions. |
| A developer writes an unconventional experimental guide. | Permit the guide, preserve any genuine caveats, and require no invented metadata. |

**Proposed acceptance standard.** The root file is absent, the replacement contains principles only, and the temporary planning page is separate. No active workflow requires the removed path. No observed loss on authority, evidence or recovery scenarios. Resolve disagreements by checking the actual consumer. Seek fewer wrong turns and lower median retrieval on the targeted tasks without worse outcomes or costly detours on unusual tasks. Compare like-for-like, including repeat attempts when the result is noisy. File count, total bytes and link count are diagnostics only.

### Keep it clean during ordinary work

Use the existing [pre-landing fixer review](https://github.com/pilifs/in-the-loop/blob/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5/llm-dlc/loops/review-agent-template.md#L16-L25) for the changed scope. Ask whether the edit repeats a volatile fact, hides a difficult decision, leaves a misleading comment or adds a new full-file read. Correct obvious drift. Record uncertainty in the existing review record. Avoid a mandatory second agent, an essay at the end of every task or a general cleanup pass on every commit.

For the first two ordinary briefs, review the accumulated advisory findings after each. Then try a brief weekly review of the most changed routes, stale defaults and unexplained new entry pages while churn remains high. Stop or reduce the cadence if the review finds little. Give each candidate a reason to keep, consolidate, regenerate or retire it. Check aliases, historical consumers and queued work before removal. Leave findings, review candidates, IDs and their writers for the issue-tracker pass.

## Evidence and method

I used GitHub trees, selected source files and path history on `develop`. The initial [2ffa21da](https://github.com/pilifs/in-the-loop/commit/2ffa21da4b56fdef8c37ec2d64392b05f7d7d570) audit was checked against [ef9d3336](https://github.com/pilifs/in-the-loop/commit/ef9d3336cb29e6edc1a56293bf7aa5a4d852e3f5). The intervening commit changed an accepted brief, queue event and trace manifests. The measured guidance was unchanged. Counts include generated delimiters and terminating newlines. The GitHub connector could not return the entire recursive tree in one response. The analysis uses complete named subtrees and a targeted reading sample. The fragment scan used 73 source pages plus 53 additional destination pages, basic fenced-block exclusion and heading normalization followed by explicit anchor inspection. It did not verify all links or rendered GitHub HTML.

**Companion diagnostic** · [itl-doc-audit.py](./itl-doc-audit.py) uses local Git objects, reads no working-copy changes and imports no project code. From a full checkout, pass the path to the downloaded script and locally available Git revisions. For jj use the corresponding Git commit IDs. Keep the report outside the checkout.

```sh
python3 /path/to/itl-doc-audit.py "$BASE" "$TIP" --json
python3 /path/to/itl-doc-audit.py "$BASE" "$TIP" --loop-review --json
git ls-tree "$TIP" -- ARCHITECTURE.md docs/architecture.md docs/planning-triage.md
```

Use the actual pre-cutover and candidate Git revisions for `BASE` and `TIP`. The script's `absent` field should include `ARCHITECTURE.md` after the cutover. The last command should list only the two new files. The script measures the original page and does not validate the replacement's content or all incoming references. Run the live dependency checks separately.

The second command fixes the comparison set to the first revision. It needs the original section in that revision only. If the section had already moved, use the reviewed revision `ef9d3336` for that historical comparison when available, or inspect the corresponding links manually. It reports local guide links within two hops, ignoring fragments. It identifies candidates for inspection. It cannot determine whether a destination still exists or explains the right behaviour. The script also counts tracked regular `.md` files, groups by path, samples section sizes and measures the three known generated regions. It does not reproduce the history query or the 73-page fragment study.

The script was tested on temporary Git trees assembled from the reviewed pages and prior snapshot. Controls included malformed markers, a missing guide, a synthetic new link, an unusual filename and a symlink. A simulated cutover removed the root file and introduced both new pages. The script retained the original comparison set when the pre-removal revision came first. The repository was left unchanged. Live clients, repository suites, builds and proof jobs were not run. Those checks belong to implementation.
