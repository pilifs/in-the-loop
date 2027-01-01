# Commission work in the factory

Write a Markdown brief. Drop it in `planning/inbox/manual/` in the **default watcher checkout** and ask for `/intake-brief NAME`. A [starter](templates/brief.md) and an [optional private note](templates/intake.md) are available. A ready document can go in unchanged.

| Ask | What you get |
| --- | --- |
| `/briefs waiting` | Drafts needing your decision, automatic drops for the watcher and pending receipts |
| `/intake-brief sample` | Read the proposal, explore the instructions or files, adjust choices and confirm |
| `/update-brief sample` | See precisely what would change and approve a revision or move |
| `/brief sample` | Read the plan, origins, history, actual settings and outcome |
| `/run-status sample` | See the phase, execution legs, job waits and next decision |
| `/briefs completed` | Look up earlier work, including archived entries |

## Interface and dependencies

Existing definitions and reviewed attachments live in `briefs/accepted/` and `briefs/artifacts/`.
Use [the path rules](../build/libs/brief_paths.py) for new definitions and the local
`planning/inbox/manual/` and `planning/inbox/auto/` folders.
[Authoring](../planning/briefs/brief_authoring.py) and [parsing](../planning/briefs/durable_brief.py)
prepare the text for [intake](../planning/intake/brief_intake.py) and [delivery](../planning/intake/intake_delivery.py).
A preview leaves the checkout alone. Admission commits the reviewed bytes and attachment paths under
queue ownership. See [the path checks](../factory/test_brief_paths.py).

## Plan a product change

To plan one bounded product outcome, start with the [planner’s handoff](../llm-dlc/loops/product-planning-handoff-v2.md).
Check the relevant component and the evidence for the proposed outcome.
For a continuation, read the generation record first. Use the input, output and handoff named
in the saved message. The [phase reader](../llm-dlc/tools/single_run.py) checks an earlier handoff against
its admitted digest. Preserve that file even if it points at the former root manual.

