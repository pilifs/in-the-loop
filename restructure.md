# Restructuring in-the-loop

**Plan and handoff log · baseline `bce65343cbee` · 31 December 2026**

Use the [current layout](README.md#what-is-here) to find working code. Use this page to decide where
new work belongs and how to migrate one existing responsibility. All destination paths, plugin files
and plugin commands below are proposals until their [status](#migration-status) says otherwise.
This plan grants no permission to move folders, start runs or change operational authority.

```sh
python3 factory guide restructure.md#migration-status --full
python3 factory guide restructure.md#folder-map
python3 factory guide restructure.md#plugin-contracts
```

## Migration status

**Next proposed step is P1.** Describe two existing readers in place. Show what each offers and needs
without importing it. Preserve their commands and compare against their current answers before switching a caller.

| ID | State | Depends on | Deliverable and evidence needed to close | Owner and latest evidence |
| --- | --- | --- | --- | --- |
| P1 | Ready | — | Validate a data-only catalog and two local contracts. Exercise conflicts and unavailable dependencies. List and explain both readers offline. | Unassigned |
| P2 | Waiting | P1 | Resolve the [two review adapters](#first-adoption) through the same API an outside consumer uses. Match both old readers, prove override provenance and replay with no dispatch. | Unassigned |
| M1 | Ready | — | [Prepare both layouts](#before-a-move). Check ignores, admission, service handover and discovery in a disposable checkout. | Unassigned |
| C1 | Waiting | M1 | Move the Rust workspace intact. Check the CLI, Python export, release fixture and a minimal downstream crate. | Unassigned |
| C2 | Waiting | C1, P2 | Extract one reusable cycle decision. Match the [cycle replays](replays/cycles/) and the host with identical observations. Pass the [distribution check](#distribution-check). | Unassigned |
| B1 | Waiting | M1 | Separate authoring and [intake](#planning). Prove one admission per approved revision, including interruption, amendment and duplicate delivery. | Unassigned |
| A1 | Waiting | M1, P2 | Move Pelican and shared review support. Preserve project IDs and saved comparisons. | Unassigned |
| A2 | Waiting | A1 | Separate the generic runner and Java workload. Verify a job without a JDK, both job formats and historical lookup by ID. | Unassigned |
| A3 | Waiting | A2 | Move the checker, examples and active Java workflow in separate slices. Preserve model bytes, case IDs, qualification and evidence links. | Unassigned |
| H1 | Waiting | M1 | Relocate checks, libraries and command adapters by capability. Verify both entry paths and test selection before switching defaults. | Unassigned |
| H2 | Waiting | H1, B1, C2, A2 | Finish moving agent execution, integration, publication and observations. Exercise restart, replay and recovery with one writer. | Unassigned |
| R1 | Waiting | A3, H2 | Account for remaining callers, record permanent compatibility routes and retire obsolete paths individually. | Unassigned |

### Leave a usable handoff

1. Check the current line, the assignment and existing work before taking a row. **Ready** means prerequisites
   are met. **Waiting** means a predecessor is still open. An assignment supplies ownership. Use **Active**
   with a stable brief, pair or work reference. Split a large row into numbered children before parallel work.
2. Record the source, destination, exported interface, consumers, data that must stay put and the comparison
   that would expose a regression. Use the [move checklist](#before-a-move). Link the owning report for long lists.
3. Update the row with the change. Use **Blocked** with the reason, next action and decision owner, or
   **Prepared** with the evidence and pending check. A private preparation still awaits admission.
4. In a subsequent update, mark **Done** after verifying the accepted revision and the row's checks.
   Record the revision, evidence or run IDs, preserved aliases and remaining gaps. Reopen a failed or
   reverted slice. Update newly unblocked rows. Keep old IDs stable and let Git retain superseded notes.

For example, a handoff can read `P1.1 | Prepared | owner <brief> | <revision or submission> |
<report and checks> | both launchers retained | next verify admission`. Keep sensitive inputs, inbox
content, transcripts and local machine settings out of this file.

## Folder map

| Where the decision belongs | What the folder owns |
| --- | --- |
| `core/engine/` | Ordering, persistence, delivery, replay and forks |
| `core/orchestration/` | Reusable decisions over explicit observations, defaults and plugin contracts |
| `build/` | How this repository selects, runs, checks, admits and publishes work |
| `projects/` | The applications that give the work its domain meaning |
| `planning/` | What someone commissioned, reviewed or amended |
| `.itl/` | This checkout's project identities, exposed plugins, selections and event declarations |

Dependencies point toward the public contracts in core. The engine knows nothing about orchestration.
Planning and projects can each use core independently. Build supplies the runtime and connects providers
to contracts by ID. A project can request a job through a public interface without importing runner internals.
Keep the [design guarantees](docs/architecture.md) in force during the transition.

The following tables are the initial interface inventory. The last column names important dependencies
to verify when moving each component, including dependencies outside Python and Rust. Keep tests, examples
of use, replay cases and implementation details with their owner where the existing tools support it.
A folder can be a private implementation of its parent. Only a replaceable provider needs a plugin ID.

### Core

| Destination | Current source and public interface | Dependencies and limits |
| --- | --- | --- |
| `core/engine/` | Move [the Cargo workspace](engine/Cargo.toml) together. Export the execution loop and typed rules, with optional journal, graph, series, analysis and delivery features. | Rust toolchain and declared crates. Keep the minimal feature set independent of the host, providers, planning and projects. |
| `core/engine/{standard,work,local,adapters,bridge,cli,python,swarm,sha}/` | Preserve crate names, the [installed CLI](engine/cli/README.md), exported clients and optional bindings. Keep the relative workspace layout initially. | Distinguish build dependencies from runtime Git, jj, filesystem, Python and provider requirements. Declare each on the adapter that uses it. |
| `core/orchestration/` | Version the policy inputs, decisions and effect requests. Try [cycle_decision.decide](factory/briefs/cycle_decision.py) first. Expose contract validation and selection as library calls. | Engine interfaces as needed. Supply clocks, settings and observations as data. No workspace, provider, queue or subprocess access while deciding. |

Review [timeout](engine/src/timeout.rs) and [turns](engine/src/turns.rs) individually. They currently ship
under the engine's `factory` feature. Keep the [Python timeout comparison](engine/timeout_oracle.py)
with the host. Extract the reusable rule only after its inputs and behavior can be tested separately.
The host continues to own thresholds, operator choices and actual dispatch.

### Build

| Destination | Current source and public interface | Dependencies and limits |
| --- | --- | --- |
| `build/libs/` | [Base helpers](factory/base/) and shared Git, filesystem, locking and process readers in `llm-dlc/tools/`. Export named capabilities such as pinned tree reads. | Standard library, Git or OS interfaces as declared. Keep landing refs with landing and brief parsing with planning. |
| `build/orchestration/{queue,runs}/` | Queue, conductor, settings, single-run and recovery code in [factory/briefs](factory/briefs/). Accept reviewed work, expose status and coordinate execution. | Core policies, host job and landing APIs, private queue state, jj workspaces and explicit execution permissions. |
| `build/orchestration/{clients,pairs,campaigns}/` | [Clients](factory/clients/), dispatch and campaign code in `factory/{rules,services,contracts}/`. Expose client capabilities, assignments and handoffs. | Client binaries, shared journal, permission and delivery checks. Keep agent mailboxes here and simulations isolated from live delivery. |
| `build/jobs/` | Generic [pipeline](jobs/README.md), lifecycle, scheduling, records, sandbox, schemas, [layout](verification/layout.py) and [capture](verification/capture.py). Submit, inspect and collect by job ID. | Resource controls, storage, trusted execution and workload contracts. Keep Java interpretation behind the workload interface. |
| `build/landing/` | [Commit writer](factory/landing/), admission checks and writer service. Preview, submit and read receipts. | Git, jj, scope, custody, disclosure and check APIs. One canonical line owns admission. |
| `build/publication/` | Redaction, archive, transfer, release and viewer tools under [llm-dlc](llm-dlc/README.md). Expose independent review, custody and disclosure operations. | Private stores and authorized destinations. Preserve the [publication guard](llm-dlc/publication-guard.md) and existing approval paths. |
| `build/observability/` | [Operational views](factory/operational/README.md), ITL observers and [launch attribution](engine/python/factory_launch.py). Expose projections and recorded evidence. | Read verified ledgers and receipts. Keep projected state separate from execution authority. |
| `build/checks/` | [Test selection](lib/tools/test_costs.py), inventory, guards and replay under `lib/tools/`, [borders](factory/borders.py), deprecation and retirement. Expose checks with scope, gaps and verdicts. | Git, jj, test runners and pinned policy. Move inventory generators, Rust tier lint, case selection and historical selector readers together. |
| `build/scripts/` | [Factory commands](factory/commands/), [CLI runner](factory/run.py) and maintained launchers from `factory/older/` and `llm-dlc/tools/`. Parse arguments, select providers and render results. | Public component APIs. Keep `python3 factory` working through the transition. Route substantive logic to its owner. |

Group each capability's rules, service and tests together. A helper belongs in a shared library once multiple
consumers need it and its imports respect the [area order](factory/README.md#the-areas-behind-the-commands).

### Projects

| Destination | Current source and public interface | Dependencies and limits |
| --- | --- | --- |
| `projects/java-proof-workflow/jvmcontract/` | [Verifier](lib/README.md), manifests, sources, models, solvers, Lean, Python bindings, benchmarks, verifier tests and checker tools. Preserve the crate and binary names. | Rust and declared model or solver inputs. Document which operations actually require a JDK, JBMC or another external tool. |
| `projects/java-proof-workflow/examples/` | [Numbered catalog](examples/README.md), generators, schemas, controls and qualification. Find, validate and reproduce by case ID. | Checker and case-specific tools. Preserve pinned evidence and recorded input identities. |
| `projects/java-proof-workflow/verification/` | Java case data in `verification/projects/`, campaigns, case readers, findings and review logic from `llm-dlc/tools/`. Expose claims and verdict evidence. | Pinned upstream revisions, case data and job receipts. Preserve historical readers before changing any output destination. |
| `projects/java-proof-workflow/workflow/` | [Java loop](loops/java-formal-verification/README.md), Java rules and the domain part of [project registration](factory/briefs/project_register.py). Expose review and registration over verified setup and run IDs. | Public clients, project evidence and job contracts. Keep queue ownership with the host. |
| `projects/java-proof-workflow/workloads/` | [Verification adapter](jobs/workloads/verification.py), Java profiles, classpaths and case setup logic. Declare tool requirements, preparation and interpretation of step evidence. | Narrow runner API and task-specific JDK, build and checker tools. The runner controls limits, permissions and receipt collection. |
| `projects/pelican-swarm-benchmark/` | [Pelican](loops/pelican-swarm-benchmark/README.md), its reviews, scripted rehearsals and production workflow. | Public ITL clients and project fixtures. Keep live provider use separate from offline review. |
| `projects/` shared support | [Run review](loops/run_review.py), [HTML renderer](loops/run_html.py) and [discovery examples](loops/discovery/README.md). Share the review types and presentation. | Explicit project adapters. Move a shared interface into the product only when an independent consumer can use it. |

### Planning

| Destination | Current source and public interface | Dependencies and limits |
| --- | --- | --- |
| `planning/{inbox,accepted,artifacts,templates}/` | [Briefs](briefs/README.md), preferences and [authoring guidance](llm-dlc/loops/product-planning-handoff-v2.md). Expose reviewed definitions and artifact references. | Manual and automatic intake retain distinct meanings. Ignore private notes and pending attachments. Keep one watched inbox during cutover. |
| `planning/briefs/` | [Record reader](factory/base/brief_record.py) and definition parsing, validation, rendering and amendments from [durable briefs](factory/briefs/durable_brief.py). | Text, versioned schemas and digests. Separate parsing from client launch, queue mutation and delivery. |
| `planning/intake/` | Split [inbox](factory/briefs/brief_inbox.py), [preview](factory/briefs/brief_intake.py) and [delivery](factory/briefs/intake_delivery.py). Hand off the reviewed revision, settings, digest and attachment references. | The host rechecks the approved inputs and admits once under queue ownership. Execution prompts belong to the host or project. |

### Paths with continuing obligations

Keep `.itl/project.toml`, `.itl/events/`, `.agents/`, `.claude/`, `.codex/`, `docs/` and `itl/changes/`
at the repository root. Retain shared [replay discovery](replays/README.md) until stable selectors and digests
work across a move. Preserve frozen handoffs, historical reports, session records and controlled data under
`llm-dlc/`. Extract active tools by responsibility. Keep existing job specifications and results in place.

Of 116,449 tracked paths at the baseline, 74,223 were under `verification/`, including 40,970 under
`results/` and 5,068 under `jobs/`. These are file counts. Moving a pending specification can change
the revision it tests. [The layout reader](verification/layout.py) explains this rule. Preserve job IDs,
the selected source commit and the link between a job and its receipts across any new layout.

## Plugin contracts

**One place to describe a component, one place to expose it.** A component owns its versioned interface
and requirements. The consuming repository owns the final list of exposed plugins in `.itl/plugins.toml`.
An installed package may offer more providers than a particular repository chooses to expose.

### At each folder boundary

Give each independently maintained folder a short README section named **Interface and dependencies**.
State its owner, purpose, supported imports or commands, input and output types, errors, side effects,
external requirements and the command or example that checks compatibility. Mark private subfolders
in the parent's inventory. A private folder inherits its parent's restrictions.

For a separately consumed component, keep a `component.toml` beside the implementation. Name the public
entry points and the consumers that may use them. Treat all other modules as private. Give the component a
stable ID independent of its directory. It can provide zero or more versioned interfaces. Declare direct
internal dependencies by interface and version, including optional ones. For each external package, executable,
service or data store give the operation that needs it, required version or compatibility test, whether it is
optional and what happens when unavailable. Reference the owning manifest or lock for exact versions.
Keep machine-local paths out of contracts.
Declare reads, writes, processes and network access separately from library dependencies.

For example, this proposed `loops/java-formal-verification/runs/component.toml` describes one provider.
The function names belong to a reviewed adapter binding. The manifest contains no executable command.

```toml
schema = "itl-component/v1"
id = "java.run-review"
version = "1.0.0"
owner = "java"
provides = ["loop-review/v1"]
requires = ["review-types/v1"]
public = ["java_runs.catalog", "java_runs.compare"]
effects = ["read-project-evidence"]

[[external]]
name = "python"
version = ">=3.11"
for = ["catalog", "compare"]
optional = false
on_missing = "unavailable"
```

In P1, `review-types/v1` names the host-supplied types in [run_review.py](loops/run_review.py).
A JDK is unnecessary for this reader. Declare it on operations that actually run Java. Keep the host contract
small enough that another provider can implement it without importing this repository's build tools.

### At the repository root

Use one explicit catalog at the Git root, beside the existing [project manifest](.itl/project.toml).
Preserve the existing project IDs, fixture pins, questions and [event schemas](.itl/events/landings.toml).
The catalog references components by ID and manifest. These sample paths point to proposed manifests
beside today's readers. A future folder move changes the locator and keeps the ID.

```toml
schema = "itl-plugins/v1"

[providers."java.run-review"]
manifest = "loops/java-formal-verification/runs/component.toml"

[providers."pelican.run-review"]
manifest = "loops/pelican-swarm-benchmark/runs/component.toml"

[defaults."loop-review/v1"]
page_size = 12

[projects.java]
bindings = { "loop-review/v1" = "java.run-review" }

[projects.pelican]
bindings = { "loop-review/v1" = "pelican.run-review" }

[projects.pelican.defaults."loop-review/v1"]
page_size = 8
```

The `providers` table is the complete exposure list. A binding chooses one listed provider for a project
and interface. Listing a plugin grants no authority to execute it. Discovery reads data only, follows
no symlinks, scans no arbitrary folders and runs no project code. A repository without a catalog retains
its existing commands and exposes no additional plugins. A broken declaration must give a diagnostic
without falling back to an unlisted provider.

Reject duplicate IDs or bindings, unsupported schemas, unknown keys, unresolved projects, missing required
dependencies, cycles, escaping paths and mismatched versions. Check that the ID in the manifest agrees with
the catalog. An unavailable optional dependency affects only the declared operation. Show the dependency
chain and the remedy. Resolve an exact compatible implementation from trusted installed or explicitly
registered adapters. Never install or fetch code during discovery.

### Override levels

Keep **exposure**, **selection**, **settings** and **permission** separate. Define legal settings, types,
bounds and overridable levels in each interface contract. Use the first applicable provider binding from
the project or repository default. An explicitly invalid selection fails. Only the root catalog may choose the allowed providers.
The project binding wins over a repository-wide `[bindings]` entry. If neither exists, leave the interface
unbound. For the pilot, an invocation can change settings but cannot switch providers.

Resolve ordinary settings in this order, later values winning per field.

| Level | Example |
| --- | --- |
| 1. Shipped interface defaults | The review interface shows 12 entries. |
| 2. Repository defaults | `.itl/plugins.toml` sets the checkout's standard page size. |
| 3. Project defaults | Pelican opts into eight entries in the example above. |
| 4. Named workflow, kind or question | An explicitly configured review workflow requests six. |
| 5. Explicit invocation or reviewed brief | An interactive preview requests four. A durable brief freezes approved settings at admission. |

Omitted fields inherit. Lists and structured values replace as a whole unless the contract defines another
merge rule. Reject unknown or disallowed overrides, including conflicting values at one level. For the example,
Pelican resolves to eight, the configured workflow to six and its explicit preview to four. A plain Java list
stays at twelve. The eight-entry override is a test case only. Preserve today's twelve for both pilot readers.

This builds on [question defaults](engine/cli/README.md#declare-a-question) and
[queue settings with recorded origins](factory/briefs/queue_settings.py). Keep their current semantics through
adapters, including kind selection, explicit-only fields and durable amendments. Machine limits, source
permissions, disclosure, operator grants and required writer checks remain independent constraints.
A lower level cannot waive them. A later invocation cannot reinterpret an admitted brief.

Version each contract independently of its providers. A breaking change gets a new interface version.
Support both versions during migration and use [deprecation](factory/deprecation.md) on superseded entry
points. A newly installed version never wins merely because it is newer.

Expose a read-only explanation of the selected provider, effective fields, source of every value, rejected
overrides, dependency chain and limits. For a recorded decision, retain the revision, contract version,
catalog and manifest digests, resolved provider version and code identity, effective non-sensitive settings
and origins. Use references for private inputs. Replay uses the recorded selection and inputs. If an exact
dependency cannot be recovered, report the gap. Replay never dispatches work.

## First adoption

**P1 starts with the shared [run review interface](loops/README.md#add-a-review-adapter).**
The [Java](loops/java-formal-verification/runs/review.py) and
[Pelican](loops/pelican-swarm-benchmark/runs/review.py) launchers already supply `catalog(root)`
and `compare(root, left, right)`. Keep the existing `loop-review/v1` response, loop IDs, source digests
and partial-coverage reporting. The host owns argument parsing and rendering. Use these existing commands
to capture the controls.

```sh
python3 loops/java-formal-verification/runs/review.py list --all --json
python3 loops/java-formal-verification/runs/review.py compare proof-backlog-sweep-2 proof-backlog-sweep-3 --json
python3 loops/pelican-swarm-benchmark/runs/review.py list --all --json
python3 loops/pelican-swarm-benchmark/runs/review.py compare cover-only cover-and-title --json
```

At the baseline the lists returned 891 Java cards and three Pelican cards. Both comparisons reported
complete coverage. Re-capture at the same pinned revision on both sides of the migration. Compare the
individual IDs, phases, sources, digests, coverage flags and outcomes, since totals alone can agree by accident.

1. Add the two manifests and the root catalog together with a validator. Provide read-only `itl plugins list`,
   `itl plugins explain` and `itl plugins check` over the same library resolver. These commands are planned.
   Start in the existing [Python client](engine/python/README.md) and its CLI export so the first version
   works before the workspace move. Keep one resolver for both the library and CLI.
   Verify nested-directory lookup, an empty catalog, two competing bindings, missing tools, invalid settings,
   an unlisted provider and a fixture that would fail if imported during discovery.
2. For P2, explicitly invoke each trusted reader through its binding. Compare the JSON controls, unfiltered
   text limits, missing evidence, invalid IDs and exit codes. Change a default and prove that a pinned replay
   stays unchanged. Keep existing launchers until callers have migrated.
3. After that pilot, use [workload adapters](jobs/README.md#what-the-pipeline-owns-and-what-a-workload-owns)
   as the first execution boundary. Replace the pipeline module passed as `core` with a narrow host interface.
   Preserve legacy job routing, the generic default, resolution permissions and the operator's release rehearsal.
   Then consider provider clients and cycle policies. Keep writer admission, redaction and publication authority
   outside overrideable plugin selection.

### Distribution check

Ship the interface definitions, validator, resolver and minimal working example with ITL. Keep the list
for this repository in this repository. In a clean consumer outside the checkout, build the minimal engine,
install the client, register a third provider using only the public contract and a new root catalog, and
exercise list, explain, selection and replay. Remove the provider and check the diagnostic. The example
must work without this repository's Python paths, Java tools, private stores or agent accounts.

The [Rust workspace](engine/Cargo.toml) currently has nine packages marked `publish = false`.
Before distribution, decide how dependency versions, packaged manifests, supported interface versions and
upgrade compatibility are tested. Moving the workspace alone leaves those decisions open.

## Before a move

- **Find callers.** Use `python3 factory test escapes PATH`, `python3 factory change explain PATH` and
  `python3 factory change callers PATH --json` at both ends. For verification scripts also use
  `python3 jobs/script_inventory.py --callers SCRIPT --at REV`. Check hooks, skills, startup paths and pinned
  jobs separately. At the baseline, [borders](factory/borders.py) found 81 classified modules outside
  `factory/` with a resolved dependency into it and 399 links in the other direction. The map normalizes
  forwarders and omits dynamic calls and most tests.
- **Protect inputs.** [Git ignores](.gitignore) currently cover `build/` at every depth. Narrow the exclusions
  before creating that source root. Verify tracked source, ignored generated output, model classes, fixtures,
  inspection targets, private inbox drops, pending attachments and runner state with `git check-ignore -v --no-index`.
- **Teach readers first.** Land dual-layout support in the [writer](factory/landing/writer_checks.py),
  [resolver](factory/base/dependencies.py), [area map](factory/base/area_map.py), import checks, tests,
  guide readers and service restart lists before relocating their inputs. The admitted writer materializes
  `factory/base/` in isolation and reads `factory/deprecations/`. Exercise a permitted repair, a new prohibited
  use, a partial commit, a stale merge and the next admission after the move. Check restart after changing
  just a manifest as well as after changing code.
- **Switch in stages.** Add the supported interface and its compatibility tests. Compare old and new answers
  before switching defaults. Use [visibility and deprecation](factory/deprecation.md) to keep internals private,
  observe old routes, block new uses and close old folders to additions. Avoid adding a second writer,
  watcher or live dispatcher. On disagreement keep the old route authoritative and retain the evidence.
- **Verify and close.** Follow the repository's [test procedure](llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays)
  and [application controls](loops/README.md#check-a-change). Compare identities and execution counts.
  Update links, service copies and the status row. Record remaining historical obligations.
  Use the [retirement register](llm-dlc/retired.md) only when removal is justified.
