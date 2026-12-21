# Commission work in the factory

Write a Markdown brief. Drop it in `briefs/inbox/manual/` in the **default watcher checkout** and ask for `/intake-brief NAME`. A [starter](templates/brief.md) and an [optional private note](templates/intake.md) are available. A ready document can go in unchanged.

| Ask | What you get |
| --- | --- |
| `/briefs waiting` | Drafts needing your decision, automatic drops for the watcher and pending receipts |
| `/intake-brief sample` | Read the proposal, explore the instructions or files, adjust choices and confirm |
| `/update-brief sample` | See precisely what would change and approve a revision or move |
| `/brief sample` | Read the plan, origins, history, actual settings and outcome |
| `/run-status sample` | See the phase, execution legs, job waits and next decision |
| `/briefs completed` | Look up earlier work, including archived entries |

## From a file to a decision

```text
briefs/
  inbox/
    manual/
      sample.md
      sample.intake.md
      sample.artifacts/
        README.md
        cases.json
    auto/
  accepted/
    sample.md
  artifacts/
    sample/
      README.md
      cases.json
```

The inbox is ignored locally. Keep your original. Supply a companion note as `NAME.intake.md` when there is context about commissioning the work. The note itself stays out of the durable brief, journal and viewer. Session conversations are published under the usual trace policy. Leave sensitive information out of instructions and notes.

A bounded brief states what someone can check under `## Stopping point`. An open-ended brief declares `queue.ending: open` and describes its direction below. Intake presents the objective, the stopping point or **Ending: open (runs until held)**, and a table of proposed phases, models, efforts, sessions, ownership, prompts, limits and queue placement. It flags deviations from [intake preferences](preferences.md) or the [queue defaults](../llm-dlc/loops/brief-kinds.json). Ask to expand any section or try a different setting. Inspecting a plan starts nothing. Only confirmation admits the final plan. A changed source, note, enabled file, effective setting or affected position requires another preview.

For unattended intake, finish the note and supporting files first. Move the finished Markdown into `inbox/auto/` last. This explicitly delegates assessment and admission to the active watcher. It can still ask for help. The queue and single-run waits check for changes at their regular polls, including when the queue is empty. A watcher needs to be running and waiting to notice arrivals. If it is away, the files wait. No background process starts a model. A hold continues to prevent starts. A position influences order within the existing family and capacity rules.

## Open-ended briefs (north stars)

Use an open ending when each useful result should suggest the next investigation. The name “north star” alone has no effect. Put the declaration at the very top of the file and close the brief with this section.

```markdown
---
queue.ending: open
---

# <Ambition>

<Work, context and verification>

## Direction and progress

<Long-term ambition in one or two sentences.>

This brief has no finish line. It runs until a person holds it.
Keep <milestones already achieved> as the baseline for every change.

A cycle advances the work when <observable change for a reader, user or measurement>.
Use further cycles to <investigate friction or failure exposed by real trials>.
Prefer <a harder, less tested case> over <polishing a route that already works>.

Never trade away <invariants>. Restore any you find broken first.
Keep <exclusions> out of scope.

Keep llm-dlc/loops/NAME-results.md as a progress record. Include revisions,
decisions, exercises, evidence, checks and open limitations. Leave completion
claims out. End each cycle's report with the most valuable next direction.
```

Omit `## Stopping point`, “finish when” and “done when”. State safety requirements as invariants. The [questions brief](accepted/getintheloop-questions-north-star.md) predates the declaration. Its “Use further cycles” paragraph gives a concrete example of choosing unfamiliar applications, failed transfers or disputed interpretations.

The watcher judges progress toward this direction. Two consecutive cycles without new capability or evidence, repeated failure, a decision that needs the user or a person's hold are reasons to stop. Existing cycle limits and operational safeguards still apply.

## Prepare setup before the brief’s turn

Early setup is **off by default for every brief**. For a fully written brief with an independent setup phase, ask the watcher to prepare it while another brief is running. During review use `--set earlySetup=yes`. You can also propose it in the Markdown file.

```yaml
---
queue.generate: none
queue.setup: claude-opus-5-5
queue.earlySetup: yes
---
```

This authorizes only setup. Domain work and review keep their place in the queue, ownership and session policy. Choose `no` if setup depends on changes still underway. Whole-brief rosters use their [own preparation controls](../llm-dlc/whole-brief.md). Project entries, round members, work with a separate agent or worker view, briefs awaiting generation or handoff, and briefs with setup disabled are ineligible.