To recover an older proposal, follow its pinned evidence in the [temporary planning handoff](../docs/planning-triage.md).
For current behavior use the [component guide](../README.md#what-is-here) and for shared guarantees
the [design principles](../docs/architecture.md). New proposals go through project planning.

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

Only `planning/inbox/` is watched. New admissions write `planning/accepted/` and `planning/artifacts/`.
Briefs from before the [move](../restructure.md#planning) stay in `briefs/accepted/` and `briefs/artifacts/`, also when
they are amended. Moving an attachment changes a reviewed part of the brief. Resume a pending decision by queue name.
It ends where it was approved. A file in the old `briefs/inbox/` is never read. `intake list` and the watcher's notice say
under `leftBehind` how many lie there.

A bounded brief states what someone can check under `## Stopping point`. An example in a code block doesn't count. An open-ended brief declares `queue.ending: open` and describes its direction below. Intake presents the objective, the stopping point or **Ending: open (runs until held)**, and a table of proposed phases, models, efforts, sessions, ownership, prompts, limits and queue placement. It flags deviations from [intake preferences](preferences.md) or the [queue defaults](../llm-dlc/loops/brief-kinds.json). Ask to expand any section or try a different setting. Inspecting a plan starts nothing. Only confirmation admits the final plan. A changed source, note, enabled file, effective setting or affected position requires another preview.

For unattended intake, finish the note and supporting files first. Move the finished Markdown into `inbox/auto/` last. This explicitly delegates assessment and admission to the active watcher. It can still ask for help. The queue and single-run waits check for changes at their regular polls, including when the queue is empty. A watcher needs to be running and waiting to notice arrivals. If it is away, the files wait. An auto drop that nobody has handled is named again every 15 minutes, a manual draft once. If the local list of earlier notices is damaged, it is rebuilt and a draft can be named once more. No background process starts a model.
After either kind of intake, [each workspace has one turn](../llm-dlc/specification.md#the-brief-queues-turn).
When the turn is free, it goes to the first unfinished brief for that workspace in queue order.
Once a brief begins, it keeps the turn until it lands, is moved back or is set aside with `hold NAME`.
Putting another brief ahead of it leaves that turn unchanged.
Different workspaces can proceed in parallel within capacity limits. A global `hold` blocks new foreground starts in every workspace.

## Open-ended briefs (north stars)

Use an open ending when each useful result should suggest the next investigation. The name “north star” alone has no effect. Put the [declaration](../llm-dlc/durable-briefs.md#domain-ending) at the very top of the file and close the brief with this section.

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
queue.setup: claude-opus-5-6
queue.earlySetup: yes
---
```

This authorizes only setup. Domain work and review keep their place in the queue, ownership and session policy. Choose `no` if setup depends on changes still underway. Briefs awaiting a handoff and briefs with setup disabled are ineligible.

Use `/update-brief NAME` to change this decision while the brief is queued. The review shows any existing preparation. The queue checks prior work against amended inputs before using it. `earlySetup=no` leaves ordinary setup enabled when the brief’s turn comes. A new submission starts without this permission unless explicitly authorized. For automatic intake the watcher needs the user’s instruction for this brief, including a standing instruction that covers it. A file alone cannot grant permission.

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

`intake list` shows `conflicts` when waiting drafts can't all be admitted as they are: the same text, the same file name in both folders, or file names that give the same queue name. Each group says what to do. Settle them in the order given, because a new name doesn't help a draft whose text another one shares. The list changes nothing. Admission refuses the second draft of a group as before.

Use `--content` locally when the prose is needed. It includes any companion note in the preview. `--reason` is public. A watcher handling an explicit auto drop supplies a reason on preview and repeats that command with `--automatic "$PREVIEW"`. It waits for the drop to settle. A warning leaves it for interactive review. A queue edit has a recorded reason. `--body FILE` replaces instructions while retaining settings and the attachment inventory. Reviewed changes to unstarted legacy briefs explicitly convert the queue's working copy to a durable record and leave the original file in place.

An accepted brief has a permanent [definition and delivery history](../llm-dlc/durable-briefs.md). Its execution choices are pinned. Session policies such as `previous` bind at launch. Host limits remain authoritative. Once a foreground phase has started, inspect the actual plan and use its phase controls. Never replace a launched generation.

The local queue can show a pending admission if publication was interrupted. `python3 llm-dlc/tools/brief_queue.py intake resume NAME` completes that decision using its saved inputs and the same journal files. The dispatcher and writer both withhold launch until committed bytes and writer selection agree. Keep any reported conflicting copy for inspection.

## Explore the result

For an ordinary product brief, open the report from the repository root.
Use the accepted file or the exact [retained input](../llm-dlc/durable-briefs.md#legacy-compatibility-and-canonical-writer-custody) supplied for your task.

```sh
python3 llm-dlc/tools/doc_links.py --result planning/accepted/NAME.md
python3 llm-dlc/tools/doc_links.py --result "$BRIEF"
```

Use `--result "$BRIEF#HEADING"` for a heading from the **report** list.
To compare it with the **request**, run `python3 llm-dlc/tools/doc_links.py --read "$BRIEF"`.
Append a heading from that list, for example `--read "$BRIEF#stopping-point"`.
This reads the authored Markdown without printing settings or delivery history. Both commands accept either path.

The reader verifies the definition against the accepted copy. A retained file also has to match
its digest filename. The [writer](../llm-dlc/tools/writer_runs.py) omits changing delivery history
from the retained bytes. Leave them untouched. If the brief or report changed,
[recover the earlier edition](#recover-an-earlier-edition).

Use `briefs/accepted/NAME.md` for a brief from before the move, in a checkout or a selected commit.
An explicit path must exist there. With a retained input or a change note that names just
the brief, the reader requires a single accepted copy across both folders. If both exist,
check the original handoff revision before reconciling them. A file at the other path
cannot replace a missing pinned input.

If you already have the path, `python3 llm-dlc/tools/doc_links.py --read llm-dlc/loops/NAME-results.md`
also works for older reports. Check the reported revision against the handoff. A report name can span
several attempts. For a bounded run the [controller](../llm-dlc/tools/single_run.py) can return the brief’s original
[stopping point](../llm-dlc/operating-notes.md#a-runs-results-page-says-where-the-work-stops)
when the input has a digest filename or the report has no such section.
For an open direction use the admitted brief to identify the goal and the report to assess progress.
The report cannot change the assignment. The watcher decides whether to continue.

Use the viewer's `/briefs`, `/briefs/NAME` and `/throughput` pages or `intake show NAME`. The run history distinguishes observed execution from the intervals between legs. Costs come from the run's turn records. Missing historical evidence stays unknown. The older `llm-dlc/traces/loops.json` covers earlier loops and is insufficient for the modern queue. Local queue progress can precede the confirmed public checkpoint.

### Recover an earlier edition

With a [change note that cites the report](../llm-dlc/history.md#recover-the-cited-report),
use `--result "$NOTE"` directly. For a handoff, set `COMMIT` to its full Git commit ID
and `BRIEF` to the retained input or the accepted copy, `planning/accepted/NAME.md` or `briefs/accepted/NAME.md`.

```sh
python3 llm-dlc/tools/doc_links.py --read "$BRIEF" --at "$COMMIT"
python3 llm-dlc/tools/doc_links.py --result "$BRIEF" --at "$COMMIT"
```

The reader uses local Git objects without switching the checkout. It verifies a retained file
from disk against its digest and the accepted definition at that commit. With the accepted path
alone, compare the printed definition digest with the one in the handoff.
A missing report leaves the request readable. Keep the outcome open until you can match the
attempt and evidence. A shared name or a page present in the same commit cannot do that.