Use `/update-brief NAME` to change this decision while the brief is queued. The review shows any existing preparation. The queue checks prior work against amended inputs before using it. `earlySetup=no` leaves ordinary setup enabled when the brief’s turn comes. A new submission or generated child starts without this permission unless explicitly authorized. For automatic intake the watcher needs the user’s instruction for this brief, including a standing instruction that covers it. A file alone cannot grant permission.

`/briefs` shows the current limits. `/brief NAME` and `/run-status NAME` show the separate preparation state and the owning run when present. The queue initially allows one concurrent early setup and two prepared ahead. See [the controls and recovery procedure](../llm-dlc/early-setup.md).

## Include supporting files

Set `queue.artifacts: yes` in the top front matter or choose to include the folder during review. It defaults to off. Put regular, publishable files under `NAME.artifacts/`. Use `README.md` as a router explaining where to start. If omitted, the factory generates a path list. The optional `queue.artifactNote` is a single line of **public** guidance for the executing agent. Larger instructions belong in the router. Files can have subfolders. Use ordinary file names, with no links or special files.

```yaml
---
queue.kind: product
queue.artifacts: yes
queue.artifactNote: Read the baseline before comparing the two cases.
---
```

Review the inventory before admission. Selected artifacts are committed and can appear on develop. Use the existing archive or setup pipeline for restricted or oversized inputs. The brief links to the router from its body. The writer retains the definition and the worker verifies the file set and SHA-256 values at launch. Before launch, use `intake update` with `--artifacts yes|no` or `--artifact-note TEXT` to change inclusion or guidance. Previously committed files remain in history. A different file set after admission calls for a successor submission. Setup handoffs from running phases continue through their existing records.

## Inspect and apply from the command line

Run in the watcher checkout. Each preview prints JSON with a `preview` digest. The examples use shell placeholders for the value you reviewed.

```sh
python3 llm-dlc/tools/brief_queue.py intake list
python3 llm-dlc/tools/brief_queue.py intake preview sample --content
python3 llm-dlc/tools/brief_queue.py intake preview sample --artifacts yes --set cycles=3
python3 llm-dlc/tools/brief_queue.py intake preview sample --artifacts yes --set cycles=3 --confirm "$PREVIEW"
python3 llm-dlc/tools/brief_queue.py intake show sample
python3 llm-dlc/tools/brief_queue.py intake update sample --before later --set cycles=4 --reason "Allow one more cycle"
python3 llm-dlc/tools/brief_queue.py intake update sample --before later --set cycles=4 --reason "Allow one more cycle" --confirm "$UPDATED_PREVIEW"
```

Use `--content` locally when the prose is needed. It includes any companion note in the preview. `--reason` is public. A watcher handling an explicit auto drop supplies a reason on preview and repeats that command with `--automatic "$PREVIEW"`. It waits for the drop to settle. A warning leaves it for interactive review. A queue edit has a recorded reason. `--body FILE` replaces instructions while retaining settings and the attachment inventory. Reviewed changes to unstarted legacy briefs explicitly convert the queue's working copy to a durable record and leave the original file in place.

An accepted brief has a permanent [definition and delivery history](../llm-dlc/durable-briefs.md). Its execution choices are pinned. Session policies such as `previous` bind at launch. Host limits remain authoritative. A newly generated brief inherits the reviewed execution choices. Existing project, round, roster and portable record workflows retain their own admission procedures. Once a foreground phase has started, inspect the actual plan and use its phase controls. Never replace a launched generation.

The local queue can show a pending admission if publication was interrupted. `python3 llm-dlc/tools/brief_queue.py intake resume NAME` completes that decision using its saved inputs and the same journal files. The dispatcher and writer both withhold launch until committed bytes and writer selection agree. Keep any reported conflicting copy for inspection.

## Explore the result

Use the viewer's `/briefs`, `/briefs/NAME` and `/throughput` pages or `intake show NAME`. The run history distinguishes observed execution from the intervals between legs. Costs come from the run's turn records. Missing historical evidence stays unknown. The older `llm-dlc/traces/loops.json` covers earlier loops and is insufficient for the modern queue. Local queue progress can precede the confirmed public checkpoint.
