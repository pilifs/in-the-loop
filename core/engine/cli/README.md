# Start with one question

What would changing our instructions disturb? Which conclusions could we keep?
`itl` is a Linux foreground command. Try a review offline or record work in an existing Git worktree.

## Install one binary

To use `itl` in another project, follow [the install page](../install.md). From this checkout with Rust 1.89+, run

```sh
cargo install --locked --path core/engine/cli
```

With the locked dependencies already cached, add `--offline`.
Cargo builds the CLI with the graph, journal, standard observations, local storage, Git, jj, command harness and swarm example.
The build uses Cargo's usual cache and installation location. It requires no verifier, Python interpreter, provider SDK or factory.
For a smaller binary, add `--no-default-features` to omit jj and swarm support.
The optional Linux [`inbox-lab` feature](../tools/inbox_lab/README.md) adds `itl inbox-lab` for disposable storage experiments.
Leave it disabled for normal use.

With Git and Python 3.11+, [check three recorded answers](../../../.itl/README.md#ask-a-question-about-this-checkout)
without saving anything. For a [browser review](#try-a-review-in-your-browser), `itl demo first-review`
creates a private folder with an HTML page and its sample data.
The demo and recording commands work without project initialization. No hook, service, telemetry, network request, Git or agent configuration change is needed.
[`itl agents on`](#record-the-agents-in-a-project) adds hooks to your own settings of Claude Code, Codex and agy.
[`itl agents git on`](#trace-an-ordinary-git-commit) separately enables Git notifications in one repository.
The child you explicitly launch keeps its ordinary permissions, environment, repository access and network behavior.

## Set up a project

Run `itl init` in a Git project, or ask an agent working there to do it.

```sh
itl init
```

It adds `.itl/README.md`, [a short guide](src/init/guide.md) to recording for the people and agents who work there,
and `.itl/project.toml`. The checklist asks you to point others to the guide, run the
project's required checks and commit just the setup. It names the branch, or jj if the checkout uses it.
You decide which steps to take and what the files say. Existing files are kept, and nothing else is changed or committed.
If one of the two files is a folder or a link, it stops and adds nothing.

It only suggests files that belong to the checkout. If `README.md` is something else, for example a link to a file
outside, it says to ask you where the line should go.

Run it again to see what is left. Python is not needed. Inspect a suggested run with
`itl show`. Before linking it, identify which changed files it exercised. A check
from just before committing can support the change. If it covered unrelated code
or you can't tell what it checked, leave it unlinked. The [first link](src/init/guide.md#make-the-first-link)
example uses `git grep` to check one thing after committing. The instructions at `HEAD`
mention `.itl/README.md`. Link that invocation only if it helped with that commit.

`Ready.` describes setup. It shows one recorded run with exit 0, its starting commit
when known, and the current `HEAD`. Direct links single out that run. Whole-session
links include later runs too. Each scope shows up to three target commits and the
number of others. A link still counts after the branch advances. It supplies no
test result for the new commit. Even with an unchanged `HEAD`, a command can see
unfinished edits. Say what it actually checked when you report the result.

A repository is one project by default, even a monorepo.
[List projects in `.itl/project.toml`](#set-up-one-git-worktree) only if you want to split it.

## Record the agents in a project

Switch it on once, and `claude`, `codex` and `agy` are recorded in this repository without a prefix.
An agent asks the user first, because this adds a hook to the user's own settings of each of them.

Everything else in those files stays as it is, and they can be links to your dotfiles.

```sh
itl agents on
itl agents
```

It covers this repository and its other worktrees, for this user only. `itl agents` shows what arrives: the last event of
each running Claude Code session, and for Codex and agy the last one in this worktree. If events were lost or something
keeps a hook from running, it says so.

If `itl agents` says `incomplete session list`, it could not read some Claude Code entries or
identify their checkouts. It still shows the sessions it could place here. There may be more,
even if none appear. A failed query or an entirely unreadable list gives `cannot list its running sessions`.
If a session is listed but its history is unreadable, the warning appears beside that session.

Start them as usual. A conversation is one session, also after you resume it. Each start that the client reports is an invocation in it.
`itl sessions` shows each conversation in numbers, and `itl show --tools` its turns and tool calls.
`itl agents off` ends it. What was recorded stays, and the hook goes once no repository uses it.
A run with [`itl run --tools`](#record-tools-while-a-command-runs) is recorded from its output and leaves the hook out by itself.

**The three clients differ:**

| | Claude Code | Codex | agy |
|---|---|---|---|
| Oldest version | 2.1.335 | 0.150.0 | 1.5.22 |
| Settings | `~/.claude/settings.json` | `~/.codex/hooks.json` | `~/.gemini/config/hooks.json`, which the Antigravity apps read too |
| Your approval | not needed | Codex asks when it next starts | not needed |
| A session that is open | joins | joins after your approval, or once you reopen it | joins |
| Leave one session out | `ITL_HOOKS=off claude` | `ITL_HOOKS=off codex --no-daemon` | `ITL_HOOKS=off agy` |
| A shell command that ends | completed or failed | `finished, result not reported` | completed or failed |
| Another call that fails | failed | `no recorded finish` | failed |
| Not reported | | | prompts, resumes, compactions, interruptions and the end of a session |

Without your approval Codex leaves the hook out and says nothing, also in `codex exec`. `itl agents` tells you.
Its windows share one background process, and with it the variables of the window that started it.
If nothing arrives any more, run `codex app-server daemon restart` without `ITL_HOOKS` while no window is working. Open windows go on after it.

### What an agent runs

It joins the agent's session. Nobody has to pass an ID on.

| The agent runs | In the history |
|---|---|
| `itl run -- COMMAND` | An invocation in the conversation. With `--session` or `--agent` you choose another place yourself |
| A program that [appends an event](#record-a-domain-event) | The event keeps a note of the session, and in Codex and agy also of the tool call. `itl events inspect` shows the note, `--from` and `--session` follow it |
| `itl agents session` | Nothing. It prints the session, or fails and says why there is none |

The nearest agent among the parent processes decides, and its variables name the conversation. So an agent that another
one starts has its own commands, and a service or terminal that an agent left behind has none. Claude Code's sandbox
hides the agent, so there the variables alone decide. The session says who most likely ran a command. It proves nothing.
An agent started with `itl run`, a `--tools` recording and a planned `--request` keep a session of their own.

**A sandbox can keep commands from the history.** `itl run` then says `this command may not write to …` and runs yours
without a record. To allow it, add the folder to the paths in your own settings. If you set `XDG_STATE_HOME`, it is
`itl` in there:

| | |
|---|---|
| Codex, by default | `writable_roots = ["~/.local/state/itl"]` under `[sandbox_workspace_write]` in `~/.codex/config.toml` |
| Claude Code, with its sandbox on | `"sandbox": {"filesystem": {"allowWrite": ["~/.local/state/itl"]}}` in `~/.claude/settings.json` |

### What it keeps

**It keeps** the times of sessions, turns, subagents and tool calls, and the kind and result of each call.
The client's own IDs become hashes. Prompts, answers, commands, file names and output are never kept.

**It cannot see** how the process ended or a command's exit status, only what the client calls it. A call without a result can have failed.
A session that was already running when you switched it on shows as recorded from the middle on.
A tool result counts for the launch that started the call, also when it arrives after a resume.
A session that leaves out your user settings, for example with `claude --setting-sources project`, has no hook and is not recorded.

**It says when an event was lost**, for example on a full disk. `itl agents` and `itl sessions` then show
`some events were lost`, and the invocation has a `gap`. `itl agents` adds when that last happened, for Codex and agy in
any session of this worktree. `itl sessions` shows which one it was. [What leaves such a mark](../local/README.md#the-queue-for-agents).

**It never stops an agent.** The hook prints nothing and always succeeds, also with a missing, broken or older `itl`.
A tool call waits about 1.5 ms for it. The end of a turn, and every 200th event within one, also waits
[until its events are in the history](../local/README.md#the-queue-for-agents).

For a program, `itl events --source hook/claude --json` has the same facts as events, and so have `hook/codex` and `hook/agy`.
`turn` and `agent` are hashes that tell the turns and subagents of a session apart. `build` is the `itl` that took the call.

| Kind | Data |
|---|---|
| `SessionStarted` | `mode`: startup, resume, clear or fork |
| `SessionEnded` | `reason`: clear, resume, logout, prompt_input_exit or other |
| `PromptSubmitted` · `TurnStopped` · `TurnFailed` · `TurnInterrupted` | |
| `TurnStarted` | From agy, which names no turn: the agent starts to work, after a prompt or when something in the background ends |
| `ToolStarted` | `tool`: a category, such as `command_execution` or `file_change` |
| `ToolFinished` | `tool` and `status`: completed, failed, cancelled, or unknown if the client does not say |
| `SubagentStarted` · `SubagentStopped` | |
| `CompactionStarted` · `CompactionFinished` | `trigger`: auto or manual |
| `EventLost` | Stands for an event that was lost. There can be more, because a full queue leaves only one for each session |

A value that a client adds later reads `unknown`.

## Reopen a session

In an ordinary Git checkout, prefix the command you already use with `itl run --`.
The foreground adapter observes the process and its outcome. It does not inspect a conversation or save the command line.
Try `itl run -- true` or start your agent with `itl run -- codex`.
Give a step a short private label if you want to recognize it later.
To include tool outcomes from a noninteractive client, [record its JSON output](#record-tools-while-a-command-runs).
For an existing recording, see [Codex](#follow-the-tools-in-a-codex-turn),
[Claude Code](#follow-the-tools-in-a-claude-code-turn) or [agy](#follow-the-tools-in-an-agy-turn).

```sh
itl run --label "check rounding" -- python3 -m unittest
itl sessions
itl show
```

`show` defaults to the most recently started session or resumed session. Numbers change as you work.
Use `itl show SESSION` for a stable reference. Reuse a session with `run --session SESSION`, for an agent on the same client.
This groups processes locally. Resume the provider conversation separately using that client's own command.
A long conversation shows its ten latest commands. Add `--tools` for all of them.

After a return, `itl sessions` still shows the most recent earlier label
if it differs from the current one. It also flags the latest earlier step
with a gap, unknown completion, signal, launch failure or nonzero exit.
Step numbers count starts within that session. The linked commit count
includes each commit with an active assertion once. Open the session to
check which steps contributed.

To open one step, use the invocation ID printed by `itl run` or choose it in advance.

```sh
step=$(itl id)
itl run --once "$step" --label "first check" -- true
itl show "$step"
```

`itl show INVOCATION` opens the process, declared inputs, observed output,
tool calls, step-specific commit links and events that name this invocation.
It also previews reactions reachable through those events. Follow **full session**
to see other invocations, later consumers, picks and whole-session assertions.
Pass `--tools` to expand the tool list, or `--at HEAD` to inspect an earlier
journal revision. These commands also work with `--offline DIRECTORY`.

To declare a handoff, record the first step with `--output expected.txt` and the next with
`--input INVOCATION expected.txt`. ITL checks that the selected bytes match a successful output.
The declaration comes from you. What the program did with the file remains unknown.
Open the producer's full session to see which steps declared the handoff and
how they finished. Each link opens the receiving step, which links back to the
producer. Times are UTC. Start order follows the journal even when a clock changes.

If names are safe to keep privately, add `--file-names` to each step where you
want to see them. Try this in a disposable checkout with one commit.

```sh
example=$(itl id)
check=$(itl id)
itl run --once "$example" --file-names --label "write example" --output expected.txt -- sh -c 'echo 2 > expected.txt'
itl run --once "$check" --file-names --label "check rule" --input "$example" expected.txt -- grep -qx 2 expected.txt
itl show
itl show 2
```

Both sessions show the file handoff. `itl why` shows the names on the linked
steps. The flag keeps the final UTF-8 component of the selected instruction,
input and output paths only when the corresponding fingerprint was recorded.
The byte comparison works across a rename. A name alone creates no connection.
Use a current CLI to read histories containing these optional details. Older
session readers can reject the new detail types.

If you chose between attempts with `itl pick`, use the printed pick ID in place of the
invocation in `--input` or `--uses`. Both `show` and `why` lead back through the pick to the
selected invocation. Its session lists the steps that used the pick. Other candidates
remain visible in their own sessions, even if they finished after the choice.

### Find a session in a program

`itl sessions --json` returns a private `itl-sessions/v1` index. The
`sessions` list follows the same order as the numbered view, newest
start first. Pass its journal `head` to `--at` to keep the same order
and observations when following links. An empty journal gives a null
head and an empty list. Use `--offline DIRECTORY` to read a saved copy.

Each session has its `id`, `client`, `invocations` in start order and
sorted, distinct `commits` with active links. Each invocation has its
`id`, `started_ms`, private `label`, process `outcome` and capture `gap`.
An agent's own launch also has its numbers from the hooks in `agent`. `lost` there counts the events known to be lost.
A missing label or unknown outcome is null. Use `itl why COMMIT --json`
to check the links' scope before attributing a step. The index opens
session details and skips application payloads.
[Python example](../python/events.md#find-a-recorded-session)

### Resume work after a tool failure

Use an invocation ID to check one step or a session ID or number to check all its
invocations. For example, after [recording a Codex turn](#follow-the-tools-in-a-codex-turn), run

```sh
itl show "$step" --tool-summary
itl show "$step" --tool-summary --at "$head" --offline "$copy"
```

The summary reads the same checked turns as [the full report](#read-recorded-tools-in-a-program).
It lists every failed, cancelled, unfinished or ambiguous call, even after the three-call
preview. Follow the printed `itl events inspect` command to the finish or, if absent,
the start. The links keep the journal head and offline directory. The last link opens
all calls with `--tools --json` at that head. A wrapper can exit zero despite a failed
tool. The next recorded success follows journal finish order and may be unrelated.

A missing turn leaves tool activity unknown. An explicit capture failure, an interruption
and a finish with unknown status each keep their own evidence. Native OpenCode reports
tools only at completion. Other unpaired finishes have a missing start. Counts of gaps,
status and nonzero exits can overlap.

Token figures cover recorded steps in the selected invocations, grouped by source and
capture basis. Missing counts are `?`. A known subtotal covers just the available
counts. Fresh input, cache writes and cache reads are separate. Output already includes
reasoning. Keep the reading private.

### Read recorded tools in a program

Run `itl show --tools --json` for the latest session. Put a session number,
session ID or invocation ID after `show` to select another. The
[Python example](../python/events.md#build-a-check-from-one-recorded-turn)
uses `history.tools(step)` to make a checklist from failed tools.

Run `itl python --sessions .` to [read a supplied native history](../python/sessions.md)
without hooks or compare it with the saved report. The [exported names](../python/sessions.md#use-the-exported-names)
also cover thread lineage, responses, attempts and a disposable SQLite index. The discovery
trial accepts explicitly supplied invented stores. The export itself reads no history.
This creates an `itl_sessions/` package
in the chosen directory. ITL publishes all modules together and refuses to replace an
existing package or shadow an `itl_sessions.py` entry, including a dangling symlink.

The `itl-tools/v1` report gives the journal `head`, local `session` and
`invocations` in start order. Use `--offline DIR` and `--at HEAD` for a
saved view. With no recorded session the default selection returns a null
session and an empty list. An unknown explicit selection fails.

* Each invocation keeps its `id`, process `outcome`, `gap`, optional
  `capture_failure` event ID and `turns`. A later declaration leaves the
  original capture failure visible.
* A turn gives its `source` and `basis`. `hooks` is what itl's own hook recorded. An event that a
  program appends under the same source name stays an ordinary event. For `stdout` and `declared`,
  `result` opens the observed or imported stream record. For `client`,
  `selection`, `supplied`, `binding` and `result` open the factory adapter's
  separate observations when available. Once a result arrives, it retains
  a binding only if it cites that binding. An `interruption` gives the stage
  and event ID where observation stopped. A turn's `outcome` and child
  `exit` can differ from individual tool results. Missing values are null.
* When Claude resumes within one command, each turn has an `init_line`
  and, if a result arrived, a `result_line`. They share the same stream
  record. Inspect that record for the digest of the entire command output.
* The `tools` list follows first observation. A call gives its `tool`
  category, `start` and `finish` event IDs, `finish_offset` in the journal,
  `status` and `exit`. Missing starts and finishes stay separate. A finish
  with null status has no recognized verdict. Use `itl events inspect ID`
  with the same revision to open either end. For agy streams,
  `skipped_foreign_steps` counts updates excluded from matching.

The report omits labels, paths, provider conversation IDs and payloads.
Keep it private. A client or declared event still depends on its producer.

### Find the command that made a commit

In a checkout that uses the [Factory commit writer](../../../llm-dlc/specification.md#local-commit-writer), try

```sh
itl why HEAD --origins
itl why 42bd103 --origins --json
```

Omit the revision for this checkout's HEAD. A prepared commit is visible immediately by ID, even from another linked worktree.
This preview reads the private writer record directly. It works without a background process or a push.
The ordinary `why` still shows [message references](#let-a-commit-name-its-session). File searches and saved histories keep their existing behavior.
Only a live query can use `--origins`. It reads no message trailers and never runs project code.

* **Prepared** and **Requested** identify the actor the writer recorded for that action. An integration request can come from
  somebody else. **Landed** moves the line. **Satisfied** can mean another landing brought the commit in.
* **Caller** comes from the recording at the time of the command. A recorded native Codex tool start can identify the exact call,
  turn and launch. Claude can identify the session from its project checkout. An agy child call must match its handle in
  the root conversation. A session alone gives no turn. A service or managed run cannot borrow its launching agent's call.
* **Attempt** identifies a managed Codex attempt in the launch checkout when the live wrapper, selection, delivery and
  thread binding agree. A missing binding or a closed attempt leaves a gap. The attempt alone identifies no turn or call.
* **Selected** identifies the incoming tip, any recorded conflict resolutions and a merge the writer created. You can
  query either end of this relationship. The selected tip keeps its own maker even when the watcher asks for integration.
* **Turns** lists recorded prompts and tool turns through the initiating call. The list starts just after the
  last observed successful operation for this workspace, journal, session and agent. A private preparation counts immediately.
  A direct request counts when it lands, even if a later process retries that same pinned attempt. The original
  caller supplies the boundary. A failed attempt or an already satisfied request does not advance it.
  Two operations inside a call can share a turn. An explicit resume after a recorded session end in the same journal
  can continue an interval. A fork starts its own history even if the earlier launch was incomplete.
  A missing close, an intervening gap or competing launches prevent a join. Matching session IDs alone never carry an interval across journals or subagents.
  The list describes activity and makes no claim about which lines it produced.
* **Gap** explains missing evidence. For the first visible operation in an intact history the list starts at the recorded
  launch. It may miss earlier turns or include activity before an unrecorded commit. If a relevant success lacks a marker,
  markers arrive out of order, or history ends before a predecessor can be established, the report withholds that list.
  The next reliable marker can start a new interval. A missing producer checkout leaves the receipt visible.
  Older commits may have only writer events.
  A clone without private refs yields Git facts and a gap. Reviews, edits and contributions are outside this preview.

`--origins --json` returns `itl-commit-origins/v1`. The report includes the exact commit, tree, parents, pinned `record_head`,
ordered writer `events`, `origins` and `gaps`. Each origin includes a record ID, receipt, previous record ID (`after`, or null)
and ordered turn handles. Qualify each call by the receipt's journal, group head and absolute event offset.
A `managed-attempt` identifies its wrapper launch and the selection, delivery and thread binding events. The offset
and head identify the binding. An integration event records its incoming commit, ordered resolutions and candidate.
Only verified Git parent relationships connect them. The query looks up at most 32 additional commits for this check.
The [index](../local/README.md#commit-provenance) selects up to 4,096 writer records (16 MiB).
A direct fallback checks that many recent records. Discovery covers up to 1,024 Git worktrees (1 MiB)
and a turn interval covers up to 4,096 events of the selected session. Unrelated events do not use that allowance. It reports a gap when evidence falls outside these bounds. Keep reports private.

### Trace an ordinary Git commit

Run `itl why HEAD --collaboration` in any ordinary Git checkout. The report starts with the exact
commit, tree and parents. It says “not on record” where the local evidence gives no maker,
predecessor or review. This also works in a fresh clone. Author names, messages and similar
patches cannot identify a session. The query leaves recording settings alone.

To record future Git operations on Linux, ask the user before enabling the hooks.

```sh
itl agents git
itl agents git on
git commit -m "Describe the change"
itl why --collaboration
itl agents git off
```

This opt-in covers the common Git directory and linked worktrees for this user. The installed
`itl` must be on PATH outside the checkout. The default hooks directory and Git directory must
belong to the user. World-writable directories and Git config files are refused. Group writes
require a private enclosing folder or a verified private primary group with no access ACL.
Only local membership files are checked. A custom hooks path,
configured hook for these events or occupied hook name prevents setup. `itl agents` reports status.
`itl agents off` disables both kinds of recording. Either off command preserves history and
leaves edited or replaced Git hooks in place. `ITL_HOOKS=off` excludes a command.

A committed `reference-transaction` and a `post-commit` from the same Git process and worktree
identify the new object even if HEAD moves. A branch update alone provides no maker.
With [agent recording](#record-the-agents-in-a-project) enabled, the reader can also verify
a session or the exact committing call and turn. The Git observer uses Linux process metadata.
Hidden processes, unsupported commands, disabled hooks, a full journal or a failed callback
can leave gaps. Failure to record leaves Git free to finish.

In [v2 JSON](#pin-and-replay-a-commit-report), `git.observations` distinguishes separate operations
on one object. Git `origins` give the source journal and record. Their `extent` is `session` or
`committing-call`. Only the latter can include the observed turn and tool start. The observer
records no command, path, message, provider session name or author address.

Each `predecessors` entry gives an earlier commit and the evidence for that direct step.
Git's `post-rewrite` supplies amend and rebase pairs, including multiple inputs to a squash.
A registered jj repository can supply a `jj-evolog` operation. A verified writer replacement
supplies a `writer-line` record. Ask about the earlier ID separately for its maker, turns
and review. The recorded edge remains visible if Git prunes an
intermediate object. Its unavailable tree and unconfirmed maker stay out of the answer.
A review covers only its recorded range. No rewrite extends that range.

In a registered jj workspace without its own `.git`, these optional views and `--origins`
resolve the default or `jj:@-` to the single saved parent. You can also give a full commit ID.
A merge or root working copy requires the full ID. The [workspace check](../adapters/README.md#local-history)
verifies the owner, workspace registration and Git store. Fresh repositories need no config ID. A shared store uses the owner's recorded evidence. A jj internal bare store
has no worktree streams to discover. Unsaved edits remain untouched. A linked Git worktree
keeps its own HEAD.

### Pin and replay a commit report

To follow a commit across linked worktrees, ask for `itl-provenance/v2`. Keep the JSON in a private file.
For example, with `report` set to a file outside the checkout and `commit` set to a full ID, run

```sh
itl why "$commit" --json=v2 --tools > "$report"
itl why "$commit" --as-of "$report"
```

A live report defaults to HEAD. It includes Git tree and parents when available, Git and writer `origins`, writer
`landings`, and the repository's session and invocation `assertions` with any withdrawals. `--tools` adds
ordered tool starts through each observed commit call, including its turn and launch. Later results do not
extend that interval. Shared events identify the source journal, ID and sequence. A matching copy of a
writer event adds evidence to the original row. A conflicting copy stays separate and gets a gap.
The [collaboration fields](#see-who-reviewed-a-change) use the same shared position. A later review
can change the live answer without changing the earlier snapshot.

`calls` follows commands that the shared journal recorded from a native session. A queued start is `pending`
and has no inspectable event yet. Once normal capture files it, the next live query shows it once as `recorded`.
The query leaves every queue alone. Two competing recordings are `ambiguous`. A missing match is `unresolved`.
`coverage.freshness` distinguishes a current read from incomplete catch-up. `coverage.capture` and `gaps` describe
limits of the available evidence. An unavailable Git object leaves `git` null when recorded facts identify the full ID.

The `snapshot` pins repository identity, rules, registered sources, writer record, descriptor and available control, the shared head
and each available private journal head separately. These positions have independent orders. An append beyond a
pin belongs to a later report. The [local index](../local/README.md#commit-provenance) catches up without a daemon.
A checked report stays reproducible after later appends and packing, including a pending observation.
Replay checks the full ID, digest, local receipt and original boundaries. It takes no source paths or commands
from JSON. Missing evidence stays missing. If a later withdrawal invalidates an active assertion, replay withholds
the answer. Exit 3 means a required boundary or permission is unavailable. Exit 2 covers invalid arguments,
a different repository and damaged report input. A valid report with gaps succeeds. Reports are limited to 16 MiB.

Use [Events.provenance()](../python/events.md#pin-a-commit-report) in Python. The existing `--json`,
`--at` and `--offline` commands keep their single-journal behavior.

### Trace an OpenCode or Pi action

Run `itl why REV --collaboration` for a commit or `itl why --job ID` for the
worker submissions that returned a job ID. Both have a `--json=v2` view.
A job query is separate from the history of a commit. For example, to pin
the answer for a job and replay it later in the same repository, use

```sh
itl why --job "$job" --json=v2 > "$report"
itl why --job "$job" --as-of "$report"
```

Keep the file private. The answer is limited to this Git store's registered
journals. In a job report, `coverage.submitter` summarizes the verified
`submissions`. Each row identifies the request, returned result, action
and physical submission attempt. A reuse identifies the later request.
It gives no credit for creating or executing the earlier job.

An [offline worker](../../../build/orchestration/clients/README.md#import-worker-history-into-itl)
needs one `itl run --events` invocation per prompt. The host records an
attempt, delivery, binding, tool start and matching finish, then confirms
the exact running and terminal checkpoints. Its confirmation covers the
one-turn export. Import the same bytes with `--last-turn` on the exporter
and `--checkpoints` on the importer. An earlier multi-turn import remains
a declaration. A declaration alone never identifies a maker or submitter.

The action must independently identify the open tool. For a commit this
requires a writer receipt or an [observed Git commit](#trace-an-ordinary-git-commit).
A job needs a guarded submission with a matching resolution. Without the
complete chain the answer says “not on record”. The isolated fixtures can
only inspect their sandbox. They do not make commits or submit jobs.

In JSON, look for `basis` equal to `worker-checkpoint` in a commit's
`origins[].receipt.caller` or a job's `submissions[].caller`. The
`launch` is the ITL invocation. `attempt` names the worker delivery.
`turn`, `call` and `finish` name the imported root and tool pair.
`host_start`, `host_finish` and `receipt` identify the host observations.
`running` and `checkpoint` are the corresponding checkpoint digests.
The report includes no native tool ID, command, prompt or reply.

### See who reviewed a change

Run `itl why REV --collaboration` for the pair history of a commit. Omit `REV` for HEAD.
Use `itl why REV --json=v2` to save the same evidence with the rest of the private report.
To read the earlier answer after work continues, run `itl why FULL_ID --collaboration --as-of REPORT`.
Snapshots from before collaboration was recorded still replay as JSON.

To resume a review, save the first handoff privately. Name the current commit explicitly,
even if you are checking for later reports about the same commit.

```sh
itl why "$first" --json=v2 > "$report"
itl why "$current" --review-since "$report"
itl why "$current" --review-since "$report" --pin "$digest" --json
```

The optional pin is the original report's `digest`, kept separately. Both forms apply
the [replay checks](#pin-and-replay-a-commit-report) before comparing with a fresh read.
The short answer shows up to four IDs per category. In `itl-review-since/v1`, follow a
commit's `scope[].events` to the corresponding `reviews` in `before` or `current`.
The journal and event identify each report. Each side keeps its own assignments, ranges,
activity, advice decisions and gaps. The new event lists mean newly visible in the
selected reading. A different target may surface an older event.

`added` follows the saved commit to the current one. `joined` lists commits brought in
through other parents. Check each merge and resolution separately. `newly_covered`
and `newly_uncovered` compare the two selected scopes. Inspect all of `uncovered`
and check `unverified` where evidence is missing. A scope stops at its named commit,
even when a report covers later work. For a rewrite, sibling or unverified path
(`relation: reopen`), reopen the whole current change. Both coverage differences
are null. Review activity and advice alone establish neither approval nor inclusion.

Read **Contribution links** separately from **Maker**. Each link names a whole session
or one command (an invocation) in it. If someone withdraws the command link, the whole
session can still explain why the command appears in history. The session link alone
doesn't single out that step. Linking the command again creates a new ID.
`Position` is where the link was recorded in its journal. Use the full IDs in
`assertions` in the saved JSON for an exact reference. A snapshot that relied on a
withdrawn link stays [withheld](#pin-and-replay-a-commit-report) even after a new link.

The snapshot describes what the reader could check at that time. A current read can
have partial capture. A writer restart limits continuous history to the period since
the restart. The writer receipt gives its own reason for a missing caller, such as
excluded recording or an unconfirmed session. A recorded maker session alone leaves
the committing call unknown. A link, a prepared change or a review call
cannot supply that missing call. An incomplete link lookup leaves other evidence
visible, and even an empty result speaks only for the available records.
This view cannot certify which tests ran, approval or readiness to land.

A review line gives the reviewer, round, phase, recorded state, shared sequence, event and full `base..head`.
The base is excluded. An interior commit can be in a reviewed range without being the head.
A `reviewed` report records completion. The pair events carry no approval verdict. For the report itself,
follow the event ID in the shared journal. This reader never opens reports, releases advice or reads note text.

* `coverage.review` says `reviewed`, `in reviewed range`, `not on record`, `unverified` or `unavailable`.
  “Not on record” is limited to the pair events available here. The reader cannot account for a review
  communicated elsewhere. A missing shared journal or an unreadable source leaves a gap in the evidence.
* `reviews` records verified ranges and their relationship to this commit. Each row identifies the
  assignment, session, report digest, any matching worker handoffs, and the recorded call if available.
  Look up that session and call in `calls` for a pending start or a confirmed turn. A `working` status alone gives no coverage.
  `review_activity` preserves blocked and incomplete reports. `review_history` keeps separate ranges in the
  same round, including earlier objects after a line move. Identical patches never transfer a review.
* `changes` lists the commits added after a reviewed head, which are still `uncovered` and which later
  reports cover them. `followups` follows recorded descendants from an earlier commit. Parallel work
  on a sibling branch is separate. Before the next worker handoff, the reader looks back up to 128
  commits for a reviewed head, stopping at recorded writer baselines and landings. Either side of
  a merge can carry the earlier review. `merges` checks each intermediate merge, recorded resolution and the writer's generated
  merge independently. A reviewed incoming parent alone leaves the resolution open. A merge without
  a recorded resolution has an unknown resolution method.
* `advice` links the suggestion, delivery boundary, offer and decision by their IDs. The revision
  discussed can differ from the one a decision names. An unscoped decision describes the assignment.
  A held suggestion alone discloses nothing. `contributions` uses exact writer preparations to distinguish
  reviewer and worker changes. An accepted fix requires the worker to adopt the reviewer's own prepared revision.
  `corrections` links an adoption or adaptation to a later preparation by the recipient on the same ancestry.
  These are recorded decisions and preparations. Whether the edit satisfies the suggestion is a human judgment.

The reader uses existing [pair events](../../../factory/pairs.md#review-and-handoff), checks assignments and
report references, then verifies [local Git ranges](../adapters/README.md#local-history). It does not import
review verdicts from case reviews or infer coverage from commit messages, time, or workspace moves.
Look for a review gap when Git history is incomplete or a lookup exceeds its budget.

### Let a commit name its session

`itl why COMMIT` shows every [recorded conversation](#record-the-agents-in-a-project) whose ID is in the commit's message.
This can be the client's own ID or the one that `itl agents session` prints. It can stand anywhere, for example in a
last line like `Session: ID`. Other than a link, it is still there when a rebase gives the commit a new ID.
A merge also shows the sessions that the commits it brings in name.

When several journals recorded the same session, `itl` checks them together. For a commit that names the session
and has a verified writer call, it opens the journal that owns that call and counts through its exact start.
For a message brought in by a merge, the lookup uses the incoming commit's own call. The reader checks up
to 32 distinct origin commits in the pinned writer history. A call ID reused in a different checkout cannot
supply the turn. For agy, the last recorded turn start in the same launch and agent supplies the beginning.
Without a start, the session still has a recording time and the turn remains unknown.

Without that evidence, Git's commit second gives a timing hint. In each journal the first turn with a call running
in that second supplies a candidate and a count through the end of the second. Only one journal may supply a
candidate. An open call in another checkout or a turn interrupted during that same second leaves the choice
unresolved. A turn interrupted before the second began is no longer a candidate. Where the journal can be
identified, `itl` prints what opens it there.

This is what the author of the message says. `itl` reads it from Git each time and records nothing of it. A rebase also
changes the commit's time, so the turn can be missing then, or be a later one. With `--at` or `--offline` all of this is
left out, since a saved history does without Git.

### Find the sessions behind a change

After committing, try `itl why HEAD --changed` if you recorded outputs.
You can ask from a subdirectory, even after editing the files again.
ITL compares the committed bytes with each recorded output from a step
started on a direct parent of the commit. For a merge, the file must have
changed relative to that step's own starting commit. Several paths can
match one step. A match can be a copy or a file that predated the command.
Even a saved file name cannot identify the original directory or who wrote it.

The comparison shows matching paths from the repository root without storing
them. It skips steps covered by an assertion or withdrawal, ignores mode-only
changes and checks regular files up to 1 MiB each. A rename counts as a new
path. Keep the report private. If the change exceeds 16 parents, 2 MiB of
diff metadata, 4,096 distinct blobs or 32 MiB of content, choose one file
with `itl why HEAD --file expected.txt`. That lookup also works for unchanged
files. Give its exact path from the repository root.

The `itl show` links from suggested matches and single-step assertions open
just the relevant invocation. Only confirm the steps that contributed.
The printed link commands pin the full
commit ID, so they still refer to this commit after the branch advances.
You can also use `itl link --invocation ID HEAD` directly for any contributing step.

To confirm several steps at once, repeat `--invocation` before the commit.
For example, after committing `expected.txt` from the handoff above, review
both steps. If the example and the check both contributed, run

```sh
commit=$(git rev-parse HEAD)
itl link --invocation "$example" --invocation "$check" "$commit"
itl why "$commit"
```

One journal update records all new links, even across sessions. Each distinct
step gets one reply in the order you named it. Retrying against the same commit
returns the active assertion IDs. Correct a single link with `itl withdraw ASSERTION`.
Linking that step again creates a fresh assertion. You can select up to 4,095
distinct invocations. An unknown step or missing detail for any selected step
stops the entire request.

`itl log` lists each session once per commit, also those that the message names. `itl why HEAD` shows each
linked step once in start order, even if you linked both the step and its whole
session. Each assertion has its own ID. Withdrawing one leaves the other in
effect. Later uses of those steps stay in the session view.
The last line it prints opens the [reactions](#find-what-ran-automatically)
connected to all active links in one report.
Follow a handoff with the printed `itl show` command, check its evidence and link that step too if appropriate.
For a broader claim see [whole sessions](#connect-a-session-to-work).

### Check the tools behind a commit

Run `itl why HEAD --tools` to see recorded calls alongside each contributing
step. A process can exit successfully after a failed test. Look for the
tool's own status and follow its `itl events inspect` link. The heading
on each turn distinguishes observed stdout, a declared import and the
factory's client adapter. A step with no recorded turn still shows its
process outcome. A missing attachment can hide tool activity. The text
report flags the gap and omits the tool list in that case.

For a saved copy, run `itl why COMMIT --tools --at HEAD --offline DIRECTORY`
with the full commit ID and journal head. Each invocation appears once,
even when two active assertions cover it. Confirming an invocation links
the process. It leaves the significance of each call for you to judge.

### See how a commit came to land

If the repository has a [shared journal](../work/README.md), `itl why COMMIT` ends with what that says about the commit:
who asked for it, in which session, and what came of it. The commit that somebody prepared and the one that landed tell
the same story. `itl show SESSION` ends with what the agent asked for or decided there, the ten latest events or all with `--tools`.

The story starts at the events that name the commit under the key `commit`. It goes back to the requests behind them,
which are of a kind with the role `input`, and on to all that is based on these. It stays with one `item`, such as one landing.
Other events that name the commit are only counted. A reference to an event in another journal stays separate
even when a local event has the same ID.

If Git lacks the object, give the full commit ID. A live query can show a landing from the shared journal
even when this checkout never recorded the commit. It warns that local Git evidence is missing and never fetches.

A session and a command come with what opens them, at their first mention. For these links `itl` searches
this repository's registered journals and verified linked worktrees. Another checkout's history opens with `--offline`,
even after its removal if registered. A matching tool start still in another checkout's hook queue appears as pending.
The lookup never drains that queue. A repeated query after normal capture links to the recorded call. A journal with the agent's own hooks takes precedence over one that only recorded
its commands. Older records can name a session without its client. `itl show` labels these as possible matches
because two clients can use the same ID.
If no journal has the session, the agent was not recorded, or it is still in its first turn.

With `--at` or `--offline` this part is left out, since the shared journal has no state that goes with them.
If the shared journal cannot be read, the rest of the answer stays and one line says why.

### Read commit links in a program

Use `itl why HEAD --json` or [`Events.contributions()`](../python/events.md#follow-a-commit-to-automatic-work).
The private `itl-contributions/v1` report gives the full `commit` and the selected
journal `head`. In an empty history the head is null.

* `assertions` lists every recorded contribution for this commit with its ID,
  source, ITL session and scope. Only an `invocation` assertion names an individual
  step. A `session` assertion covers the session as it grows. A non-null
  `withdrawn_by` identifies the withdrawal. Relinking creates a new assertion.
* `invocations` lists the steps covered by any active assertion, once each in
  start order. It includes process outcomes, gaps, optional private labels,
  base commits and recorded fingerprints. The `context` and `files` arrays
  identify declared dependencies and matching file producers, including picks.
  A dependency alone creates no contribution.
* `named` lists the recorded sessions that the [message names](#let-a-commit-name-its-session), if there are any. Each has
  the `client`, the `commits` whose messages name it, and `recorded_since`. For the first of these commits, `turn` has
  when the turn began and its `tool_calls` until then, or null. `journal` is null if this checkout recorded the session.
  If several recordings are ambiguous or a journal path contains bytes outside UTF-8, the report omits `journal`
  and keeps the session. An ambiguous match supplies no turn.
* With `--tools --json`, each invocation also includes `turns` and
  `capture_failure` from the [tool report](#read-recorded-tools-in-a-program).
  This still includes private labels and file fingerprints. A missing
  application pack stops the combined JSON report. Omit `--tools` to
  check the commit links independently of application data.

* `shared` is there only if the repository has a shared journal, and not with `--at` or `--offline`. Its `events` are the
  story [above](#see-how-a-commit-came-to-land), as `itl work show` prints them. Each also has the `session` of its
  actor, or null. `more` counts the other events that name the commit. If the journal cannot be read, it has only an `error`.

Use a full commit ID with `--at HEAD` or `--offline DIRECTORY`. Keep the
result private. File suggestions remain a separate human check with `--changed` or `--file`.

### Reopen the same moment

Save the journal revision with the Git commit ID. For example, after linking
the fix, run the first two lines. You can run the rest after more work.

```sh
fix=$(git rev-parse HEAD)
revision=$(itl impact --head)
itl why "$fix" --at "$revision"
itl sessions --at "$revision"
itl show 1 --at "$revision"
```

Follow the printed commands to keep that revision across sessions, commit
links and application events. Session numbers, outcomes and assertions reflect
what was recorded then. A later withdrawal stays visible in the current view.
Omit `--at` to see corrections before relying on a historical link.

The journal revision must identify a complete recorded group. You can also pass
`--offline DIRECTORY` to read a snapshot containing that group. Historical
`why` takes a full Git commit ID. File matching and branch names need the live
Git checkout. Selecting an earlier moment never rewinds files or runs a command.

## Record tools while a command runs

Use `itl run --tools FORMAT -- PROGRAM ...` to follow one JSON stream from
a command you trust. The child sees a pipe for stdout. ITL forwards those
bytes to your terminal or the next program as they arrive. **That output
can contain private text.** The recorder reads it in memory and saves only
a digest, positions, tool categories, links, reported outcomes and
[OpenCode and Pi token counts](#read-saved-opencode-and-pi-streams). Plain
`itl run` leaves stdout alone.

Try a fixture in an ordinary Git checkout. It needs no agent or network.

```sh
itl run --tools codex --label "check rounding" -- cat <<'END'
{"type":"turn.started"}
{"type":"item.started","item":{"type":"command_execution","id":"check"}}
{"type":"item.completed","item":{"type":"command_execution","id":"check","status":"failed","exit_code":1}}
{"type":"turn.completed"}
END
itl show
```

Look for **observed stdout**. The process exited successfully, the turn
reported completion and the command inside it failed. Open the finish
with the printed `inspect` command to follow it to the start. The caller
chose the format. Even `cat` can print these records, so they cannot identify
a provider account, a conversation or a contribution to a commit.
To use this failure in your own workflow, [build a review checklist](../python/events.md#build-a-check-from-one-recorded-turn)
with the Python client.

For a real client, choose **one** of these commands. Each contacts your
configured provider with the client's usual permissions. Use the provider's
JSON mode. Keep interactive sessions on plain `itl run`.

```sh
itl run --tools codex -- codex exec --json "Review the rounding example"
itl run --tools claude -- claude -p "Review the rounding example" --output-format stream-json --verbose
itl run --tools agy -- agy -p "Review the rounding example" --output-format stream-json
```

The start must be durable before launch. At process exit, the process outcome
and the recorded turns appear together. Combine `--tools` with `--events` to let a
cooperating program record its own work during the turn. A later import of
the identical stream adds nothing. A conflicting edition is refused.

The relay accepts up to 32 MiB and 4,092 tool observations per invocation.
Each line including its line ending can take up to 2 MiB, or 8 MiB for
Pi's JSON-mode `agent_end` only. A malformed or oversized stream still passes through to
stdout. Use a consumer that drains it and keep background processes from
inheriting the pipe. An open writer after the child exits, an interrupted
relay or an invalid stream can leave **tool capture unavailable**. Check
stderr for the reason. The wrapper keeps the child's exit or signal and
any successful output fingerprint. If you have a separate authorized
recording, import it against the same invocation. It appears as a declared
import and the earlier failure remains visible. Importing a recording never launches the agent.

## Read saved OpenCode and Pi streams

Use the invocation ID from the original recording. These commands need
only the saved JSON lines and a local ITL history.

```sh
itl events import-opencode INVOCATION < authorized-opencode.jsonl
itl events import-pi INVOCATION < authorized-pi.jsonl
itl show INVOCATION --tools --json
```

Each invocation admits one format and one immutable byte stream. Repeating
the import matches the first recording, even after restart. A changed byte
or a conflicting format refuses the import. For a saved stream relayed
through `itl run --tools opencode -- cat FILE` or `--tools pi`, the original
stdout observation keeps its basis. The relay passes through private text.
Use import when only metadata should reach the terminal. Neither path
installs a recorder or enables live dispatch.

For [verified offline worker checkpoints](../../../build/orchestration/clients/README.md#import-worker-history-into-itl),
use `--checkpoints` after the invocation ID and supply the output of
`agent_client.py transcript --stream`. This mode checks the client,
payload digest, turn count and tool pairs before appending. One recording
can include several prompts and manual compactions. A failed or cancelled
turn can precede another prompt. Unfinished calls stay in the original
turn. A running turn must be last. Each worker turn belongs
to one invocation. A second one that contains it is refused.
To [trace an action](#trace-an-opencode-or-pi-action), export just the
last prompt of a verified worker attempt and keep its host observations.

* OpenCode 2.6.7 `run --format json` emits the tool at completion. A
  `tool_use` gives a finish without a recorded start. A nonzero shell exit
  is a tool failure. An error event can fail or cancel the turn. A final
  model step by itself leaves the turn outcome unknown. The recorded process
  exit remains separate. Only step counters are present. Automatic summaries,
  titles and child work can make the session total larger.
* Pi 1.11 `--mode json` starts with one v3 session header. Each settlement
  ends a logical prompt. Model turns and automatic retries stay together.
  A final assistant error still counts as failure when the agent settles.
  A compaction before a prompt counts toward that prompt. A missing
  settlement leaves the outcome unknown. The `agent_end` line repeats
  the messages, so both import and relay allow it up to 8 MiB. The
  2 MiB limit still applies to other lines and worker checkpoints.
  RPC and saved session trees have different boundaries and are refused here.

The existing stream limits apply. Native IDs, arguments, outputs, diagnostic
text and reasoning stay out of the event log. Lookup is by ITL session or
invocation. The association is declared and supplies no commit attribution.
Use `show --tools` for token counts or add `--json` for known subtotals and
client-reported amounts. Output includes reasoning, cache reads and writes
are separate from fresh input, and missing counts stay unknown. OpenCode
does not distinguish billed amounts from estimates. Pi can identify a
provider amount explicitly.

## Follow the tools in a Codex turn

To add an existing recording to a step, supply one authorized `codex exec --json` stream on standard input. The importer reads
the entire stream, including any private text, in memory. It keeps a digest of
the exact bytes, line positions, the reported turn outcome, tool categories,
recognized statuses and integer exit codes. It drops thread and item IDs,
commands, arguments, file paths, messages and output. Keep the snapshot private.

Try this simulation in Bash in an existing checkout. The command prints a
fixture in the same format and needs no agent.

```sh
set -o pipefail
step=$(itl id)
itl run --once "$step" --label "check rounding" -- cat <<'END' | itl events import-codex "$step"
{"type":"turn.started"}
{"type":"item.started","item":{"type":"command_execution","id":"check"}}
{"type":"item.completed","item":{"type":"command_execution","id":"check","status":"failed","exit_code":1}}
{"type":"turn.completed"}
END
itl show "$step"
```

The wrapper saw `cat` exit successfully. The supplied turn reported a failed
command and a completed turn. Open the finish with the printed `inspect` command
to find the corresponding start. A missing or ambiguous tool ID leaves separate
entries. `itl show` previews three entries per turn. Use `itl show --tools` for
all of them or `itl show SESSION --tools --offline COPY` on a saved history.

The pipe consumes the JSON output. To keep it available to your own consumer,
use [`itl run --tools codex`](#record-tools-while-a-command-runs).

For a previously recorded invocation, use
`itl events import-codex INVOCATION < authorized-turn.jsonl`.
The association is your declaration. It cannot establish a provider binding,
model use or contribution to a commit. The client categories shown by the
wrapper still come from executable names. The [factory adapters](../../../llm-dlc/factory-events.md#follow-a-client-turn)
show Codex and Antigravity CLI (agy) turns separately and need no import.
For these turns, follow the result link to inspect the client outcome alongside
the child exit. An agy command reports its tool status only.
If the adapter loses track of the conversation, the turn shows where
observation stopped. Inspect the linked interruption to distinguish this
from a client result. The wrapper's exit still describes the process.

Supply one finished recording per invocation. A well-formed stream with a
`turn.started` and no terminal record shows an unknown outcome. A second import
requires the same bytes, including line endings. The importer rejects malformed
JSON, multiple turns, streams above 32 MiB, lines above 2 MiB or more than
4,094 tool observations before writing anything. A start and a finish count
as two observations. Import never runs a handler.

## Follow the tools in a Claude Code turn

For Claude Code, pipe one authorized `claude -p ... --output-format stream-json --verbose`
recording into `itl events import-claude INVOCATION`. This reads the whole stream,
including private content, in memory. The pipe consumes the client's output.
Try the following Bash example in a repository with a commit. It uses a fixture
and needs no agent.

```sh
set -o pipefail
step=$(itl id)
itl run --once "$step" --label "check the fix" -- cat <<'END' | itl events import-claude "$step"
{"type":"system","subtype":"init","session_id":"local-example"}
{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Read","id":"a"},{"type":"tool_use","name":"Bash","id":"b"}]}}
{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"b","is_error":true},{"type":"tool_result","tool_use_id":"a","is_error":false}]}}
{"type":"result","session_id":"local-example","subtype":"success"}
END
itl show "$step" --tools
```

The command failed and the read succeeded. Both results point back to the
correct call even though they arrived in reverse order. Inspect a result
to see its original line and content block, both numbered from one.
The turn and the wrapper each succeeded independently.

For an existing recording, use `itl events import-claude INVOCATION < authorized-turn.jsonl`.
A top-level `system` init with a session ID begins the first turn. Hooks and
rate-limit notices can precede it. Claude can emit a result, receive a
background task notification and start another turn within the same process.
The next init must name the same session and follow a notification for a
task started on this stream. Concatenating independent recordings is invalid.
The limit is 4,096 turns and 4,096 outstanding tasks per stream. The byte,
line and tool limits apply across all turns.

The importer ignores subagent rows marked with `parent_tool_use_id`. It
pairs top-level tool calls by unambiguous ID within each turn. A tool result
without `is_error` shows a finish with no verdict. A background dispatch
result covers only the request to start the work. A missing final result
leaves the last turn's outcome unknown. The stream reports failure if any
turn failed, success if all completed and an unknown outcome otherwise.

The snapshot keeps tool categories, positions, links, reported statuses and
the stream digest. It drops provider IDs, custom tool names, arguments,
messages and output. No command exit code is inferred. Keep the snapshot
private. The same bounds and one declared edition per invocation apply to
all three formats. This import leaves the factory's Claude launch path unchanged.

## Follow the tools in an agy turn

For Antigravity CLI, use `itl events import-agy INVOCATION`. It reads
one authorized print-mode stream (`agy -p ... --output-format stream-json`).
The importer reads the full stream in memory, including any private text.
Use a trusted source. This Bash example uses a fixture and needs no provider.

```sh
set -o pipefail
step=$(itl id)
itl run --once "$step" --label "review the example" -- cat <<'END' | itl events import-agy "$step"
{"event":"init","conversation_id":"local-example"}
{"event":"step_update","step_update":{"step_type":"tool","step_index":0,"tool_name":"run_command","state":"ACTIVE"}}
{"event":"step_update","step_update":{"step_type":"tool","step_index":0,"tool_name":"run_command","state":"ERROR"}}
{"event":"result","result":{"conversation_id":"local-example","status":"SUCCESS"}}
END
itl show "$step" --tools
```

Here the provider reported a completed turn and a failed tool. A terminal
step alone has no recorded start. The importer pairs command, file read and
file change steps by the original operation and integer step index. It keeps
the category, line, status and links. It drops conversation and step IDs,
paths, arguments, output and messages. To agy a shell command that ran is done,
even if it failed. So its status comes from what agy says above the output, such as
`Command exited with code 1.` Without such a sentence it reads `finished, result not reported`.

An `itl` from before 2026-12-23 recorded such a failed command as completed. Its
records stay as they are, and importing the same stream again can be refused as a conflict.

For a saved stream, use `itl events import-agy INVOCATION < authorized-turn.jsonl`.
Start with `init` or the first `step_update`. If the init is absent or lacks
an ID, the stream must end with a `result` whose nested `conversation_id`
agrees with every earlier ID. A named init also allows a clean prefix
without a result. Its outcome is unknown. After a named init, the reader
skips tool updates that name another conversation, even if they use the
same step index. `itl show` reports how many updates it skipped. Other ID
conflicts stop the import. Keep the original bytes for retries, including
skipped lines. The same size limits and single edition rule apply
across providers. The declaration cannot prove who ran a command or which
conversation the client resumed. Use the [factory observer](../../../llm-dlc/factory-events.md#follow-a-client-turn)
for a confirmed binding and the adapter's own verdict.

## Record a domain event

Use [application events](../python/events.md) to record a batch from a program or subscribe a local handler.
With `itl run --events -- PROGRAM`, a cooperating child can refer to the invocation directly.
The [Python client](../python/events.md#connect-a-command-to-its-session) returned by
`Events.launched()` checks the start revision on each write. Even if two worktrees
used the same `--once` ID, only the launching history contains that start.
Pass the original worktree as `root=` if the command changes directories.
Open `itl show` and follow the printed `itl events --from ID` command to see its recorded results.
Use an event ID in the same command to trace its inputs and see which other events used it.
An application can cite a whole session by ID when it cannot identify a particular turn.
If a [recorded agent](#what-an-agent-runs) runs the program, `itl` notes the session without that.
Look for those references under the session heading. Each invocation lists only its own
references. Two events that just share an input remain separate.

To follow a whole session or a change across sessions, try these commands.

```sh
itl events --session 1
itl events --commit HEAD --kind ToolFinished
```

The first follows the latest session in `itl sessions`, including its steps
and picks they won. Use a session ID to keep following the same session
as the list changes. The second finds tool results reached from active
links on the commit. A single-step link leaves later steps in that session
out. A whole-session link includes them. Both include events citing the
assertion itself. Use a full commit ID with `--offline` or `--at`.

Both commands follow recorded references forward. A shared result appears
once and keeps all its input IDs. Open it with `itl events --from ID` to
see the other inputs. A trace can include later checks of an earlier
change. Use `itl why` to see exactly which work someone linked to the commit.

To find only completed handlers along that route, run
`itl events --from ID --source-prefix reaction/ --kind Completed`.
ITL follows links through the requests even though the list hides them.
Use `--source reaction/count` for one exact source. Repeat a source flag
to include more sources and repeat `--kind` to include more kinds.
An event must match both the source selection and the kind selection
when you supply both. Omit all three scope options to search across the journal.
Add `--json` for the full matching events, including their private data.

For an application that must run even if its journal stays busy, use
`itl run --events-if-available -- PROGRAM`. A successful start supplies the
same environment as `--events`. The child receives `ITL_EVENT_SESSION` for the
owning session and a distinct `ITL_EVENT_INVOCATION` per launch. To continue
that session, pass its ID explicitly to `--session` on a subsequent run.
If the start cannot be confirmed, ITL warns
on stderr, removes all `ITL_EVENT_*` variables from the child's environment
and runs the command directly. In that case even `--tools` leaves stdout
alone. A cooperating child can check for `ITL_EVENT_INVOCATION` before
calling `Events.launched()`. An interrupted write may leave an unconfirmed
start. Never retry an external action just because its history is incomplete.

This choice applies before dispatch. ITL never retries a program that exits
with an error. Use ordinary `--events` when the program needs a durable
start. The optional mode cannot be combined with `--events`, `--once`,
`--request` or `--context-from`.

An event can also cite an `itl pick` decision. `itl events inspect EVENT_ID` shows the
invocation selected at that decision and a link to its session. That session shows
the event under **application references to the pick**. Use `itl events --from PICK_ID`
to follow those references. The invocation's own trace still covers its direct uses.
A pick with no winner shows **no selection** and assigns the event to no session.

For a check on a particular contribution, put the assertion ID from
[`itl why HEAD --json`](#read-commit-links-in-a-program) in the event's inputs.
`itl events inspect EVENT_ID` links that citation back to the commit.
Follow the link to check whether the assertion still stands. Withdrawing it
keeps the original event and its references. `itl events --from ASSERTION`
still shows the work that cited it.

`itl show` also gives direct links to the first three events referencing the session
and the first three referencing each invocation. Payloads can contain private data.
To see a result such as a word count, copy its event ID from `itl events --from ID`
and run `itl events inspect EVENT_ID`. It shows the data, the source's time when supplied,
the recording time and links to direct inputs. Add `--json` to return exactly one event
object. With `--offline DIRECTORY` the links stay in that snapshot. Inspection checks
the journal and the pack containing this event. `itl events lookup` and `itl events changes`
check [only what they read](../local/README.md#what-a-write-checks). Use `itl replay` to check every payload.

`itl events append` exits 5 for a [conflicting occurrence](../python/events.md#check-a-conflicting-import).
It writes no events from that group and ends its diagnostic on stderr with
one conflicting ID. Check the incoming group as well as the journal. Two
entries in the same group can disagree before either reaches storage.

For several known IDs, pipe a JSON array into `itl events lookup`.
In Python, use [`history.lookup(ids)` or `history.reaction(trigger, name)`](../python/events.md#check-a-reaction-without-running-it)
to check the recorded results in one read. These commands also work offline.
Use [`--at HEAD`](#reopen-the-same-moment) on `events`, `events --from ID`,
`events inspect ID` or `events lookup` to stop at a saved journal revision.

### Follow mixed event inputs

Run `itl events inputs EVENT_ID` to get the direct references as JSON.
Use this when the same event cites both a command and application data.
The private `itl-inputs/v1` report gives the selected journal `head`, the
`event` ID and its `inputs` in declaration order, including repeats.
Each entry gives an `id` and a `type`.

| Type | How to follow it |
|---|---|
| `event` | Pass its ID to `events inspect` or group these IDs for `events lookup`. |
| `invocation` | Use `show ID` for the step or open its `session`. |
| `session` | Use `show ID`. The reference covers no particular step. |
| `pick` | Open the selected `invocation` or its `session`. Both are null without a winner. |
| `assertion` | Check `scope` and open `why` on the full `commit` to see any withdrawal. |
| `observation` | Keep the original ID. No more specific link is available. |

Use `--at HEAD` and `--offline DIRECTORY` on each hop into a saved history.
The reader opens the requested event's pack and any cited session details.
It identifies other application events by their journal records. Opening
those events checks their own packs. [Python example](../python/events.md#follow-mixed-event-inputs)

### Find what ran automatically

`itl show` previews three recorded reactions. Follow **See all reactions**
to stay within that session or invocation. You can also choose the scope directly.

| Command | Which reactions appear |
|---|---|
| `itl events reactions --commit HEAD` | Those reached through active assertions on this commit and the work they cover |
| `itl events reactions --session NUMBER_OR_ID` | Those reached through the session ID, its invocations and the picks they won |
| `itl events reactions --from ID` | Those reached through one ID, such as an invocation, pick or application event. A session ID here selects only references to the session itself. |
| `itl events reactions` | All recorded requests in this worktree |

Each selection follows application inputs forward. A shared result can
appear in several sessions. Each request appears once in a given list.

With `--commit REV`, a step link selects the assertion and that invocation.
It leaves out the rest of the session and any later picks. A whole-session
link selects the assertion and everything `--session` would include.
The report follows references even if the work ran before the link was
recorded. It makes no claim that the commit triggered that work.
With no active links the command reports an error. With a linked step
and no recorded reactions it returns an empty list. Use a full commit ID
with `--at` or `--offline`.

Follow the printed commands to open the trigger, request or outcome.
Use `--at HEAD` or `--offline DIRECTORY` to stay at a saved point.
`--json` returns the trigger ID, triggering kind, handler name, request ID,
status and optional outcome ID in request order. Only valid v1 requests
appear. A status of `Unknown` means the request has no recorded outcome.
`Invalid` means another record occupies its expected slot. `Completed` and
`Failed` report what the application recorded. Verify external effects
with the destination. No handler runs during inspection.

### Read a saved history

To [resume a projection](../python/events.md#resume-a-projection), start with
`itl events changes`. Save the returned `through` revision with your view.
Use `itl events changes --after REVISION` to read the next complete groups.
Add `--stream` to read all remaining pages, one JSON object per line.
The command pins the same `head` on every page.
Use `--groups 1` for one append at a time, including groups with no application events.
Check for a successful exit and a final `through` equal to `head`.

For just the document events and the word count handler, try
`itl events changes --stream --source docs --source reaction/word-count`.
Use `--source-prefix reaction/` to include every handler. Repeat either
flag to include additional sources. Matching is literal and case sensitive.
As with `itl events`, add `--kind Completed --kind Failed` for just those outcomes.
The CLI checks every application payload in the selected groups and
returns matching events once, with their original offsets and input IDs.
An empty page still carries a cursor. Keep the filters with your saved view.

After `itl snapshot DIRECTORY`, try `itl sessions --offline COPY` with the printed snapshot path.
The suggested `show`, `events` and `why` commands carry that path through each step.
Use the same working directory for a relative path. Offline `why` takes a full commit ID.
These views work outside Git and never launch a handler. A slow pager can stay open
while another program records new events.

## Ask a project question

In a repository already using ITL, run `itl questions list` from any subdirectory.
The text listing gives paths you can open from there, starting with the worktree guide.
Catalog JSON keeps project paths relative to the Git root.
For a first answer, [check a reviewer’s recommendation](../../../.itl/README.md#ask-a-question-about-this-checkout).
To contribute a question, [try a draft against the same examples](#keep-examples-that-can-fail).

The following examples work in this [checkout](../../../.itl/README.md) after installation.
These commands use Git and Python 3.11+ on PATH. The binary supplies its own matching Python modules.
No provider account, checkout imports, installed Python packages or running factory are needed.

```sh
itl questions list --json
itl questions list --project java
itl questions inspect
itl ask global/overview --all
itl ask global/trace --project java --id 0-1-status --against 0-1-selected
itl ask java/settled --case 3-2-ask
itl ask java/review --measure seen
itl ask pelican/review --measure manuscript --json
```

Both review questions are qualified by project.
A global question requires an explicit target. Use [your own runs](#ask-about-your-own-runs) with `--local`. Shared overview, frequency and support questions accept `--all`.
That returns an independent result per project in ID order. A failed input leaves successful answers visible and exits 1.
Use `--json` for the definition path and SHA-256, implementation digests, target, evidence source and pin,
resolved arguments and origins, result digest, gaps and example IDs.
The text view of references shows the total, then up to six referring
records and four links per record. Use `--json` for every occurrence.
For a support question, use `--case ID` to see all visible inputs to one
case when the overview shows a sample. Saving keeps the complete answer.
A trace follows recorded dependencies and keeps repeated direct links in their original order.
An additional input to a prepared prompt is evidence of preparation alone.

### Find or check an earlier answer

To [find a saved answer or draft](#return-to-private-work), run `itl questions private`.
Use `itl questions verify NAME --export FILE` to [prepare an answer for review](#prepare-an-answer-for-review).
Received an answer? Try `itl questions verify --file ANSWER --pin SHA256 --inventory FILE --case ID`
for [one cited case](#inspect-one-case-in-a-saved-answer), or replace `--case ID` with `--show` for examples.
To [find cases by result or reason](#find-cases-by-result-or-reason), use `--roster`.
To [try a different rule](#challenge-a-single-answer), use the same files and pin with `questions challenge`.

### Register a second inventory

To register another inventory alongside a project’s default, use a table such as
`[projects.java.inputs.receipts]` with its own `fixture` and `sha256`.
Select it with `itl ask global/overview --project java --input receipts` or trace a record with
`itl ask global/trace --project java --input receipts --id ID`.
For a private input omit `fixture` and run `itl questions bind java FILE --input receipts`.
Every name has a separate binding and pin. Missing inputs never fall back to another inventory.
Earlier saved answers use the default.

### Start with an inventory

Have a prior answer? [Explore the original input](#explore-the-input-behind-an-answer)
even if the project has moved on.

Even with an empty catalog, you can build the first question privately.
In this checkout, try comparing the prop returned by each simulated worker
with the prop in a supplied peer draft.

```sh
itl questions fields --project pelican --input dialogue
itl questions fields --project pelican --input dialogue \
  --template attempt prop --matches included 'draft supplied' prop \
  --where supplied true --group-by action --draft handoffs trial
itl ask pelican/handoffs --draft trial --save baseline
itl ask pelican/handoffs --draft trial --case 5/2
itl questions diff pelican/handoffs trial
```

At `5/2`, a revision returns the same prop as the supplied draft at
`4/4`. [Challenge this reading](../../../.itl/README.md#did-a-revision-keep-the-supplied-prop)
by comparing against the worker's own prior draft instead.

* **Explore.** Use the `input` name from `questions list`. A project's
  `default` needs no flag. Its `source_id` identifies the source within that
  binding. For a journal, use `itl questions fields --local`, optionally with
  `--at HEAD`. This explicitly reads one checked inventory. Listing alone
  reads no inventory. Names and link labels can themselves be private.
* **Count.** Each kind lists non-null values and recorded gaps (including
  nulls) per field. Records mentioning neither are absent from both numbers.
  These are raw counts before filters and preview checks. To count one
  result per observation, add `--template KIND FIELD --expect JSON`.
  For example, use `--expect '"passed"'` for a string. Repeat the option to
  accept several values. Repeat `--where FIELD JSON` for exact filters and
  `--group-by FIELD` for a breakdown. Each grouping field enters the saved
  context. Review which values the answer can disclose.
* **Compare.** For two fields on the same observation, use
  [`--same-as FIELD`](#compare-two-fields-on-one-record). For a field
  on an earlier observation, choose a listed `--matches` line.
  In the example `attempt` is the current record kind, `included` the link
  relation and `draft supplied` its exact label. The two occurrences of
  `prop` select the current and earlier fields respectively. Expect equality
  by default. Add `--expect false` to flag matches instead.
* **Keep.** A template prints JSON unless you add `--draft NAME TRIAL`.
  That writes a new private declaration and prints its path and suggested
  commands. Choose a **new** question name. With `--project pelican`,
  write `--draft handoffs trial` to propose `pelican/handoffs`.
  With `--local` the proposed name is `global/NAME`. Only an
  [earlier answer](#explore-the-input-behind-an-answer) needs a
  qualified destination such as `--draft pelican/handoffs trial`.
  Edit the file and run the printed ask again with a fresh save name.
  Review the assumptions, any sensitive details, the examples and the
  proposed patch. Only an adopted file appears in the catalog.
  To edit an existing question, use [copy](#keep-an-experiment-private).

The comparison records values at this inventory cutoff. It cannot establish
what a worker knew then. Use `global/picks` to check the candidates visible
at a local selection. A new declaration using these options needs a reader
that supports them. Earlier readers can report an unsupported declaration.

### Compare two fields on one record

In the [Roundtable example](../../../.itl/examples/roundtable/README.md)
each reading has two supervisor ratings. Use the observation ID to
count each rewrite once, then inspect one disagreement.

```sh
itl questions fields --project desk --template reading verdict --same-as second \
  --group-by arm --draft disagreement trial
itl ask desk/disagreement --draft trial --save first
itl questions where reading/pitch-156-repeat --answer first
```

Both fields must be present. The draft expects exact equality and
flags a difference. Add `--expect false` to flag agreement instead.
Each unresolved case counts once even if both fields are missing.
The summary lists reasons with example IDs. In JSON, each record
keeps the available `values` and any `gaps` by field. Check that both
fields can be disclosed before sharing an answer or proposing checks.

Use `--by` for a stable case key if record IDs change between inputs.
Keep both outcome fields out of the key and `--where`. To see what
changes when one field is replaced, try [three clocks on the same
jobs](../../../.itl/examples/clocks/README.md#does-the-choice-of-clock-matter).

### Explore the input behind an answer

Know the case ID? [Inspect one case](#inspect-one-case-in-a-saved-answer)
with `itl questions verify NAME --case ID`. Otherwise run
`itl questions verify NAME --show` and pick a record ID. Use
`itl questions fields --answer NAME --id RECORD` for its values, gaps
and direct sources. A derived result may cite a calculation. Follow a
link by repeating the command with the linked ID. Each link keeps its
original position. A recorded source can still be inaccurate.

For a received answer, supply an independent pin and the permitted
inventory. These read-only commands also work outside Git. In the
[word test example](../../../.itl/examples/editions/README.md), try

```sh
itl questions fields --file prior.json --pin "$expected" --inventory edition.jsonl \
  --id edition/pitch-029-Luna-named
itl questions fields --file prior.json --pin "$expected" --inventory edition.jsonl \
  --values edition review --where initial true
```

Omit the last option and its arguments to list fields, or use
`--template` to print a new question. In an initialized worktree,
**use a qualified destination with either answer option**. For example,
add `--template edition review --where initial true --expect '"accept"' --group-by model --draft global/returns trial`.
Choose `global` or the original registered project. Journals use `global`.
Use [challenge](#challenge-a-single-answer) with `--draft global/returns trial`
to test a compatible operation and case key. To change either, [ask a
separate question](#ask-another-question-on-the-same-input). No declaration
or binding is installed.

Each call replays the original calculation first. A named answer uses
the pinned project input or retained journal projection unless you supply
`--inventory FILE`. Add `--pin SHA256` to check the answer bytes too.
Discovery covers the **whole input before question filters**, including
observations outside the earlier roster. Current catalog notes are omitted.
Values and IDs can be private. The [Python operations](../python/inference.md#keep-distinct-readers-on-the-same-case)
work on an already checked ledger.

To look up a field or group name, run `itl questions inspect --project PROJECT`
in the project checkout. This lists the current manifest's descriptions
by input even when a source is unbound. Compare the configured inventory
pin with the one printed by `questions fields --answer NAME`. A match
identifies the intended inventory. Someone could have edited the notes
since the answer was saved. Check the question's own assumptions before
applying the description. See [three ways to count jobs](../../../.itl/examples/batches/retries.md#which-jobs-count-as-the-same-work).

For an answer with withdrawals, only support plans are available.
Run `itl questions fields --answer NAME --support GROUP` to see
visible values, gaps and a separate count of withheld IDs. A sweep
uses its starting view. The draft itself carries no withdrawals.
Use `challenge` to retain them. Only [recovery](#which-records-would-restore-a-conclusion)
should be used to test the contents of withheld evidence.

### Ask another question on the same input

Start with one prepared request. Did other readers change what they
reported about a violation? In this checkout, try

```sh
itl ask global/trace --project java --id 0-1-status --against 0-1-selected --save request
itl ask java/review --answer request --measure seen --case 1-3-ask --save reports
itl ask global/references --answer reports --id status/diagnostic-54
```

The trace shows an extra link to `status/diagnostic-54`. The second
command uses the **whole inventory** behind that trace. Of 36 lookups,
one reported violation changes between selected and status, 21 agree and
14 cannot be compared. The change belongs to a different lookup.
The third command shows where the diagnostic was referenced.

In an initialized worktree use a maintained question or add `--draft TRIAL`.
For a received answer, replace `--answer request` with
`--file ANSWER --pin SHA256 --inventory FILE`. See the
[character reference example](../../../.itl/examples/entities/README.md)
for a draft that starts from an overview in an unbound project.

* The earlier answer must replay first. It supplies the project, input
  and cutoff. Use a shared question or one from that project. A journal
  requires a shared question on the default input. Omit `--project`,
  `--input`, `--local`, `--at` and `--all`.
* The question you name now supplies its own roster, filters and
  settings, with the usual defaults and overrides. A saved withdrawal
  stays fixed and restricts the new question to support rules. Start
  from an intact answer to choose another withdrawal. A sweep supplies
  its starting view. Add `--withdraw-each` to run another sweep.
* The two answers can address different units. No comparison is implied.
  Use `questions compare` on compatible studies. The earlier packet's
  digest records how the new answer selected its input. Replay of the new
  answer needs only its own packet and matching inventory. When supplying
  a file, keep it for `itl questions verify NEW --inventory FILE`. ITL
  neither imports the file nor changes any binding.

### Start with a plan

When `questions fields` lists support groups, the project has already
named the evidence to consider for each case. Try requiring unanimity
for the critic to win. Keep the same ballot line hidden from both readings.

```sh
itl questions fields --project pelican --input votes
itl questions fields --project pelican --input votes --support votes
itl questions fields --project pelican --input votes --support votes \
  --threshold 3 KEEP TAKE --outcomes critic defender --draft unanimous trial
itl ask pelican/winner --without 1326 --save majority
itl ask pelican/unanimous --draft trial --without 1326 --save strict
itl questions compare majority strict --case story-0423/repeat
itl questions compare majority strict
```

The visible TAKE at 1564 rules out three KEEP votes. The alternative
therefore gives the opening to the defender. The ordinary two-vote
rule still needs the missing vote. Across the roster the alternative
settles that opening and changes 47 other winners. This is a proposed
rule on fixed evidence. It has no effect on the historical winners.

| Add to `--support GROUP` | What the draft asks per case |
| --- | --- |
| `--complete` | Does each required ID have a value? A recorded failure counts as evidence. |
| `--agreement N` | Are there at least N distinct named origins and no conflicting value, even from an unnamed origin? |
| `--threshold N YES NO` | Do at least N records say YES? Both choices are literal strings. A gap or other value could mean either choice. |

With a threshold, `--outcomes` names the two conclusions in order.
The defaults are `met` and `below`. Use the same labels on both sides
when they mean the same thing. Comparisons show the test result and
the outcome label separately. An empty plan stays incomplete
unless the projector explicitly excludes it.

Omit the rule to inspect a group before drafting. This can show private
values, IDs and a gap citation. One ID used in four cases contributes
four slots and one value to this preview. Use `--json` for every value.
A missing group on any case prevents an answer. Check the projector.
Use [group notes](../python/support.md#inspect-a-plan) to describe the plan.

Without `--draft` a rule prints just its declaration to standard output.
With a draft, use [`itl questions challenge NAME --draft SCOPE/NAME TRIAL`](#challenge-a-single-answer)
to hold a saved answer's evidence fixed. Add `--save NEW` to keep the alternative.
Review the assumptions and add a success and an abstention to `examples`
before sharing. Try [two groups on a new project](../../../.itl/examples/requests/README.md).

### Why is this still unresolved?

Does a second reading contradict a model's own first reading?
Use the twenty-pitch sample. Hide the two duplicate readings at
pitch 5, then put them back by asking again without the withdrawal.

```sh
itl ask pelican/condition --without pitch-005/Haiku.duplicate \
  --without pitch-005/Luna.duplicate --save fewer
itl ask pelican/condition --save all
itl questions compare fewer all
itl questions compare fewer all --case pitch-005
```

All twenty states and values match. The models already disagreed on
pitch 5. Haiku recorded X and Luna Y. The second readings are both Y.
Now Haiku also disagrees with itself. The disagreement between models
still matters. The two pairs of record IDs show why.

Look under **Still unresolved** or **Still incomplete** for changed
reasons and changed gaps. Those counts can overlap. On two agreement
questions, the comparison also lists changes in the kinds of conflicts
among unresolved cases. Follow a suggested `--case` to the visible
records. A contradiction can matter even if a source is unidentified.
[Try all 950 pitches](../../../.itl/projects/pelican/jury.md#why-did-the-reading-stay-unresolved)
or [use Python](../python/support.md#explain-persistent-uncertainty)
to inspect all the case IDs.

### Did the result change or just its name?

Suppose an editor sends a proposal with the default labels `met` and
`below`. The recorded rule calls the winners `critic` and `defender`.
The editor also hid a vote. Reproduce the comparison in a fresh copy.

```sh
itl ask pelican/winner --save published
itl questions fields --project pelican --input votes --support votes \
  --threshold 3 KEEP TAKE --draft unanimity all
itl ask pelican/unanimity --draft all --without 1326 --save proposal
itl questions compare published proposal
itl questions compare published proposal --cross
itl questions compare published proposal --cross --case story-0423/repeat
```

All 162 saved values differ. On the intact evidence, only 47 openings
meet one minimum and miss the other. The remaining 115 have different
labels for the same test result. Check `story-0021/repeat`. Lines 1188
and 1495 say KEEP and 1187 says TAKE. Two votes suffice only on the left.

With 1326 hidden, the same 47 switch among 161 openings settled under
both rules. At `story-0423/repeat`, the possible KEEP count runs from one
to two. It can reach the left minimum, but never the right. Both saved
answers fell below their own minima. Crossing them exposes the uncertainty
of applying the original rule to the editor's evidence.

The [threshold comparison](../python/support.md#compare-threshold-results)
requires identical choices in the same order. Each side uses its own
group and minimum. Check the assumptions before interpreting a test as
a decision. A label can also stay the same while the test flips.

### Did repeated observations agree?

Use `--repeats` when a case can have any number of records and you want
to find disagreements. In this checkout, try two measures on the same
prepared requests. The case key includes the model and input digest.

```sh
itl questions fields --project java --template attempt parent \
  --where stage '"decide"' --by model --by prepared --repeats --draft advice trial
itl questions fields --project java --template attempt seen \
  --where stage '"decide"' --by model --by prepared --repeats --draft violations trial
itl ask java/advice --draft trial --save advice
itl ask java/violations --draft trial --save violations
itl questions compare advice violations
itl questions where 0-3-repeat --answer violations
```

Of 30 groups, eight have one observation. Among the other 22, one
group gives different recommendations. A different group disagrees
about seeing a violation. Its replies of no, no and yes contribute
two disagreeing pairs out of three. Each case counts once regardless
of its size. The 14 planned lookups without decisions appear in
`java/review`. They have no decision input to group here.

Choose a string key with `--by` or [combine fields](#count-the-same-cases-in-two-inputs).
The default expectation is agreement. One unequal pair gives false,
even if another record has a gap. True requires at least two matching
records and a value on every one. Otherwise the case stays unresolved.
Each pair containing a gap is unresolved. Use `--expect false` to flag
unanimous cases instead. The first disagreement follows inventory order.

By default a frequency question still requires a unique record per case.
Use `--repeats` only when each occurrence should count. For independent
sources, use a [plan with named origins](#start-with-a-plan).
For a handoff across two snapshots see [the setup locks](../../../.itl/examples/revisions/README.md).

### Compare two arms on your own cases

In this checkout, make a private comparison between two versions of
the same review. Start with field names. If you can display the data,
look up the recorded values of one field.

```sh
itl questions fields --project java
itl questions fields --project java --values reading arm
itl questions fields --project java --template reading parent \
  --by lookup --pair arm selected status --also seen --draft replies trial
itl ask java/replies --draft trial --save advice
itl ask java/replies --draft trial --measure seen --save reports
itl questions compare advice reports --case 1-3-ask
itl questions diff java/replies trial
```

Use the two arm names as plain strings. To limit **both** sides to
one group of observations, add `--where FIELD JSON` to the template.
For instance, `--where stage '"test"'` matches a string. A missing
filter makes eligibility unknown unless a different filter or arm
already excludes the record. The field named in `--pair` supplies the
arm labels. It can be any field with string values.

`--values` counts observations of the selected kind, including repeated
readings. It gives each distinct JSON value with the first observation
ID, in input order. Text shows up to twelve and omits long values.
`--json` includes them all. Values, gap reasons and IDs can be private.
Use the same `--where` filters to inspect just the intended group.
An unavailable, partial or title-only choice supplies no whole value.

A pair needs a case key shared by both arms. If each item has two
reviewers, try `--by item --by reviewer`. The preview reports missing
arms and duplicate readings. Both keep the pair unresolved. It may
name fields that separate readings on one ambiguous case and match
across its arms. Check that they mean what you intend before grouping
or filtering. The draft keeps your chosen key. One key
uses its original string ID. For several fields, copy the printed
JSON array as a single shell argument, such as
`--case '["pitch-009","Luna"]'`. Order matters.

To add an alternate measure, repeat `--also FIELD` at creation or edit
the draft's `measures` array. Here is a complete declaration like the
one produced above.

```json
{
  "schema": "itl-inference-study/v2",
  "operation": "patterns",
  "input": "default",
  "title": "Did the two recommendations differ?",
  "assumptions": "Keep each observed lookup. Require one answer per arm.",
  "question": {
    "kind": "reading", "by": ["lookup"], "where": {},
    "arm": "arm", "arms": ["selected", "status"], "measure": "parent"
  },
  "measures": ["parent", "seen"],
  "compare": [["selected", "status"]],
  "examples": ["1-3-ask"]
}
```

At `1-3-ask` the recommendations agree but the violation reports differ.
The template uses observations on either selected arm. If the plan
includes cases absent on both sides, add an ordered `roster` of case
IDs and review the assumptions. A roster must include every observed
case in scope. V2 keeps outcome fields out of case keys and observation filters.
Older readers require a new installation to read these declarations.

See [the timing example](../../../.itl/examples/clocks/README.md#did-the-same-tasks-meet-the-limit-in-a-later-trial)
for a filter and [the rating example](../../../.itl/examples/readers/README.md)
for a combined key.

### Count the same cases in two inputs

For a frequency template, use one `--by FIELD` per field that identifies
a case across inputs. Omit it to count individual records. A new record ID
will then count as a new case. Use `--group-by` for a breakdown after
the cases have been identified.

For example, in the [ballot project](../../../.itl/examples/ballots/README.md),
each story has a critic and a defender on each of two displays. With
both inputs bound, check the count in one copy and the ordered choices
in another. Then test **both** questions on **both** copies.

```sh
itl questions fields --project audit --template report total --matches references ballots total \
  --by story --by peer --by display --draft totals trial
itl questions fields --project audit --template report labels --matches references ballots labels \
  --by story --by peer --by display --draft choices trial
itl ask audit/totals --draft trial --save counts
itl ask audit/choices --draft trial --input second --save choices
itl questions compare counts choices --cross
```

Start with the cases meeting the left expectation on both inputs.
The report shows how often the right expectation holds twice, once
or neither time in those cases. Absence from either right roster takes
precedence over an unresolved reading. Neither group enters those
three counts. Add a printed `--case` argument to inspect all four readings.
The same evidence in both slots still represents just one observation.

### Select cases by one arm

Use `--when ARM FIELD JSON` to choose a whole case while keeping the
other arm. For example, compare the paired verdicts only when the
separate reviewer explicitly skipped the offered lookup. From the
[ratings project](../../../.itl/examples/readers/README.md#does-an-invalid-choice-count-as-a-skip)
with the inventory bound, try

```sh
itl questions fields --project readers --template access verdict \
  --by case --by model --pair arm separate closed \
  --when separate request '"skip"' --draft skip-closed trial
itl ask readers/skip-closed --draft trial --case '["pitch-019","Luna"]'
```

This adds `"when": {"separate": {"request": "skip"}}` at the top level
of a v2 declaration. `question.where` first filters individual records.
Then `when` checks the resulting slots by arm, for every comparison.
Repeat it to require all conditions. Use fields distinct from the
observation filters and arm field. A missing or
duplicate required reading, or a missing field, leaves eligibility
unknown unless another known condition rules the case out. A duplicate
cannot qualify even when one copy matches.

**To follow cases with a particular outcome**, put the reference arm
first in every ordered pair. For example, use `--template job passed
--by task --pair trial first second --when first passed false` to ask
how often an initial failure became a pass. A task with an initial
failure but no second reading stays eligible and unresolved. A missing
initial result leaves eligibility unknown. This answers a question about
initial failures only. A measured field on the second arm cannot serve
as a condition. [Try two methods on the same overruns](../../../.itl/examples/clocks/README.md#did-another-method-meet-the-deadline).

Only eligible cases enter the agreement counts. A missing partner
on an unconstrained arm leaves an eligible case unresolved. Use
`--case` to see the determining fields or gaps. The roster, routes
and saved answer still include excluded and uncertain cases. Check
permissions before sharing any of these records. A comparison shows
changes to eligibility separately from changes of agreement or
resolution among the cases eligible on both sides.
[Try it on test selection](../../../.itl/examples/suite/README.md).

If a field name is ambiguous, give the project an explanation in
`.itl/project.toml`. For example

```toml
[projects.readers.field_notes.access]
request = "Lookup decision. Presets record fixed."
action = "First mark on the rewrite. See request for the lookup decision."
```

For another input use `[projects.PROJECT.inputs.INPUT.field_notes.KIND]`.
Single-line notes belong to just that input. They appear in
`questions fields`, `--values` and the applicable case condition preview.
The catalog keeps these project descriptions separate from the
calculation and the replay packet. Record assumptions needed for
review in the question itself. Older installations can reject manifest
keys they do not recognize.

### Start with a record ID

From any service directory, look up an invocation in your journal or
an observation in a single project inventory. For example, in this checkout

```sh
itl questions where status/diagnostic-26 --project java
itl questions where 1564 --project pelican --input votes
itl ask pelican/winner --without 1564 --case story-0423/repeat --save chair
```

The lookup checks the shared and project studies that normally use that input.
Omitting `--input` selects `default`. It never searches a second inventory for the
same ID. Use `--question SCOPE/NAME` once per study to try specific definitions
on the selected input, for example at [an earlier cutoff](../../../.itl/examples/exhibition/README.md#does-losing-a-record-ever-make-a-date-look-certain).
Private drafts and saved answers stay out of discovery. One failing study
leaves the others visible and exits 1. A failed inventory check stops the lookup.
For a [saved study](#look-up-a-record-in-an-earlier-answer) choose `--answer NAME` instead.

* **Direct links** include every occurrence, with its position starting at zero.
  A pick names candidate starts. Their eventual outcomes may have been unknown then.
* **Frequency and ordered studies** show matching roster records in inventory
  order. Look for the record itself, immediate references and recorded dependency
  paths. Context alone cannot extend a path. The lookup follows every visible
  dependency regardless of the study's separate route settings. The matching
  arm can belong to an unresolved pair. An unexpected frequency result is a
  judgment under that question's default. Whole-roster counts include other cases.
* **Support studies** use the actual requirement lists for each group. A case
  can name even an absent ID. For a visible input, the lookup checks what
  withholding just that ID would do. An already missing input has a reason
  and no simulated loss. Try `itl questions where cohort --project java --input receipts`.
  The cohort reaches all 13 roster records. Neither reader requires it as a receipt.
  To keep the whole reading, run the suggested
  `itl ask` command and add `--without ID --save NAME`.

Text previews six direct referrers, four links per referrer and eight matches
per study. For every occurrence, use `--json`. See `lookup.references`,
`lookup.studies`, `lookup.routes` and the separate `skipped` and `errors` fields.
This is an index of the selected records and declarations. It cannot establish
delivery, influence or the truth of a source. [Repeat lookups in Python](../python/inference.md#find-the-questions-behind-a-record)

### Look up a record in an earlier answer

Use the observation ID from your evidence. A case ID can be different.
The following works even if a private draft has since changed or disappeared.

```sh
itl questions private
itl questions where 1325 --answer chair
itl questions where 1564 --answer chair
```

In the [vote example above](#start-with-a-record-id) line 1564 was
already withheld. The lookup shows its citation and the gap. It omits the
vote value and leaves the line out of further trials. Losing 1325 too
would leave only one visible vote. To test each remaining record in turn
use [`itl questions impact chair`](#what-if-another-record-disappears).

With a colleague's answer, their permitted inventory and a pin obtained
independently, try the [panel example](../../../.itl/examples/readers/README.md#which-pitch-did-the-chair-review)
in a directory outside Git.

```sh
itl questions where sample/pitch-572 --file answer.json --pin "$expected" --inventory ratings.jsonl
itl questions where desk/111 --file answer.json --pin "$expected" --inventory ratings.jsonl
```

Both lookups reach `chair/pitch-782`. Only the second names the record
whose case field the saved question compared. For a field comparison
look for `consulted_by` in the study's JSON. For an ordered comparison
check each matching arm's pair status and any eligibility condition.

Lookup replays the entire study and checks its inventory first. It uses
the saved measure, grouping, routes, rule and withdrawals. Direct links
and paths describe the intact inventory. A support sweep starts at its
saved baseline. For a named answer the original binding or retained
journal inventory is used unless you supply `--inventory FILE`. You
can also supply `--pin SHA256`. Received answers require both.
No current question, projector, live journal or private draft is loaded.

### Count outcomes by group

```sh
itl ask java/settled --group-by route --save routes
itl ask java/settled --group-by route --group-by attached
```

Use fields from the frequency question's `context`. An invocation replaces
the question's optional top-level `"group_by": ["route"]`. Repeat the flag
to combine fields in order. This keeps every roster member and the original
classification. The fraction in the text counts unexpected outcomes among
resolved cases. Each group also lists the unresolved count. Empty groups
are omitted. Text previews up to twelve groups. Use `--case ID` to see that
case's group or `--json` for the complete `results[].breakdown`.

A group requires all matching records to agree on all requested fields.
If the route was never recorded, even a known outcome belongs to
**Unassigned**. Conversely a known route can have an unresolved outcome.
Duplicates always leave the outcome unresolved. The `unknown` membership
section still covers observations that could not be selected in the first place.

Save two readings with the same grouping. `itl questions compare LEFT RIGHT`
shows [who moved between groups](../../../.itl/examples/batches/README.md#did-the-same-cases-stay-in-each-group)
and who changed classification within one. A challenge template preserves
the selected grouping. Moving an override into the declaration changes its
policy pin, which is part of the result pin. Compare cases and groups across
that edit. Once you adopt the proposed declaration verbatim, running it on
the same inventory without overrides reproduces the proposal result pin.
Try [another clock](../../../.itl/examples/clocks/README.md)
on the same 97 jobs. For your own runs try
`itl ask global/outcomes --local --group-by session`.

### Follow a source across a study

On a frequency or ordered question, add `--source ID` to find which
target records trace back to an observation. Add `--via ID` to check for
paths through a particular step and for paths avoiding it. A record can
have both. A path ending at the chosen step counts as through it.
Use observation IDs for the two options and a roster ID for `--case`.

```sh
itl ask java/settled --source primary-1 --via status/diagnostic-26 --case 3-2-ask --save prepared
itl questions copy java/settled restricted
```

The primary search appears among the prepared fields of `3-2-status`.
To test how much that label matters, add this top-level property to the
printed private JSON file. Keep the other fields.

```json
"routes": {
  "source": "primary-1",
  "via": "status/diagnostic-26",
  "exclude_labels": ["prepared fields only"]
}
```

```sh
itl ask java/settled --draft restricted --save restricted
itl questions compare prepared restricted --case 3-2-ask
itl questions diff java/settled restricted --as restricted
```

The six recorded paths disappear. The eight recommendations and four
timeouts stay fixed. The alternative ignores the named label at every hop.
Neither reading can establish what reached the provider. A missing path means
only that the recorded links allowed by this question did not show one.

The optional `routes` object requires a source. The handoff and excluded
labels are optional. Each command-line option overrides just its own field.
A shared declaration for several inventories needs IDs meaningful in each.
Only roster records participate. Out-of-scope observations, absent slots and
unknown case keys do not contribute targets. Repeated readings remain distinct.
Try the [Python API](../python/inference.md#follow-one-source-to-a-population)
for the same calculation with your own population.

### Ask about your own runs

In an existing Git worktree, add the shared questions once. Review the new files
under `.itl/questions/`. If you already have `itl run` records, start with the
first answer. To try it with synthetic commands, run the three commands in the
middle in a disposable project. The last one deliberately exits 3.

```sh
itl init --history
first=$(itl id)
itl run --once "$first" -- true
itl run --uses "$first" -- sh -c 'exit 3'
itl ask global/outcomes --local --save before
```

Each recorded invocation counts once, even when two share a session. The sample
flags the exit 3. A signal and a launch failure have their own values. A missing
completion stays unresolved. Exit zero alone says nothing about the quality of an
answer. Try `itl ask global/references --local --id "$first"` and follow the second
invocation back with `itl ask global/trace --local --id ID`.
Use `itl ask global/outcomes --local --source "$first"` to see later
invocations linked directly or through earlier commands.

If exit 3 is expected in your application, run `itl questions copy global/outcomes trial`.
In the printed private file set `"expected": [{"Exit": 0}, {"Exit": 3}]` and explain
the choice in `assumptions`. Replace HEAD with the **journal head** from the first
answer. The inventory digest and answer pin serve different purposes.

```sh
itl ask global/outcomes --local --at HEAD --draft trial --save broader
itl questions compare before broader
itl questions diff global/outcomes trial --as accepted
itl questions verify before --local --pin SHA256
```

The same attempt becomes expected. Review the proposed patch before adopting it.
After another run, use `itl ask global/outcomes --local --save later` and
`itl questions compare before later`. New attempts, late completions, changed
values and cases where only the source citation changed appear separately.

**Why did this candidate win?** In the disposable project, add a second success
and put it first in the list.

```sh
second=$(itl id)
itl run --once "$second" -- true
choice=$(itl pick "$second" "$first")
itl questions where "$second" --local
itl ask global/picks --local --case "$choice"
```

The original rule chose the earliest committed success. List priority would
choose the second success. The answer shows the ordered candidates and finish
groups at the decision. A candidate still pending then stays pending in this
comparison forever. A pick without two unique answers remains unresolved.
The alternative changes no selection. A different winner need not supply
different bytes. No provider reasoning or downstream effect is established.
Use `itl questions where ID --local --at HEAD` to inspect an earlier head.
An unknown ID fails. The error can show up to four IDs starting with the
same eight characters for you to check. Always supply the complete ID.

**What stays private?** Only an explicit `--local` reads this worktree's journal.
Use it with a shared declaration on the default input. A manifest, `--project`,
`--all`, a received packet or a draft cannot select a journal. `itl init --history`
adds missing outcomes, picks, trace and references declarations and preserves
existing questions of the corresponding operation. Inspect any customizations.
No private pin goes into the manifest.

Saving a local answer also retains the **full projected inventory** at
`$XDG_STATE_HOME/itl/inventories/<worktree-id>/<inventory-sha256>.jsonl`.
See `itl questions inspect` for the actual directories. Treat the inventory as
private even when the answer is small. It includes IDs, base revisions, timing,
dependencies, outcomes, selections and available file hashes. It omits payloads,
command arguments and environment variables. Different questions at the same
cutoff share one checked file. Retain it while any saved answers depend on it.

`itl questions verify before --show` checks the retained projection without reading
the journal. Adding `--local` instead rebuilds the projection at the saved head,
checks its digest and replays the calculation. Only a named local answer can
request this check. A received answer requires the permitted inventory and an
independent answer pin. Journal comparisons require a common first committed
group because different streams can reuse IDs. For other analyses, use the
[Python adapter](../python/inference.md#use-the-same-journal-as-a-catalog-question).

### Set up one Git worktree

Questions need the `.itl/project.toml` that [`itl init`](#set-up-a-project) adds at the Git root.
Listing and answering do not initialize anything. An ordinary nested directory uses the outer worktree.
A submodule or nested repository has its own root.
The catalog reads JSON declarations directly under `.itl/questions/` and `.itl/projects/<id>/questions/` for registered projects.
Both IDs and question basenames match `[a-z][a-z0-9-]*`. The project ID `global` is reserved.
The same question name can appear in different scopes. No scope shadows another.
Malformed declarations are reported alongside the valid entries. Listing reads no evidence or drafts.

A question about a separate inventory needs a project to hold it. This is a minimal private project manifest. Replace the placeholder with the expected inventory SHA-256 before binding.

```toml
schema = "itl-project/v1"

[projects.build]
title = "Build checks"
source = "observations"
sha256 = "<expected inventory digest>"
```

Use `itl questions bind build /absolute/path/to/inventory.jsonl` to check a private [inference inventory](../python/inference.md)
outside the checkout and store its path privately.
If that input moves or its approved pin changes, repeat the bind command with an explicit `--replace`.
The old binding stays in place if the new evidence fails verification.
To use approved portable data instead, replace `source` with `fixture = "sample.jsonl"` and place that file under
`.itl/projects/build/fixtures/`. See the [example bindings](../../../.itl/project.toml).
A fixture basename uses lowercase letters, digits and hyphens followed by `.jsonl`.
A private source never falls back to a fixture. An unbound project can still list its questions.
Keep inputs stable during reads. The catalog rejects symlinks and shared hard links.
Use `itl questions inspect` to check active paths, module digests and binding status without showing private input locations.

### Declare a question

Save a UTF-8 JSON object in the chosen question directory. The file name supplies the local name.
Manifests and declarations have a 1 MiB limit. The ordinary Python API also works without a manifest.

| Operation | Declaration | Controls |
|---|---|---|
| [Support](../python/support.md) | `itl-support/v1`, title, operation `support`, input, group, rule, examples and assumptions | Ask what is still known with `--without ID`, focus with `--case ID`, or try a different registered cutoff with `--input NAME`. Compare two saved answers with `itl questions compare LEFT RIGHT`. |
| [Overview](../../../.itl/questions/overview.json) | `itl-question/v1`, title, operation `overview` | Count observations, modes and gaps in one pinned inventory. |
| [Frequency](../../../.itl/projects/java/questions/settled.json) | `itl-frequency/v1` or `itl-frequency/v2`, title, operation `frequency`, input, question, expected, assumptions, examples and optional roster, context and group_by | Count outcomes once per case. Use `--case ID` to see the cited records, `--input NAME` for another cutoff and `questions compare LEFT RIGHT` to check two saved answers. |
| [References](../../../.itl/questions/references.json) | `itl-question/v1`, title, operation `references` | Choose `--id` for all direct incoming references, including repeated links with their positions. |
| [Trace](../../../.itl/questions/trace.json) | `itl-question/v1`, title, operation `trace` | Choose `--id` and optionally `--against` for added and removed direct links. |
| [Paired comparison](#compare-two-arms-on-your-own-cases) | `itl-inference-study/v2`, comparison fields plus assumptions, question.where and optional [when](#select-cases-by-one-arm) | One or more fields per case, observation filters and case conditions. |
| [Comparison](../../../.itl/projects/java/questions/review.json) | `itl-inference-study/v1`, title, operation `patterns`, question, measures, compare, examples and optional roster and input | One string case key, one arm field, ordered arm names and requested pairs. Use `--measure` to change the field or `--input` to change the inventory. |

For frequency, set `question.kind` to the record kind, `by` to a list with one string ID field
or the string `"observation"` for the record ID,
`where` to a table of exact field matches (use `{}` for all), and `measure` to a separate field.
V2 also accepts several distinct fields in `by`. Roster and example IDs
then use the compact JSON array in field order, encoded as a string.
The template selects v2 for combined keys, `--repeats` or `--same-as`.
Readers predating a feature require an update to read declarations that use it.
`expected` is an ordered list of distinct non-null JSON values. Zero, false and the string
“unknown” are three different responses. Missing and null values are gaps. An optional
`context` array names additional fields to display and save with each record. Choose fields
you have permission to share. Context has no effect on classification.

With a roster, missing cases remain visible and matching cases beyond the plan appear in
`outside`. Otherwise the population is the observed case IDs in sorted order. A conflicting
filter excludes a record. Missing filter or key fields leave membership unknown. Neither
group contributes to outcome counts. Zero or multiple matching records leave a case unresolved
unless the question explicitly [tests repeats](#did-repeated-observations-agree).
Only a complete `choice` qualifies, including in filters and context. Use `--json` for the
IDs behind each count, including zero counts for expected outcomes.

When comparing, `flagged` and `cleared` describe changes in expectations met among cases
resolved on both sides. A difference in raw value can arise from measuring different fields.
The comparison separates added or removed cases, gained or lost readings, and changes to
observations outside the counts. [Try a different measure on fixed data](../../../.itl/examples/batches/README.md)
or [use the same reader directly in Python](../python/inference.md#count-one-outcome-per-case).

For support, `--withdraw-each` keeps the selected baseline and tries each visible record
separately. Use `--case ID` to see trials for one case alongside the overall counts.
Save two such answers and run `itl questions compare LEFT RIGHT` to find the records
whose loss leaves the most cases without either answer. Add `--id RECORD` to follow
one through both questions. [Worked receipt example](../../../.itl/README.md#find-the-most-consequential-receipt-without-knowing-its-id)
Older support packets replay with their original treatment of unattributed evidence.
Verification labels these readings. Run the question again to apply the current rule.

Use `--without-origin NAME` to simulate losing every evidence record that the
project attributes to one source. For example, run
`itl ask pelican/condition --without-origin Luna --case pitch-002`.
Repeat the option to withhold several origins together. Choose either
`--without-origin NAME` or `--without ID`. Add `--withdraw-each` to test each
remaining usable record against that same restricted baseline.
The saved view pins both the origin names and the exact evidence IDs at that
cutoff. To find out which origin matters, [try each one](#what-if-an-entire-source-disappears).
[Compare two missing readers](../../../.itl/projects/pelican/jury.md)
or [model an origin in Python](../python/support.md#what-if-a-whole-source-disappears).

For a patterns comparison, use `--case ID` to see observation IDs for each arm. Omit the roster to report only observed cases. An explicit ordered roster can retain wholly absent cases.
A duplicate, missing measurement or missing partner leaves a pair unresolved.
ITL reserves `choice` for whole choices. Two identical previews can come
from different responses. A title, prefix, missing marker or unavailable
response leaves the comparison unresolved even if the displayed text matches.
For the original choice, obtain the full source from a producer that retained
it and recorded `choice_view = "complete"`. Never add that marker based on
matching labels.

For an ordinary label such as `stop`, use a dedicated field such as `step`
in the projection and include it in `measures`. Try `--measure step` on that
question. This checks agreement on the label. For titles, use a dedicated
title field. A missing participant still needs a reading.

An observed answer of “unknown” still counts. The same case may be resolved for another pair.
Keep the domain's roster check independent of the reader.
The default measure is the first allowed measure, overridden in order by `[defaults]` in the manifest,
`[projects.<id>.defaults]`, `question.measure` and finally the invocation.
Only `measure` is supported in defaults. A draft replaces the whole declaration.
The catalog never loads project Python, runs commands from a question or adopts an interpretation.

### Keep examples that can fail

Run these in this checkout. The first command checks three readings
against [reviewed expectations](../../../.itl/projects/java/checks/settled.json).
It distinguishes an explicit `unknown` from a timeout.

```sh
itl questions check java/settled
itl questions copy java/settled stricter
```

Change `expected` to `["open"]` in the printed private file. Update `assumptions` to explain
that an explicit unknown now needs review. Keep timeouts unresolved. Check the draft first.

```sh
itl questions check java/settled --draft stricter
```

Expect exit 1 with only `0-2-ask` mismatched. The explicit unknown is now unexpected.
If that is the intended change, save the proposed patch outside the worktree.
From the Git root, use a fresh file in your private scratch directory.

```sh
patch=$(mktemp "${TMPDIR:?set TMPDIR to your scratch directory}/question.XXXXXXXX")
itl questions diff java/settled stricter --as open-only \
  --check 3-2-ask --check 0-2-ask --check 2-3-ask > "$patch"
git apply --check "$patch"
```

The patch proposes a new question and three case checks.
Review both files. An example generated by the same calculation can
preserve a mistake. Check the [original attempts](../../../.itl/tests/verify_settled.py) in a trusted full checkout
with `python3 -I -S -B .itl/tests/verify_settled.py` from the repository root.
After review, `git apply "$patch"` adds both files. Run `itl questions check java/open-only`
in your usual tests. See [an npm example](../../../.itl/examples/requests/README.md#review-the-useful-part)
where a change in policy passes a check on the total alone.

* Patch paths start at the destination Git root. From a nested
  service directory, use
  `git -C "$(git rev-parse --show-toplevel)" apply --check /absolute/path/to/question.patch`.
  After review, omit `--check` to apply. Keep the project under a
  single `.itl/` at that root. [Try it on a six-extension index](../../../.itl/examples/media/README.md).
* Repeat `--check CASE` for every example to include. This proposes the
  complete set for one question in one project. Plain `diff` leaves
  checks alone. The declaration's `examples` list still controls which
  cases a reader sees on `ask`. It asserts nothing.
* Use `--project NAME` for a shared question on both commands. Project
  checks live in `.itl/projects/NAME/checks/` and shared ones in its
  `global/` subdirectory. `questions list` shows how to run them.
* The patch can contain IDs, readings and reasons. Use an approved
  fixture. Add `--input NAME` to `diff` to select one explicitly, for
  example when the normal input is private. The check always uses its
  named fixture at the original pin, even if the declaration's default
  changes. It cannot open private bindings or a journal.
* A support example can include a hypothetical view. Try
  `itl questions check pelican/winner` to see two missing votes in
  separate openings. To propose that view, use `--without 1323 --without 1326`
  with `diff` and the two case IDs. Alternatively use `--without-origin NAME`.
  The withdrawal applies only during this check.
* Checks compare selected outcomes, evidence IDs, gaps, eligibility and
  ordered pair readings. A missing case fails. They do not compare the
  whole population, paths, timings or policy text. Use `--json` for both
  readings, pins and implementation. Exit 0 means the examples match,
  1 means a mismatch, and 2 means the check could not run. If the
  evidence changes, keep the original fixture available and [compare
  answers](#ask-a-project-question) before revising expectations.

### Keep an experiment private

```sh
itl questions copy java/review alternative
# Edit the printed private file. Try changing question.measure to seen.
itl ask java/review --draft alternative --save attempt
itl questions verify attempt
itl questions diff java/review alternative --as violation
```

The last command prints a proposed new file in the same scope. Omit `--as` to compare with the existing definition.
Review the diff, source pin and an independent example before adopting a change.
Drafts live under `$XDG_DATA_HOME/itl/work/<worktree-id>/<experiment>/`.
Bindings and answers use `$XDG_STATE_HOME/itl/{bindings,answers}/<worktree-id>/` outside the [journal](../local/README.md#storage-contract).
Defaults are `~/.local/share` and `~/.local/state`. Drafts and saved answers must be new and owner-only.
A moved checkout, clone or linked worktree gets its own local identity. Bind again explicitly.
A question, input or guide cannot grant permission to open another worktree's drafts.

Save one target per name. Keep the answer SHA-256 independently.
The private answer file contains the declaration, resolved calculation, evidence identity, results and implementation digests.
The 32 MiB limit applies to the saved file. Keep the original evidence separately, including earlier versions.
To replay after the project changes, pass `--inventory FILE` with the earlier input.

### Prepare an answer for review

Suppose your colleague has the original Pool inventory. From the worktree
where you saved `attempt`, choose a new file in a private directory outside
the checkout. If you kept the original answer pin, add `--pin SHA256` to
check it before copying.

```sh
mkdir -p "$HOME/.cache"
review=$(mktemp -d "$HOME/.cache/review.XXXXXXXX")
itl questions verify attempt --export "$review/attempt.json"
```

This replays the calculation and copies the exact saved bytes into a new
owner-only file. No data is sent. The copy keeps the original answer pin,
even when replay uses a newer implementation. With `--json`, `sha256` is
the answer pin and `revision` is the inventory pin. Redirecting the printed
report gives a different file that cannot be replayed.

**Review the full copy for private details.** It includes the declaration,
draft label if applicable, IDs and results for every case, even if you
focused on one. It excludes the inventory. A hypothetical withdrawal
can still identify records and sources. Anyone replaying the answer
needs authorized access to the **intact** inventory and can inspect
withheld values. If only the question can travel, review the
[`challenge --template` output](#challenge-a-single-answer) instead.

For a received copy, get the expected answer pin independently. Run
this with the permitted files in any directory, even outside Git.

```sh
itl questions verify --file attempt.json --pin "$expected" --inventory pool.jsonl --json
```

Verification recomputes the supported operation from the supplied inventory using the receiving binary's modules.
It does not execute received code. It distinguishes a supplied answer pin, inventory check, replay and implementation match.
Source authenticity, coverage outside the inventory and interpretation remain separate.

### Find cases by result or reason

Which planned lookups timed out? Which drew an explicit “unknown”?
From any subdirectory in this checkout, try

```sh
itl ask java/settled --save diagnostics
itl questions verify diagnostics --roster
itl questions verify diagnostics --members 3
itl questions verify diagnostics --case 5-3-ask
```

Four lookups timed out. Group 3 lists all four, including the last
one that the preview omits. The explicit unknown at `0-2-ask` is a
recorded answer. It belongs to a different group.

Use the same options on two readings. Which recommendations changed
when new evidence was prepared but stayed the same on a repeat?

```sh
itl ask java/review --save recommendations
itl ask java/review --measure seen --save violations
itl questions compare recommendations violations --roster
itl questions compare recommendations violations --members 2
itl questions compare recommendations violations --case 2-4-ask
```

Read each side in the printed pair order. On the left, `same / changed`
means agreement on the repeat and disagreement on the status arm.
Five cases fit. At `2-4-ask` the recommendation changed on **both**
arms, even though the repeat had the same prepared input. On the
right, neither pair changed its report of a violation on these six
lookups. These judgments say nothing about the cause of a change.

* Use `--roster` on `verify`, `compare` or `challenge` with a proposal.
  Each case appears once. A missing member of one roster is outside
  that roster. Unknown eligibility, exclusion and an unresolved reading
  stay distinct. A withdrawal study shows the starting view.
* The preview shows up to three IDs per group. Replace `--roster` with
  `--members N` on the same command for every ID in group N. Numbers
  follow first occurrence and apply only to that result. Keep the
  answer pins and the proposal. Refer to cases by ID across studies.
* With `--json`, `roster.groups` contains complete lists in `ids` and
  the corresponding `readings` in left-to-right order. `--members`
  returns one such group. Both options check the full answer and
  limit the display even with `--show`. A draft saved with `--save`
  still keeps every case. Groups can disclose values and reasons.
* After `challenge first --draft SCOPE/NAME trial --save second --roster`,
  continue with `itl questions compare first second --members N`.
  This reopens both answers even if you edit the draft later. Save
  names are write-once. If you supplied an inventory, pass it on
  both sides with `--left-inventory FILE --right-inventory FILE`.

Try [a challenge on 950 pitches](../../../.itl/projects/pelican/jury.md#which-twelve-pitches),
[a received word test](../../../.itl/examples/editions/README.md#did-any-passing-draft-fail-after-review)
or [the same grouping in Python](../python/inference.md#find-every-case-with-the-same-reading).

### Inspect several cases in one command

Repeat `--case-id ID` on `questions verify` or `questions compare`. For
example, in the first [review project](../../../verification/experiments/tokens-review-recheck/README.md)
with both answers saved, run

```sh
itl questions verify after --case-id pine --case-id cedar
itl questions compare before after --case-id pine --case-id cedar --upstream --json
```

Both postings still say ready. The path from `pine` reaches a gap on both
sides. The recorded path for `cedar` stops short of a required input.
Check the original `needs` lists even where no gap is recorded.

Each command replays each answer in full once before returning cases.
Use up to 32 flags, including repeats. The first occurrence of each ID
sets its position. Quote spaces and use `--case-id=-name` for a leading dash.
The same flags work with [received files and pins](#compare-with-a-colleagues-reading).

In JSON, `readings` maps requested IDs to their cited results. A case
outside all supplied rosters has a null entry and appears in `unavailable`.
This is a successful lookup. An unresolved case on a roster keeps its
reading and reason. In a comparison, `before` or `after` is null for a
missing side. Look under `evidence` for each side's additional citations
and under `upstream` for the optional paths. A failed replay, wrong pin
or incompatible question prevents the entire answer.

Choose this mode separately from `--case`, roster groups, exports,
withdrawal trials or `--cross`. To disclose changed field values, use
`--upstream --case ID --values-for RECORD` for one case at a time.

### Inspect one case in a saved answer

For `story-0056`, did the same entry win both opening ballots? Try
these commands in this worktree.

```sh
itl ask pelican/review --measure manuscript --save openings
itl questions verify openings --case story-0056
```

Both times the defender won. The winning manuscript changed from
`rivalsdraftchangedefender10-55` to `rivalsdraftchangedefender20-55`.
The saved question compares manuscripts because of the override.
Its default compares slots. Both readings cite the same inventory.
Use `itl questions fields --answer openings --id story-0056/repeat`
to see the new nominees and vote line numbers.

With a [received copy](#prepare-an-answer-for-review), use the same
case ID and the independently obtained answer pin.

```sh
itl questions verify --file openings.json --pin "$expected" --inventory reserve.jsonl --case story-0056
```

* `--case` checks the full answer, then shows one case. With `--json`,
  look under `readings` for its sources, gaps and any comparison with
  the default. This output can disclose both measures. Use `--show`
  alone for the full declaration and examples. Export always copies
  the entire answer and cannot be combined with `--case`.
* Frequency, ordered and support questions have cases. For a sweep,
  you see the starting view before the additional withdrawals. Use
  [impact](#what-if-another-record-disappears) for a specific trial.
  To follow a record across cases use [where](#look-up-a-record-in-an-earlier-answer).
* A reader can [ask for several cases in Python](../python/inference.md#inspect-several-cases-together).
  Try a second project where two [character references](../../../.itl/examples/entities/README.md)
  keep their length but change their meaning in the table.

### Return to private work

Forgot a name, changed a draft or lost the override you used? Run
`itl questions private` from the same worktree. It reads private files
on request, even if the checkout's catalog is missing. Look for an **Answer**
by the measure and input you used. The title can still describe the old
default when you picked another measure. Use the answer name after
`resume`, then choose a new name after `--draft`.
A draft marked **changed** has different
bytes now. The listing only reports saved labels. Run a replay to check the
calculation. Neither `list` nor `inspect` enumerates private work.

Add `--recent 5` to decode only the five most recently modified answers
and list all drafts. File times help you browse. They cannot establish
the order of the original evidence. The output can reveal private titles,
paths, filters on sources and withheld IDs.

For example, after saving `attempt` above, run

```sh
itl questions private
itl questions resume attempt --draft recovered
itl ask java/review --draft recovered --save next
itl questions compare attempt next
itl questions diff java/review recovered --as reports-again
```

Use a fresh trial and save name. Resume replays the saved answer before
creating a private file. Supply `--pin SHA256` to check the answer against
an independently retained digest. If the evidence moved, add
`--inventory FILE` for the original input and use `--left-inventory FILE`
on compare. Resume works for frequency, ordered and current support studies.
It needs an initialized checkout. Use `--as SCOPE/NAME` to propose another
name or move into a different project.

* The new file keeps the question's declared input default. An earlier
  `--input`, journal head, hypothetical withdrawal or sweep stays with the
  old answer. Use `ask` to select today's evidence. To repeat the old view
  with your edit, run `itl questions challenge attempt --draft java/review recovered --save alternative`.
* The selected measure, grouping and source path options become declaration
  settings. Compare distinguishes a changed declaration from the same
  effective settings for case readings. A measure override originally
  compared against the old default too. Making it the new default drops
  that supplementary comparison.
* Review the draft before sharing it. It can contain private IDs, examples,
  assumptions and filters. Check the field names, roster, comparison order
  and titles against the new project. A replay cannot settle their meaning.

With a colleague's **permitted** answer and inventory, supply an independent
pin and explicitly choose the destination in your current worktree.

```sh
itl questions resume --file answer.json --inventory earlier.jsonl --pin "$expected" \
  --as demo/reading --draft imported
itl questions fields --project demo
```

Only the question is copied. No binding, result, inventory, code or permission
travels with it. Edit the printed private file, then try
`itl ask demo/reading --draft imported`. Review
`itl questions diff demo/reading imported` before adopting the declaration.
For a read-only trial without a checkout use [challenge](#challenge-a-single-answer).
Try [a transfer between two Cargo projects](../../../.itl/examples/consumers/README.md)
where using the old comparison labels leaves all three cases unresolved.

### What if another record disappears?

Start with a saved support answer. For example, on the public
[jury sample](../../../.itl/projects/pelican/jury.md), keep Luna's marks
withheld throughout. Try this from any service directory.

```sh
itl ask pelican/condition --without-origin Luna --save restricted
itl questions impact restricted --id pitch-020/Haiku.duplicate
itl questions impact restricted
itl questions impact restricted --id pitch-005/Haiku.real
```

At pitch 20 the first Haiku mark is unreadable. Losing the second costs
the answer. At pitch 5 the marks disagree. Removing either one makes
the other look uncontested. The 37 trials cost one answer and produce
six apparent gains across three pitches. Every trial starts over with
the same 40 records withheld.

Use `questions private` to find a name. If the project's inventory has
changed, supply its original file with `--inventory`. Outside Git use
the complete permitted inventory and an independent answer pin.

```sh
itl questions impact --file answer.json --pin "$expected" --inventory jury.jsonl
```

The command first replays the whole saved answer. The definition can
have changed or disappeared. With `--id`, inspect visible sources, gaps
and the change for that ID. An absent, unusable or already withheld
requirement has no further trial. With `--json`, `summary` counts records
with at least one loss or gain separately from record and case pairs.
One shared record can do both. The calculation requires access to the
intact inventory. A withdrawal is a hypothetical view, never redaction.

For a full sweep, look for **Most losses** and **Most gains**.
These count affected cases per record, keeping the two effects separate.
The text lists up to eight tied IDs per effect. Run
`itl questions impact NAME --json` for all ties in `leaders`.
A zero maximum has no leaders. Try
[the archive example](../../../.itl/examples/windows/README.md) to see one
record protect three negative answers. After changing the rule, that
record costs no answers and six others tie for the largest loss.

With two saved answers try `itl questions compare LEFT RIGHT --withdraw-each`
or `itl questions compare LEFT RIGHT --id ID`. Both answers must use the
same project, inventory and ordered roster. There is no need to have
saved the trials. On identical views the comparison counts joint losses.
On different views it compares the transition for each common record and
case. A transition can stay the same even if the value changes. Check
`--case` for the baseline readings. An unpaired trial is visible separately.
Try [two sets of 26 losses](../../../.itl/examples/requests/README.md#which-request-matters-now).

### Which vote would we miss most?

Start with the opening ballots. The case links identify three positions
under `uses`. A position can be different for each use of the same
record. An origin belongs to the record itself.

```sh
itl ask pelican/winner --save majority
itl questions fields --answer majority
itl questions impact majority --by-link uses --case story-0021/repeat
itl questions impact majority --by-link uses
itl questions impact majority --group-by arm --by-link uses
```

On that opening, the right vote (1188) and the chair vote (1495)
supply the two KEEP votes needed. Losing either leaves
one KEEP and one TAKE. Losing the left vote (1187) leaves two KEEP.
What if all three votes had to be KEEP?

```sh
itl questions fields --answer majority --support votes \
  --threshold 3 KEEP TAKE --outcomes critic defender --draft pelican/unanimous trial
itl questions challenge majority --draft pelican/unanimous trial --save unanimous
itl questions impact unanimous --group-by arm --by-link uses
itl questions impact unanimous --by-link uses --case story-0021/repeat
itl questions verify majority
```

| Decisions that become uncertain | Left | Right | Chair |
| --- | ---: | ---: | ---: |
| Two KEEP required | 46 | 31 | 63 |
| Three KEEP required | 65 | 90 | 60 |
| Three required, counting only losses of a met minimum | 56 | 56 | 56 |

Each position has 162 trials, 54 per arm. Losing the chair vote costs
the most majority decisions on every arm. Under unanimity the right
vote costs the most on each. The difference comes entirely from
openings that fell **below** three KEEP. In the example, only the
left TAKE can rule out unanimity. A loss here means the remaining
evidence admits both outcomes. It says nothing about influence.

* Use `--group-by FIELD` once or repeat it to combine case fields.
  Add `--by-link RELATION` for the ordered labels on direct links
  to each record. Missing fields appear as null and no matching link
  as an empty list. Labels never select which records to test.
* Each trial withdraws **one** usable record. A shared record can
  affect several cases and appear in several groups. Multiple links
  in one case still give one pair. For example,
  `itl ask java/budget --save costs` followed by
  `itl questions impact costs --group-by project --by-link cites`
  gives 11 records, 12 pairs and seven excluded cases without trials.
* Grouping reads additional case context and requires a saved answer
  with no withdrawals. The inventory itself can have gaps. Use
  `--json` for [all the pairs](../python/support.md#group-single-withdrawals)
  in `breakdown.groups`. To trace one record across all cases,
  replace the grouping options with `--id ID`.

### What if an entire source disappears?

Two marks from one reader can survive either mark going missing.
A team losing access to the reader's records would lose both at once.
Try the first 20 jury pitches in this checkout.

```sh
itl ask pelican/condition --save jury
itl questions impact jury --case pitch-017
itl questions impact jury --by-origin --case pitch-017
itl questions impact jury --by-origin
```

Luna supplied the only legible marks at [pitch 17](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L18).
Either mark alone supports Y. Losing Luna costs the answer. At pitch 2
the two models disagree. Losing either makes the other look right.

For a received answer, replace `jury` in either impact command with
`--file ANSWER --pin SHA256 --inventory FILE`. The command replays the
entire answer before testing losses. A prior withdrawal stays in place.
Use `--case ID` to restrict the trials and their counts to one case.
The initial counts still describe the whole saved answer.

* **Lost** and **Gained** count cases for one origin. A gain means a
  question became answerable. A contradiction may have gone out of view.
* **Only together** counts the losses and gains that no single record
  from that origin produces by itself. A smaller subset could suffice.
* **Records** counts all additional IDs hidden across the inventory,
  including attributed gaps and other groups. Only origins with remaining
  requirements here get a trial. Records with no named origin stay visible.

Use `--json` for all origins, the cases and their reasons. Each
`origin_impact.trials` entry has the count for the origin and a
`cases` list. Each loss or gain names the relevant IDs in `withdrawn`
and the ones that give the same change in `alone`. Case IDs may repeat
across origins. The [Python interface](../python/support.md#test-each-origin)
also accepts local policies. Try the [two-reader proposal](../../../.itl/projects/pelican/jury.md#try-a-stricter-rule)
or [lose a section of a menu](../../../.itl/examples/zones/README.md#which-section-matters-most).

### Which records would restore a conclusion?

Save a support reading with several records withheld together. Then ask
which original records would suffice for one case.

```sh
itl ask pelican/winner --without 1325 --without 1326 --without 1564 --save absent
itl questions recovery absent --case story-0423/repeat
itl questions recovery absent --json
```

The second command replays the whole saved calculation, then **reads
the withheld values**. Lines 1326 and 1564 suffice to establish the
defender. A single vote cannot. Look at the saved and intact conclusions,
then the check with just those two lines restored. The command reports
the minimum number of additional records separately for each case.
It never retrieves missing originals, changes a saved answer or chooses
a recovery plan across cases.

Omit `--case` to include the entire roster. Text previews up to eight
cases. JSON includes all [minimum alternatives](../python/support.md#find-the-smallest-restorations)
for the cases requested, the original withdrawal view and a digest
of this calculation. Share it only with someone entitled to see the
intact records. Use a single withdrawal view from `--without` or
`--without-origin`. An intact answer, a sweep of independent trials or a
legacy support packet needs a new ask.

For a received answer with its independent pin and original inventory,
the same calculation works outside Git.

```sh
itl questions recovery --file answer.json --pin "$expected" --inventory votes.jsonl --case story-0423/repeat
```

Try [a dispute about which setup attempts count](../../../.itl/examples/batches/retries.md).

### Which one record would help the most?

With an intact inventory and a saved hypothetical withdrawal, try

```sh
itl questions recovery absent --restore-each
itl questions recovery absent --id 1326
```

Both commands **read the withheld values** after replay. Each trial
returns just one ID. A single vote won't settle this opening. To see a
shared record change five cases, try [the picker](../../../.itl/examples/zones/README.md).

The summary counts new answers matching the intact result. It gives
equal weight to each case, with no deduction for lost support.
Read the losses separately. Returning a record may expose a conflict.
A provisional gain still disagrees with the intact reading or lacks
its support. To see the reason, use `--id` with a withheld record.
For a visible record use `questions impact NAME --id ID` to try losing it.

Use `--restore-each --json` for every trial, including ties, gaps and
records outside the question's group. The [Python calculation](../python/support.md#return-one-record-across-cases)
can use your own rule. No command retrieves a file or chooses an action.

### Challenge a single answer

Start here if you have one saved reading and want to test a different rule.
For a named answer in this worktree try a maintained alternative directly.

```sh
itl ask pelican/tally --without 1325 --save count
itl questions challenge count --with .itl/projects/pelican/questions/winner.json --case story-0423/repeat
```

The count is incomplete. The two visible votes still determine the winner.

**Keep the alternative.** From any subdirectory, use a private draft.
Find its question and trial names with `itl questions private`. For example,
in the same checkout with the saved `count` above, try

```sh
itl questions copy pelican/winner trial
itl questions challenge count --draft pelican/winner trial --case story-0423/repeat --save decided
itl questions verify decided
itl questions recovery decided --id 1325
itl questions compare count decided --case story-0423/repeat
```

The draft can be a new question for that project or a shared question.
It must specify its calculation, including any ordered measure.
The old input, cutoff and support withdrawals stay fixed. The draft owns
the other settings. The new name holds **every case**, even with a focus.
Keep its printed pin separately. Changing the draft later won't change
either answer. Only the proposed declaration belongs in a review.

If the project has moved on, add `--inventory FILE` for the original
inventory to challenge, verify and recovery. On compare, use
`--left-inventory FILE --right-inventory FILE`. No binding changes.
You can replace `count` on challenge with `--file ANSWER --pin SHA256 --inventory FILE`
for a permitted reading from another checkout. Using `--draft` needs a
Git worktree, even with a received answer. Saving never imports an
inventory. Retain access to the evidence. The new answer records the
original answer's digest as a reference. Verify the original separately
to check it. Readers predating `challenge --save` reject the extra
`challenge_sha256` field. Existing answers still replay here.
Try [a missing peer request](../../../.itl/examples/requests/README.md#keep-an-alternative-after-the-project-moves-on).

**Try a file without saving.**
[Edit a ballot rule](../python/support.md#challenge-a-ballot-without-a-checkout)
or start with an answer from a colleague. Outside Git, use a new private
directory, the permitted files and an answer pin you obtained separately.
Here `expected` holds that pin.

```sh
umask 077
set -C
itl questions challenge --file attempt.json --pin "$expected" --inventory pool.jsonl \
  --template --case 1-3-ask > proposed.json
```

For the Pool violation study above, change `question.measure` from `seen`
to `parent` in the new file. Give it a title about recommendations.
Run the comparison. For the selected and status pair at this lookup,
the reported violation changed while the recommendation stayed open.

```sh
itl questions challenge --file attempt.json --pin "$expected" --inventory pool.jsonl \
  --with proposed.json --case 1-3-ask
```

The command replays the original first. It then evaluates the proposal with
the installed reader on the **same inventory and withdrawal view**. A proposed
input default never selects evidence here. The template includes any measure
or route overrides as defaults. Check those IDs before adopting it. The default
input name stays as declared. Keep the original input selection and any
withdrawals separately for reproduction.

Use a complete declaration of the same kind with the same meaning for case
IDs. Support, frequency and ordered studies work here. An ordered proposal
must specify its own measure. The command highlights edits to calculation
fields separately from edits to the description. Legacy support answers can
still be verified or compared with another saved answer.

Use `--json` alone for the full proposal and comparison. With `--case ID`
or a withdrawal study's `--id ID`, JSON focuses on that reading with pins
for the full results. For an origin withdrawal the focused proposal gives
`withheld_count` and the full view pin. The arguments give the origin names.
Omit the focus to see all the withheld IDs. Review the question and its evidence requirements
before adopting the JSON declaration. The command never installs or runs
received code. A replay checks reproducibility on supplied records.
[Use Python directly](../python/inference.md#try-a-different-rule-on-the-same-evidence)
for other layouts.

### Compare with a colleague's reading

Compare two saved support, frequency or ordered studies of the same kind in the same
project. Use `--case ID` for both readings even if the case stayed unresolved.
To compare a received answer with a local one, replace its name with its file,
independently obtained answer pin and original inventory.

```sh
itl ask java/reports --save current
itl questions compare --left-file attempt.json --left-pin "$expected" \
  --left-inventory pool.jsonl current --case 0-5-ask
```

Use the corresponding `--right-file`, `--right-pin` and `--right-inventory` for a
received second answer. With two files this works outside Git. Neither file is
imported. For a local saved name you can also supply its pin or earlier inventory.
Keep the originals and check that both studies use the same meaning for a case ID.

Ordered studies align exact ordered pairs. Reversing a pair removes one and adds
another. Among shared cases, a newly answerable pair and a pair that now disagrees
after previously agreeing are separate changes. Use `--json` for each pair's complete
memberships and the cases whose records, measurements or gaps differ. Try this on
[two revisions of Cargo manifests](../../../.itl/examples/manifests/README.md).

For custom code, export readable copies with `itl python --inference DIR` and `itl python --questions DIR`
into an existing private directory. Use `itl_questions.evaluate(history, definition, arguments)` on a checked ledger.
An explicitly launched program runs with your permissions. Compare a patch with the original on the same history and record its changes separately.

### Did the inputs behind this case change?

Two identical readings can have different dependencies. Add `--upstream`
to find the affected cases, then `--case ID` to trace one. Try this in the
[lockfile project](../../../.itl/examples/lockfile/README.md#what-changed-under-stacker).

```sh
itl ask stack/versions --input early --save before
itl ask stack/versions --save after
itl questions compare before after --upstream
itl questions compare before after --case stacker --upstream
```

Both versions are 0.1.25. Look at the changed links on `cc`.
The later lockfile adds `jobserver` to the inventory. Two other packages
were already in it, but only now have a path to `stacker`.
Arrows run from input to reading. Each source printed beside a changed
record belongs to that record. In the [panel exercise](../../../.itl/examples/readers/README.md#can-another-candidate-change-without-changing-the-assignment)
the changed mark and the final decision appear on different lines.

The roster scan separates cases added or removed from cases whose
starting records changed. For example, in the [jury study](../../../.itl/projects/pelican/jury.md#why-did-the-reading-stay-unresolved)
every pitch adds two records and retains the two it already had.
The scan checks those retained inputs too. Adding or removing a record
can coincide with a change to one that stayed. Reordering refers only
to the relative order of retained IDs.

For matching starts and for the shared part of differing lists, the
scan distinguishes changed inputs from changes to citations alone.
It shows one nearest change per affected case. Use `--case ID` to
inspect paths through added or removed records. Those paths can meet
even if the two lists share no starting ID.
Zero links back means the starting record itself changed. The reading
comparison below it answers a different question. For example, all 160 panel
readings gained new citations, but only one had changed facts behind it.

**Where does recorded evidence end?** Keep `--upstream` on the whole
comparison. The counts for each side show how many cases reach a gap or
opaque record, even beyond the nearest change. Each case counts once per
side and kind. A case can reach both kinds and still appear under
`unchanged` if the same uncertainty remains. A missing field on an
ordinary record does not stop the walk.

With `--json`, read the four case lists under `upstream.stops`. For example,
`upstream.stops.before.gap` lists the cases reaching a gap on the left.
Use `--upstream --case ID --json` to locate the records in
`case.upstream.before.stops` and `case.upstream.after.stops`. The separate
`--roster` option groups readings and cannot be combined with `--upstream`.

Before reusing a source reading, check both inventories against the
producer's roster, sources, dependency links and rule at each revision.
An empty stop list cannot reveal an omitted link, even if every source ID
is present. In the [review exercise](../../../verification/experiments/tokens-review-recheck/README.md),
`pine` reaches a gap on both sides. Finding the missing input behind
`cedar` still requires the original `needs` lists.

For one record visible on both sides, add `--values-for RECORD` to the case
command. This explicitly prints its changed facts and gap reasons. A missing
key differs from a key with value `null`. Review the output before sharing.
Try the [catalog exercise](../../../.itl/examples/glossary/README.md) to see
the exact change in wording that affected eleven listings.

* Both answers must replay. You can [supply both files outside Git](#compare-with-a-colleagues-reading).
  Check that observation IDs mean the same thing in both inventories.
  A replacement ID leaves one set and enters the other. No identity is inferred.
* Each side starts with the case's records, including duplicates, or the selected
  support group's visible evidence and recorded gaps. A missing case supplies
  no starts. A contextual field read through `matches` contributes a separate
  start. A reference alone never extends a dependency path.
* This examines all recorded dependencies independently of a question's optional
  route filters. Gap and opaque records end a path. Each support view skips its
  own withheld IDs. Switching views or filters can change reachability with
  identical source records. A withdrawal leaves derived observations as recorded.
* With `--json`, the scan gives every case ID under `upstream` and a summary
  of outcome changes under `comparison`. Adding `--case` gives the focused
  report with changed field names, ordered link intervals and shared paths.
  Both include the definitions and replay pins. IDs, sources, labels and
  values can be private. Omit `--upstream` for the full reading comparison.
  Use `--cross`, `--withdraw-each` or `--id` separately.

### What if both the rule and the evidence changed?

Use `--cross` on two saved answers to run each question on each evidence
view. It works with the [same received files](#compare-with-a-colleagues-reading)
even if neither question is still in the checkout. Keep each independent pin.
Try this in the example checkout with two fresh save names.

```sh
setup=20261203-093000-verification-intake-commons-codec-455-la-71fbd946
itl ask java/budget --save registered
itl ask java/attempt --without "$setup" --save cited
itl questions compare registered cited --cross
```

Add `--case ID` using the full ID ending in `strict-hex-1#uniform`. Both
saved answers say covered. Hold the budget reader fixed and hide the
receipt. That same question loses coverage. Hold the attempt reader fixed
and it stays covered. Both readers see the same hypothetical withdrawal.
Nothing was deleted.

The two saved classifications can match even when another combination
disagrees. The report highlights those cases. Check the denominator
for each combination. A missing roster member is outside the comparison
on that side. An unresolved reading is still a member. Each comparison
counts changes only among cases present on both sides of that comparison.

* Support compares states and determined values. The evidence view includes
  all explicit `--without` IDs or the full selection made by `--without-origin`.
  For a sweep pick one view to save first.
  Legacy support answers still replay separately using their earlier semantics.
* Frequency compares expected, unexpected and unresolved. See the
  [zero-exit counterexample](../../../.itl/examples/batches/README.md).
* Ordered studies compare agreement for each shared pair in its declared
  direction. A pair requested by only one question stays separate.
  [Two Cargo revisions](../../../.itl/examples/manifests/README.md) show why the
  raw values still matter. Both frequency and ordered studies report changed
  measurements under each fixed question and changes in requested paths separately.

Both answers must replay with the installed reader. The two additional
calculations read only the checked inventories, using the original resolved
questions, including overrides. If one cannot run on the other's evidence,
the command names the combination and the obstacle. Use ordinary compare
to inspect the two originals. A successful calculation leaves the meaning
of IDs and the suitability of the alternative rule for a reviewer to assess.
[Use the same operation in Python](../python/inference.md#try-two-rules-on-two-histories).

## See which plugins a repository exposes

A repository lists its plugins in `.itl/plugins.toml` at the Git root. These commands read that list from
any subdirectory. They import, start and download nothing. In this checkout try

```sh
itl plugins list
itl plugins check
itl plugins explain harness.pi
itl plugins explain --interface loop-review/v1 --project java --set page_size=4
```

Name a provider by its exact ID, or leave the ID out to use what the project or the repository bound to an
interface. A provider with several interfaces needs `--interface` too. A project's own binding is never passed over for the repository's, even if it is wrong.
`explain` shows the settings with the level each came from, what the provider requires and four separate answers.

| Answer | What `yes` means |
|---|---|
| `registered` | The catalog lists this provider. |
| `capable` | Its manifest provides the interface you asked about. |
| `available` | Always `unknown` here. Whoever runs the provider checks its external requirements. |
| `authorized` | Always `unknown` here. Listing a plugin grants no permission. The host decides. |

All three commands accept `--json` and exit 1 if there is a problem. A broken manifest stops only the providers
that depend on it. A malformed catalog exposes nothing.

### Declare one

The catalog names each interface's contract and each provider's manifest, all as files of the repository.

```toml
schema = "itl-plugins/v1"

[interfaces."word-review/v1"]
contract = "tools/word-review.toml"

[providers."docs.words"]
manifest = "tools/component.toml"

[projects.docs]
bindings = { "word-review/v1" = "docs.words" }
```

A project must be in `.itl/project.toml`. The contract gives the operations and every setting that may be
changed, and the manifest describes one provider.

```toml
schema = "itl-interface/v1"
id = "word-review/v1"
summary = "Count the words of a draft."
operations = ["count"]

[settings.limit]
type = "integer"
summary = "How many entries to show."
default = 12
minimum = 1
```

```toml
schema = "itl-component/v1"
id = "docs.words"
version = "0.1.0"
owner = "docs"
provides = ["word-review/v1"]
public = ["words.count"]
effects = ["read-drafts"]

[[external]]
name = "python"
version = ">=3.11"
for = ["count"]
optional = false
on_missing = "unavailable"
```

- **Settings** go in `[defaults."word-review/v1"]`, `[projects.docs.defaults."word-review/v1"]` or
  `[workflows.NAME.defaults."word-review/v1"]`. Later levels win, and `--set` wins over all of them for one request.
  `levels` in a contract limits who may change a setting. A refused value is reported and never used.
- **`requires`** lists the interfaces a provider needs. Bind a provider to each, or set `host = true` on an
  interface that the application supplies itself. An `[[optional]]` table with `interface` and `for` may stay unbound.
- **`public`** names the entry points for a reader. The application keeps its own map from ID to implementation.
  Keep secrets out of settings, because the answers print them.

### Call one from your program

Run `itl python --plugins DIR` to export the client. `load(root).resolve("docs.words")` gives the answer of
`explain` and raises `PluginError` if there is a problem. To call a provider, bring your own map from ID to code.

```python
from itl_plugins import Implementation, digests, fingerprint, load, record, replay

def words():  # runs only once this provider was selected
    import words
    return {"count": words.count}

mine = {"docs.words": Implementation(words, files=("tools/words.py",))}
chosen = load(root).attach(mine, interface="word-review/v1", project="docs")
answer = chosen.operations["count"](draft, limit=chosen.settings["limit"])
```

### Repeat a call later

Save the call as JSON, with the names of the files it read. Only a digest of the answer is kept.

```python
saved = record(root, chosen, {"draft": "draft.md"}, inputs=digests(root, ["draft.md"]), result=answer)

again = replay(root, saved, mine, interface="word-review/v1")
answer = again.operations["count"](draft, limit=again.settings["limit"])
assert fingerprint(answer) == saved["result"]
```

| Request | What it does |
| --- | --- |
| `inspect` | Lists the gaps between the saved call and today. Loads no provider. |
| `replay` | Loads the recorded provider with its recorded settings. Any gap raises `Gaps` first, and then nothing is loaded. |
| `compare` | Loads the choice you ask for on the recorded inputs, and lists every identity that changed. |

- **A gap** is a changed or missing manifest, contract, code file, dependency or input, or another interface. Each has a
  `kind`, a `name`, both identities and a `reason`. `chosen.report` alone explains a choice. Without the call it has a gap.
- **Today's catalog** has no say in `inspect` and `replay`, so a changed default has no effect.
- **The saved file** is compared with the manifests themselves, so an edited answer cannot leave out what a provider needs. It is
  no signature. Keep the file where only people you trust can write.
- **A file that moved** still counts if its bytes are the same. Pass `moved={"old/path": "new/path"}`.
  With this map, `compare` reports a changed digest once at the new path. A move alone produces no change.
  Without a map the old and new paths are separate identities.
- **External tools** that a provider requires need a version from you, as in `Implementation(words, files, {"jdk": "25"})`.
  Python's own is known. `inspect` lists optional ones without a version under `unchecked`.
- **Effects** other than `read-…` in the manifest are a gap, so none of these requests starts work.
- **What identifies the code** is what you list in `files`. Pass `code=loaded(root)` to `record` to add every module of
  the repository that Python had imported by then. Compare the answer as above to notice an influence that nobody recorded.

## Why did today's run differ?

Try this without a project or model. The demo writes a new private folder.

```sh
itl demo my-first-run
itl inference --offline my-first-run/history
```

Look at **Declared file producers** and **Output bytes**. The last two invocations used different
files even though both commands exited successfully. This is a lead for investigation.
A different producer can supply identical bytes.

Find **First difference in declared inputs**. Read the first source and
role on each side. Positions start at one and count declared context
before files. Any matching tail is set aside. An empty side of the
changed interval can mean a new input appeared before that tail.
This is the wrapper's inventory order. The model might have seen
other inputs in another order. To compare a list of specific pairs,
use [the Python reader](../python/inference.md#where-is-the-first-changed-input).

Now look at **Both**. One input appears on both sides, the original measurements.
The first attempt used the measurements directly. The second used the first attempt's
draft, which explains why that draft also appears under **Second only**. The counts include
earlier steps reached through declared dependencies. Each step counts once per group.
The summary gives the latest ID in journal order for each nonempty group.
If a shared source arrived directly on one side and through an intermediate step
on the other, the summary can show the first hop from that source. It gives priority
to a direct role change, such as a file becoming declared context. To see that example
with **three shared inputs and no unique ones**, try

```sh
itl inference --offline my-first-run/history 00000000000000000000000000000006 0000000000000000000000000000000a
```

The same draft (03) appears as a file and as context. A conversation predecessor
can also be a separate declared dependency, shown as `conversation+uses`.
Tracing stops at a capture gap and treats a pick as one input.
Use the [origins comparison](../python/inference.md#which-inputs-differ) for all the IDs and paths.

To follow the draft forward, copy its ID into this command.

```sh
itl inference --offline my-first-run/history --source 00000000000000000000000000000003
```

Four later attempts declare it directly. In 04 the draft follows a
conversation predecessor. In 06 and 08 it is the first file. In 0a it
is declared context. The check lists each use in order, preserving
separate positions if a source appears twice. It skips selection steps,
reports later attempts with capture gaps as unknown and respects
`--at HEAD`. For multiple sources and programmable results use the
[occurrence query](../python/inference.md#where-does-a-source-appear-directly).

In a Git worktree, put `itl run --instructions AGENTS.md --` before your usual command on two occasions.
With no attempts, `itl inference` offers a first recording command and a separate demo. With one, it shows the recorded origin, files, outcome and capture gaps.
Use a file that exists, or omit `--instructions AGENTS.md`. Include `--output PATH` before `--` to
fingerprint a result on success. Run `itl inference` to compare the last two starts or supply two IDs.
Each wrapper can start a new local session even if the underlying client resumes a conversation.
Only explicitly declared predecessors and inputs count. A client label comes from an executable name.
Model settings, actual provider requests and the agent's reasons remain unknown at this boundary.

Use `--at HEAD` to stop at a saved journal revision. `--json` exports all visible steps instead of a
pair, including picks, failed attempts, hashes and gaps. An experiment pin identifies a local plan.
Keep this inventory private. Even a file hash might identify a short prompt.

For a programmable search and independently replayable reviewer returns, add the
[inference client](../python/inference.md) with `itl python --inference .`.

### Can a source reach the same decision two ways?

The audit (04) lists a draft (03) as a file. Could the original measurements
(01) also have reached the audit another way? Try the same demo journal.

```sh
itl inference --offline my-first-run/history --bypass \
  00000000000000000000000000000001 \
  00000000000000000000000000000003 \
  00000000000000000000000000000004
```

**Through** shows two file links, from measurements to draft to audit.
**Around** shows a file link to the editing session (02), then a conversation
link to the audit. Removing the draft alone would leave that route open.
The journal cannot tell you whether the worker used either input.

In your project run `itl inference --bypass SOURCE HANDOFF TARGET` with three
distinct IDs from the same journal. A comparison that shows an indirect
route suggests these IDs. Keep the same `--offline` and `--at` settings.
Each route shows one shortest path in the declared inputs at that revision.
Tracing stops at a capture gap. The gap count covers the visible journal.
A pick counts as a single input. An absent path leaves unrecorded routes open.
To change the question, [exclude specific link labels](../python/inference.md#which-paths-depend-on-a-particular-label).

### Why did a change reach this attempt?

The native index can show one shortest dependency path. In this example an edit to record 0
reaches a model attempt at 2 through a summary at 1. Holding the summary fixed cuts that path.

```sh
itl inference --stdio <<'EOF'
{"append":[["external",[]],["derived",[0]],["external",[1]]]}
{"plan":{"head":3,"edits":[0],"hold":[]}}
{"explain":{"head":3,"edits":[0],"hold":[],"target":2}}
{"explain":{"head":3,"edits":[0],"hold":[1],"target":2}}
EOF
```

The last two replies are `{"path":[0,1,2]}` and `{"path":[]}`. A held input or a stop can end
a path. Only derived records can extend it after the starting edit. Ties prefer the first
edit in the request, then the newest child at each step. The index follows supplied links.
The path alone cannot establish that the model used a particular detail.

For many targets under the same assumptions, send
`{"routes":{"head":3,"edits":[0],"hold":[],"targets":[1,2]}}`.
One traversal returns `{"parents":[[0,null],[1,0],[2,1]]}`. Each pair gives an observation and
its predecessor. Shared prefixes appear once. An absent target has no path under this cut.

To go backward from two observations, send
`{"origins":{"head":3,"left":1,"right":2,"hold":[]}}`.
The reply is `{"inputs":[[0,1,1],[1,null,2]],"stops":[],"held":[]}`.
Each triple gives an input and its next step toward the left and right targets.
A null means no such path. The search can follow an external result to its recorded
inputs. It stops at opaque and missing records, listed as ID and boundary in `stops`,
and at deliberate cuts, listed by ID in `held`.

To split the paths to 2 around step 1, send
`{"via":{"head":3,"target":2,"handoff":1,"hold":[]}}`.
The reply is `{"inputs":[[0,null,1],[1,2,null]],"stops":[],"held":[]}`.
The first hop column leads to the target without crossing the handoff.
The second leads to the handoff. At the handoff itself follow the first column.
See [the two-route example](../python/inference.md#could-this-information-also-arrive-another-way).

For [many targets sharing a source](../python/inference.md#follow-one-source-to-a-population), send
`{"paths":{"head":3,"source":0,"via":1,"targets":[1,2]}}`.
The reply is `[[1,null,[0,0]],[2,null,[1,0]]]`. Each row gives a node,
its predecessor avoiding the handoff and its predecessor through the handoff.
Each predecessor gives a parent ID and a zero-based dependency position.
At the handoff itself, continue in the avoiding column after following the
through predecessor. Omit `via` for a single path in the first column.
Only paths needed by the targets appear. The source has no predecessor.
These ancestry paths can cross external observations. Opaque and missing
observations expose no incoming links. The optional `exclude_labels` below
keeps original positions.

To check [many handoffs](../python/inference.md#which-sources-can-bypass-a-handoff), send
`{"bypass":{"head":3,"triples":[[0,1,2],[0,2,1]],"hold":[]}}`.
The reply is `[[true,false],[false,true]]`. Each triple names a source, handoff and
target. The first boolean means there is a path through the handoff, the second
that there is a path around it. Both can be true. The IDs within a triple must
be distinct. Send at least one triple and keep held IDs separate from every
handoff and target.

To [exclude specific kinds of evidence](../python/inference.md#which-paths-depend-on-a-particular-label)
from an ancestry question, give each dependency a positive 32-bit label.
For example, continue the stream above with

```json
{"labeled":[["external",[1,0],[7,8]]]}
{"bypass":{"head":4,"triples":[[0,1,3]],"hold":[],"exclude_labels":[8]}}
```

The new record has a link to 1 labeled 7 and a link to 0 labeled 8.
The answer is `[[true,false]]`. Omit `exclude_labels` to get `[[true,true]]`.
Use the same optional field on `via` and `origins`. The caller owns the label
dictionary. The index stores one number per link once labels are in use.
Plain `append` links are always eligible. Each filter lasts one question.

To [see one shortest path](../python/inference.md#how-did-the-source-get-there)
for each true flag, send
`{"bypass":{"head":4,"triples":[[0,1,3]],"hold":[],"witnesses":true}}`.
The same index replies
`[[{"ids":[0,1,3],"labels":[0,7]},{"ids":[0,3],"labels":[8]}]]`.
Each pair lists the path through the handoff first and the path around it
second, with two empty lists for an absent path. Labels follow source-to-target
hop order. Zero denotes a plain append link. Ties prefer the first eligible
link walking back from the target.

To find the [nearest upstream results](../python/inference.md#which-earlier-results-fed-each-request)
for a nonempty list of distinct targets, send
`{"frontier":{"head":3,"targets":[1,2],"hold":[]}}`.
The reply is `{"inputs":[[0],[0]],"stops":[[0,"external"]],"held":[]}`.
Each list in `inputs` follows one target back through derived steps only.
Holding 1 with just 2 as the target gives `{"inputs":[[1]],"stops":[],"held":[1]}`.

To find the [first downstream decisions](../python/inference.md#which-decisions-would-need-new-evidence)
for a nonempty list of distinct sources, send
`{"consumers":{"head":3,"sources":[0,1],"hold":[]}}`.
The reply is `{"consumers":[[2],[2]],"stops":[[2,"external"]],"held":[]}`.
Each list treats one source as a supplied replacement and follows derived steps
to the first stops or holds. Holding 1 with just 0 as the source gives
`{"consumers":[[1]],"stops":[],"held":[1]}`.

To [compare the direct inputs in order](../python/inference.md#did-the-input-order-change),
send `{"align":{"head":3,"pairs":[[1,2]]}}`.
The reply is `[{"left":[0],"right":[1],"positions":[null],"added":[0]}]`.
A nonempty batch returns one result per pair. Positions start at zero. An opaque
or missing target yields a null result for that pair.

Keep one process open for multiple queries. Send one JSON object per line, up to 16 MiB.
Each append row gives a boundary (`derived`, `external`, `opaque` or `gap`) and earlier parent IDs.
IDs start at zero and follow append order. The returned head counts records. An earlier head
restricts a query to that prefix. An invalid frame ends the process.

## Try a review in your browser

Run `itl demo first-review` and open the printed `review.html` path. The demo runs outside a project with no Git, Python, service or account.
Give it a new folder name. It creates only that private folder and its contents.

1. Under **Plan**, choose **Clear** and select **Check citations**. The audit needs the draft to run.
   Only the audit file must match. Add the chart to see what exceeds the budget.
2. Under **Draft**, the summary still says 14 seconds but its bytes changed. Decide where to spend the last unit.
3. Under **Audit**, the citation check recovered. The original reasoning remains open.

The pages follow a fixed synthetic run. Your selections change the proposal on that page.
Use **Save proposal** and **Verify your proposal** to check a choice at that exact stage.
In the demo folder, `itl replay history` verifies the full journal and `itl impact --offline history --export`
exports the workflow. The same [Python client](../python/README.md) can open `History.local("history")`.
Keep the `history` name when moving the example. Remove the demo folder when finished.

### Record your own review

For a real recording use Git supporting `--no-lazy-fetch`. Try this in a Bash shell in any Git worktree.
The subshell uses a separate history. The example writes only to a new private folder.

```sh
(
  set -eu
  mkdir -p "$HOME/.cache/in-the-loop"
  folder=$(mktemp -d "$HOME/.cache/in-the-loop/first-review.XXXXXXXX")
  export XDG_STATE_HOME="$folder/state"
  edit=$(itl id)
  draft=$(itl id)
  audit=$(itl id)
  check=$(itl id)
  verify=$(itl id)
  itl run --once "$edit" -- true
  itl run --once "$draft" --context-from "$edit" --output "$folder/draft" -- sh -c 'echo ready > "$1"' sh "$folder/draft"
  itl run --once "$audit" --context-from "$edit" --input "$draft" "$folder/draft" --output "$folder/audit" -- sh -c 'wc -c < "$1" > "$2"' sh "$folder/draft" "$folder/audit"
  itl run --once "$check" --input "$draft" "$folder/draft" -- grep -q ready "$folder/draft"
  itl run --once "$verify" --input "$audit" "$folder/audit" -- test -s "$folder/audit"
  file=$folder/request.json
  itl impact "$edit" --protect "$check" --protect "$verify" --prepare "$file"
  pin=$(sha256sum "$file" | cut -d' ' -f1)
  echo "{\"$edit\":\"Shared context\",\"$draft\":\"Draft\",\"$audit\":\"Audit\",\"$check\":\"Check the draft\",\"$verify\":\"Check the audit\"}" > "$folder/names.json"
  itl impact --request "$file" "$pin" --budget 2 --html "$folder/review.html" --labels "$folder/names.json"
)
```

Open the printed HTML path. Clear the selection and choose **Check the audit**.
The audit still needs a fresh draft as input. Only the audit file must match to recover that check.
If the draft also matches, its own check could recover too. Choose **Check the draft** alone to see what one unit buys.
The page works offline. **Save proposal** downloads a choice for [independent replay](#check-a-returned-proposal).

## Use the same binary from Python

In a directory where you want to keep a script, run `itl python .` once.
It writes one new file, `itl.py`, and refuses to overwrite an existing path.
Python 3.11 or later and this binary on `PATH` are enough. You can leave the checkout after installation.
Try this in that directory, even without a Git project.

```sh
itl python .
python3 - <<'PY'
from itl import History, Node, Claim

with History([Node("test"), Node("prompt")],
             [Claim("finding", ["test"], ["prompt"])], revision="local") as h:
    change = h.fork(["prompt"]).verify()
    print(change.status("finding"), change.reusable("finding"))
PY
```

The finding reopens. The test remains usable. See [Python queries](../python/README.md) to follow the path, try a different selection or check a proposal offline.
For an actual project, record a first invocation there with `itl run -- true` before using `History.local()`.
The client opens the project in the process's working directory. The script and its module can live elsewhere.

## What would changing these instructions disturb?

In an existing Git project, choose a file you are comfortable fingerprinting.
Replace `AGENTS.md` below with that file. No agent account is needed.

```sh
itl run --instructions AGENTS.md -- true
itl impact --instructions AGENTS.md
```

The second command asks what would need fresh support if you changed those exact instruction bytes.
You should see one matching start on a fresh history.
Replace `true` with your normal command to record a real attempt.
The query finds **every** start with the same observed fingerprint, even in other sessions or under another file name.
It follows declared dependencies through later invocations and picks.
It never guesses which commands read the file. Even the stand-in `true` counts as a match.

Already changed the file? Use `itl replay` to find an earlier invocation and run `itl impact --instructions-of ID`.
Add `--at HEAD` to use just the observations visible at a saved journal revision.
With `--offline DIRECTORY` the invocation form needs neither the project nor the original file.
With `--json`, `instructions.matched` contains all matching invocation IDs.
`first` lists just those with no earlier change on their path.
Check `instructions.unobserved` for starts without a fingerprint. An empty match establishes no protection.
The workflow export leaves out instruction fingerprints.

## Compare two attempts

Start in the project you want to inspect.

```sh
itl log
itl run -- codex
itl replay
```

The first command reads up to ten recent commits and shows any linked sessions. An unobserved commit has no session evidence.
The second invokes your actual program. Substitute any foreground command. Each run prints a session, invocation and agent ID on standard error.
Use `itl run --session ID -- codex` for another invocation of that client in the same local session.
Use `--agent ID` instead to start a new session for a known participant.
These IDs label your local observations. They don't resume the provider's internal conversation.

To see whether two attempts started with the same instructions, explicitly select a file before each attempt.
For a demo without a model, use an existing file and any two local commands.

```sh
itl run --instructions AGENTS.md -- true
itl run --instructions AGENTS.md -- false
itl compare
```

The second command deliberately exits 1. Repeat after a normal edit to the file to see the fingerprint change.
`compare` checks the latest two starts in journal order, or give two invocation IDs as `itl compare FROM TO`.
It reports changes to the selected bytes, initial HEAD, recognized client and exit outcome.
Different fingerprints are a reason to inspect the instructions. A matching fingerprint leaves open which context was loaded, what the model understood and why behavior changed.
The comparison has no transcript, model configuration or other dirty file contents.

## Give an attempt a name before launch

For a script or agent, `itl id` prints one random 32-digit lowercase hex ID.
It reads no project and writes no reservation. Save the ID with the work request **before** starting it.
Use the same ID for every retry of that request.

```sh
attempt=$(itl id)
itl run --once "$attempt" -- true
itl run --uses "$attempt" -- true
itl impact "$attempt"
```

The first `--once` call must record a new start before it can launch.
Repeating that line in the same intact local history skips the child and exits 2.
Standard error gives the earlier outcome if known. No previous stdout, exit code or file is returned as a fresh result.
Any prior use of the ID as a record blocks launch, including a pending invocation, a failed launch or a pick.
A storage error before the reservation also stops launch. Gaps in optional file observations can still be recorded.
The command after a new reservation runs with ordinary streams and exit behavior.

If an acknowledgement is lost, inspect `itl replay` or the `steps` in `itl impact --export`.
Recovery can finish recording a start even if the process stopped **before** launching the child.
An unconfirmed completion leaves both launch and outcome uncertain.
Check the destination before considering another attempt. A new ID bypasses the prior reservation.
The ID is your label. The recorder cannot establish that two commands have the same arguments or intent.

The guard needs one [intact journal](../local/README.md#storage-contract) and cooperating writers.
Changing the state directory, moving or replacing the worktree, restoring an older copy, deleting history or switching hosts can lose the reservation.
A local launch record provides no guarantee about external effects or retries inside the child.

## What if we started a separate conversation?

Use `--context-from ID` for the **previous turn** when a command continues work with earlier context.
Here three stand-ins model requesting a result, switching projects, then returning to cite it.

```sh
ask=$(itl id)
other=$(itl id)
cite=$(itl id)
itl run --once "$ask" -- true
itl run --once "$other" --context-from "$ask" -- true
itl run --once "$cite" --context-from "$other" --uses "$ask" -- true
itl impact "$other" --protect "$cite"
```

The citation needs new support through the conversation. Its separate request still stands.
To check the effect of putting the middle turn in another conversation, use the
[Python query](../python/README.md#follow-a-recorded-conversation) with these same IDs.

* Name one previous invocation that exited or was signalled. A pending start, failed launch, pick or unknown ID stops launch.
  With this flag the start and its dependency must be recorded before the command can run. Optional file observations can still have gaps.
* Use `--uses ID` as well when a separate dependency on that result must survive starting fresh.
  Use `--input ID FILE` as well when just the file must survive. A split keeps every such input.
* Several commands can branch from the same previous turn. Each names its own predecessor, regardless of session labels or intervening work.
  This is a declaration. It starts no provider session and gives no evidence of what a model actually saw.

### Find the fewest fresh starts

In a history with declared conversation links, `itl impact EDIT --protect ID` also checks where to start fresh in future runs.
In the example above, starting fresh for the citation removes the path from the middle turn.
The separate request input stays. Adding `--uses "$other"` to the citation would make separation impossible.

This recommendation prices each allowed fresh start at one. Every name is a turn whose conversation input would be removed.
The tool counts how many recorded outcomes need fresh support to adopt that change.
When no set works, it traces a dependency that survives **every** allowed fresh start.
File matches answer a separate question about support on the historical workflow.

For ID and instruction edits without replacements, the JSON field `protection.isolation` gives `minimum` and `adoption`.
Both are null on failure. An empty minimum means no change is needed.
When a cheapest split keeps an input that would change, the solver looks for an equal-price split that avoids the conflict.
The optional `blocked` field shows the initial starts, the blocked turn and its input.
Always check preparation. A structural minimum can still fail the dependency guard.
`exposed` lists the outcomes reachable after the minimum, or after every allowed start on failure.
The original `incomplete` list still applies. A break in a conversation cannot fill a gap in evidence.
See [unequal costs and returned receipts](../python/README.md#where-should-we-start-fresh).

### Check the plan before launch

Using the three commands [above](#what-if-we-started-a-separate-conversation), prepare an experiment.
This writes a new private file and prints its SHA-256 and the attempt ID for the citation.
It leaves the journal untouched.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
folder=$(mktemp -d "$HOME/.cache/in-the-loop/request.XXXXXXXX")
file=$folder/request.json
itl impact "$other" --protect "$cite" --prepare "$file"
```

Save the two printed values as `pin` and `attempt`. Keep the pin separately from any copy you send.
Inspect the proposed inputs before deciding to run the command.

```sh
itl impact --request "$file" "$pin" --status
itl run --request "$file" "$pin" --once "$attempt" --uses "$ask" -- true
itl impact --request "$file" "$pin"
```

Try omitting `--uses "$ask"` **before** the valid run. The recorder refuses the launch and leaves the attempt unused.
After a valid start the ID stays spent even if the process fails. The comparison requires a matching request at every start.
A successful comparison here still leaves the original citation open. Neither citation supplied a file.

* Repeat `--protect` for several outcomes. Add [file handoffs](#what-if-starting-fresh-discards-a-useful-file) with
  `--handoff TURN PRODUCER` at preparation. Use `--at HEAD` or `--offline DIRECTORY` to prepare or review at a saved boundary.
  The [Python client](../python/README.md#prepare-one-experiment-for-another-worker) can assign prices and build the argument list for each attempt.
* With `--json`, preparation returns `request`, `parent` and `starts`. Each start lists the original turn, new attempt,
  previous context, required uses and file producers, and whether to supply instructions and an output path.
  When an earlier turn also starts fresh, use its **new** ID and file. A prerequisite must finish first.
* `--status` distinguishes unrecorded attempts, recorded starts and conflicting IDs. A recorded start with no outcome is uncertain.
  Check the destination before doing anything else. `waiting_for` lists requested prerequisites without the needed observations.
  Status uses only recorded observations and grants no permission. A conflict stops further launches for this request.
  The interim counts include every proposed split, even before the first launch.
  A returned match can restore a check while other work is still pending. JSON `interim` contains the original total
  and IDs of reopened, incomplete and restored outcomes. It is null on a conflicting attempt.
* To check request bytes from a pipe, use `itl impact --request-stdin "$pin" --status < "$file"`.
  Send the exact bytes, without an extra newline. A launch still requires a separate request file.
* Use a separate new output path per attempt. Existing paths, including dangling links, are refused.
  A successful command that omits the promised file leaves a gap. Stable, trusted paths are required throughout.
  An instruction fingerprint and input checks cannot establish what a command read or who wrote a file.
* The request contains IDs, the parent head and prices. It carries no command, arguments, paths or permission to act.
  Run only a command you chose. The guard checks local declarations and the request pin within [one intact history](#give-an-attempt-a-name-before-launch).
  A new local session cannot establish isolation inside another service.

### Recover after a failed prerequisite

Check the original request before issuing any more work.

```sh
itl impact --request "$file" "$pin" --status
itl impact --request "$file" "$pin" --successor "$new_file" --json
```

If a comparison exits 17 without its promised file, an audit that needs that file is `blocked`.
The status names the failed attempt in `blocked_by`. A recorded start without a completion remains uncertain.
Reconcile any unconfirmed effects, gaps or outstanding work first.
The second command prepares a separate request. It executes nothing.
It accepts an original v1 fresh request with a confirmed failed prerequisite and only verified successes or blocked work alongside the failures.
The v2 successor pins that original request and observation head.
It carries independent successes forward and assigns fresh IDs to failed and blocked turns.
Use the new pin, request and IDs for those turns. The recorder checks declarations and actual input bytes again.
Repeated preparation from the same original cannot issue another set of IDs.
The old request still reports the failure. This is one explicit recovery step for a local experiment.

### Check a file experiment

For alternative methods selected under a shared budget, [prepare a supply request in Python](../python/README.md#check-a-chosen-method-before-launch).
Use the same commands to inspect progress or run an authorized method.

```sh
itl impact --request "$file" "$pin" --status
itl run --request "$file" "$pin" --once "$attempt" --input "$producer" "$input" --output "$new" -- cp "$input" "$new"
```

The example launch needs a method with one file input. Follow the flags shown for your attempt.
A wrong dependency, role, file or selected instruction digest stops launch before reservation.
Use a distinct new output path per attempt and keep it private through completion.
A prior use of any requested ID outside this request blocks the batch.

Status distinguishes `unrecorded`, `pending`, `failed`, `incomplete`, `complete` and `conflict`.
Only an unrecorded ID in a conflict-free request can launch. Reconcile any pending work with the destination.
A complete return has an observed file. Use the original allocation in Python to check which claims it supports.
The CLI checks launch conditions and the request pin. It treats the allocation digest as an opaque reference.
The fresh-start planner's `--budget` and `--choice` options apply only to fresh-start requests.

### What should we run next?

Ask before the first launch and again as results arrive. Give the number of units **left to spend**.
Each new attempt uses its original price, one unit for a request prepared in the CLI.

```sh
itl impact --request "$file" "$pin" --budget 2
itl impact --request "$file" "$pin" --budget 2 --status --json
```

The first line of the review counts what has support today. The proposal then shows how many more
protected outcomes could regain support if the required files match. A direct use of a decision,
like the citation above, remains open even with an unlimited budget. A file-only check can recover.

* **Consider next** lists selected attempts whose prerequisites have returned. **After prerequisites**
  lists the remaining selected work. Check the inputs with `--status` and decide separately whether to run anything.
* A prerequisite counts once across all checks. Its file may differ if a later check needs only the downstream output to match.
  A missing required file or an unconfirmed attempt blocks that path. Never repeat a recorded attempt.
* JSON `proposal` uses original turn IDs. Look up the corresponding invocation IDs in `starts`.
  The [Python client](../python/README.md#which-experiments-fit-the-remaining-budget) can verify the proposal and each price point offline.
  A conflicting ID leaves both `interim` and `proposal` null.

### Check a returned proposal

Use a request and pin you already trust. Record the head, choose a budget, and keep all three values independently of the recipient.

```sh
head=$(itl impact --head)
itl impact --request "$file" "$pin" --at "$head" --budget 4 --html review.html
# After the reviewer saves a proposal in the browser
itl impact --request "$file" "$pin" --at "$head" --budget 4 --choice experiment-choice.json
```

Add `--offline DIRECTORY` to read a saved journal. Use `--json` for both the checked `choice` and the original best `proposal`.
An older choice belongs to its original head. Check the latest status before considering any launch.

The HTML file is created privately and must have a new name. It contains protected outcome IDs, edits,
planned turns and attempt IDs, dependencies needed for the comparison, prices, aggregate counts and pins.
Optional `--labels FILE` takes a JSON object mapping original turn, edit or protected IDs to display names
of up to 120 printable characters. Those names appear in the HTML. Keep the page private.
The page carries no commands, local file paths, handoff files or journal. It displays a projection.
Independent verification requires the original pinned request and access to the journal.

The returned JSON contains the chosen goals, costs, IDs, remaining budget and pins.
The author checks the inputs, eligibility, shared prices, required matches and possible gains again.
Neither the page nor the return identifies the sender or grants permission.

### Did the fresh start keep the required inputs?

After the three commands above, keep the request and leave out the middle turn.
Save the journal head **before** trying the change. Start a new invocation with the same explicit use.

```sh
parent=$(itl impact --head)
new=$(itl id)
itl run --once "$new" --uses "$ask" -- true
itl impact "$other" --protect "$cite" --fresh "$cite" "$new" --since "$parent"
```

Look for **declarations match** and **independent**. The old citation still needs fresh support.
Both processes exited successfully, but neither supplied an output for comparison.
Repeat without `--uses "$ask"` under another new ID to see the missing dependency.

Use `--fresh TURN ATTEMPT` once per proposed start, naming distinct later attempts.
This checks the turns you name. To require the entire minimum from a particular question, use
[the Python comparison](../python/README.md#did-the-new-runs-follow-the-plan).
Include the original edit IDs. Omitting them checks adoption alone.
A fresh start removes just the conversation input and keeps every other declared use, including file inputs.
If one retried turn depends on another, supply the new producer to the new consumer.
A missing or changed instruction fingerprint counts as a difference if either attempt selected a file.
Without either fingerprint, instructions stay unobserved.

Only a matching declaration with complete evidence independent of the edits and old turns can offer output bytes.
An independent attempt can produce different bytes. A matching file can restore a consumer that depends only on those bytes.
An unexpected helper, different instructions or another conversation blocks that offer even if the bytes match.
To ask just about the files, use `--match`.
No declaration establishes what the program read, its arguments, the environment, the Git tree or a provider's context.
The original outcomes remain the denominator. Inspect `trial.fresh` and `trial.restored` in `--json` for the details.

### What if starting fresh discards a useful file?

Suppose the original reviewer used a measurement file. A new reviewer needs those measurements,
but should be independent of the earlier interpretation.
`itl impact EDIT --protect RESULT` lists the number of available files per proposed start and one example where available.
In JSON, look under `protection.isolation.handoffs`. Use the [Python query](../python/README.md#which-files-can-we-carry-into-a-fresh-start)
to find files that can safely cross this boundary. Declare the extra file with `--input` when running the new command.
Check it against the proposed handoff by naming the original turn and the file's producer.

```sh
itl impact "$edit" --fresh "$turn" "$attempt" --handoff "$turn" "$producer" --since "$parent"
```

Use one `--handoff` per additional file. Keep any other declared dependencies.
A handoff must come from the removed context, remain complete and be unaffected by both the edit and adopting the split.
Omitting a required input or substituting a new producer shows a difference even when the output matches.
Changing the measurement itself can rule out a handoff that works when editing only the interpretation.

## What would a different setup change?

Try this with a local file you are comfortable fingerprinting.
The commands below write a scratch file. Run them in one shell from any Git worktree.
Save each setup ID before launching it.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
demo=$(mktemp -d "$HOME/.cache/in-the-loop/impact.XXXXXXXX")
SETUP=$(itl id)
itl run --once "$SETUP" --output "$demo/data" -- sh -c 'echo ready > "$1"' sh "$demo/data"
CHECK=$(itl id)
REVIEW=$(itl id)
itl run --once "$CHECK" --input "$SETUP" "$demo/data" -- grep -q ready "$demo/data"
itl run --once "$REVIEW" --uses "$SETUP" -- true
parent=$(itl impact --head)
itl impact "$SETUP" --at "$parent"
OTHER=$(itl id)
itl run --once "$OTHER" --output "$demo/data" -- sh -c 'printf "ready\n" > "$1"' sh "$demo/data"
itl impact "$SETUP" --replace "$OTHER" --since "$parent"
```

The first comparison reopens setup and both consumers.
The replacement supplies identical bytes. The check can keep its result under the declared dependency.
The stand-in reviewer still depends on the original setup context.
The comparison counts the original three outcomes. The new setup supplies evidence for them.
A mixed consumer with both edges also reopens.
Change the bytes in the replacement to see the check reopen too.

* `--uses ID` declares a dependency on an earlier completed invocation or a pick’s selection value. Session labels never imply an edge.
* `--output FILE` observes one fingerprint after a successful exit. The file can predate the command.
* `--input ID FILE` observes those bytes again before launch and declares that only those bytes from that producer matter.
  Repeat input flags for more dependencies. Keep files stable during execution.
  The harness cannot prove who wrote or read a file, what else was visible or whether the declaration was complete.
  A missing or mismatched input records a gap. A recorder outage can leave an entire invocation outside the history.

Use `itl impact A B` for simultaneous edits or `itl impact A --replace B` for one observed alternative.
Add `--json` for the revision, first changes, affected and incomplete invocations, direct reasons and matching transfers.
With `--offline DIRECTORY` the same query reads a copied journal without Git.
`itl impact --export` writes the private invocation projection to standard output.
Historical queries execute no workers. A matching output can only preserve consumers reached through those bytes.
An alternative needs its own complete history independent of the proposed change.
For repeated forks, protections and offline comparison receipts, use the [Python client](../python/README.md).

### What if the edit is earlier than the file?

A change to a review can reach a draft and then a file checker.
The output to compare belongs to the draft. Supply both invocation IDs with `--match`.
Here a different drafting process supplies the same bytes without reading the earlier review.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
demo=$(mktemp -d "$HOME/.cache/in-the-loop/draft.XXXXXXXX")
review=$(itl id)
draft=$(itl id)
check=$(itl id)
other=$(itl id)
itl run --once "$review" -- true
itl run --once "$draft" --uses "$review" --output "$demo/a" -- sh -c 'echo ready > "$1"' sh "$demo/a"
itl run --once "$check" --input "$draft" "$demo/a" -- grep -q ready "$demo/a"
parent=$(itl impact --head)
itl run --once "$other" --output "$demo/b" -- sh -c 'echo ready > "$1"' sh "$demo/b"
itl impact "$review" --match "$draft" "$other" --since "$parent" --protect "$check"
```

The checker regains support. The review and original draft stay open.
Repeat `--match PRODUCER OTHER` to check several files on a single branch. The same observation can supply several matches.
With `--since`, every producer must belong to the parent and every alternative must be new.
Without it, both sides come from the selected head. You can select edits by ID or use the instruction query on the parent.
`itl impact A --replace B` is shorthand for `itl impact A --match A B`. Do not mix the two forms.
Each original file must intercept a changed path. A redundant match, repeated producer, unobserved file or circular justification stops the comparison.
Different bytes are reported and grant no transfer. The caller still has to verify that each new command implemented the proposed experiment.

## Can I still defend one result?

Save IDs up front with `itl id` and use `--once` to record them. Or find an existing invocation or pick in `itl replay`.
Add `--protect` for each outcome you care about. After the setup example, try

```sh
itl impact --protect "$CHECK" --at "$parent"
itl impact "$SETUP" --protect "$CHECK" --at "$parent"
itl impact "$SETUP" --protect "$CHECK" --protect "$REVIEW" --at "$parent"
itl impact "$SETUP" --protect "$CHECK" --replace "$OTHER" --since "$parent"
```

The first question traces the recorded inputs of the check without proposing any edit.
The answer includes file digests on declared file edges, context IDs and the candidates visible at each pick.
A candidate still pending at that choice contributes its start only, unless another path needs its result.
The JSON field `protection.evidence` contains these steps in start order.

Editing setup asks for one independent match of the setup file.
Adding the review shows why every file could match and the reviewer would still need support.
The final command checks an observed replacement on the original outcomes.
The focused answer names one shortest graph path from each first change and each missing observation.
Each path lists the IDs in order and labels the links as file bytes, candidate observations or context.
An outcome can be reopened and incomplete at the same time. The wider totals still include every original outcome.

For edits by ID or instruction fingerprint, the forecast also reports the smallest number of matching files
that could preserve all selected outcomes. This assumes independent supply at every affected, complete invocation output,
each priced at one. Picks have no independent output of their own. An edit that bypasses all those files or a gap
can rule out full protection. Check feasibility before running anything.
For observed replacements and changes to selection rules, the focused answer describes the resulting support directly.

Use `--json` for the full impact plus `protection.outcomes`. When present, `protection.experiments.minimum`
is a list of producer IDs, empty if support holds already and null when no set suffices.
`gains` pairs each helpful producer with the number of selected outcomes its matching output alone could restore.
For unequal prices and [several proposals](../python/README.md#compare-experiments-across-proposals), use the Python client.

### What could one more matching file protect?

Use the setup and check above, or any recorded edit. Try the same question before and after a return.

```sh
itl impact "$SETUP" --at "$parent" --file-budget 1
itl impact "$SETUP" --replace "$OTHER" --since "$parent" --file-budget 1
```

Before the return, matching the setup file could restore the check. The separate review uses the invocation
itself and stays open. Once the replacement supplies matching bytes, the check has support.
The same allowance then buys no additional support for these three outcomes.

The search considers every original outcome by default. Repeat `--protect ID` to focus on selected outcomes.
Each affected, complete invocation output is one possible experiment priced at one, including another
independent source for a file that differed. A pick has no separate file to offer.
The first lines show what has support today and the most additional outcomes that could recover
if the selected files matched. The search can recommend two files that help only in combination.
Failure to fit the search limits yields no certified answer. Try fewer protected outcomes or a lower cap.

With `--json`, `file_plan.outputs` names the original producers. `file_plan.potential` lists possible
additional recoveries and `curve` gives each improvement as a pair of file count and possible gain.
Missing observations stay incomplete. No files are read from the project to check output equality.

Use [named procedures](../python/README.md#which-way-of-rebuilding-a-file-would-help) when prices or required inputs differ.
To plan actual outstanding starts on a pinned request, [set the remaining launch budget](#what-should-we-run-next).

## Which result would we have chosen?

Suppose two checks reported success. One finished first, the other has priority.
Run these commands after the two setups above, with both producing identical bytes.

```sh
PICK=$(itl pick "$OTHER" "$SETUP")
itl run --uses "$PICK" -- true
itl run --input "$PICK" "$demo/data" -- grep -q ready "$demo/data"
itl impact --order listed
```

The default `earliest` rule selects the first successful completion visible in the journal, here `SETUP`.
The pick ID on standard output names that decision. Standard error shows the selected invocation.
The two consumers declare different promises. The first relies on which invocation won.
The second relies only on the file bytes.
The proposed `listed` rule prefers `OTHER` because it occurs first in the list.
The choice and the first consumer reopen. With matching bytes the file check keeps its support.
Try `itl impact "$OTHER"` to see why even an unselected candidate can matter.

* `itl pick A B ... [--order earliest|listed]` records a decision among up to 4,095 distinct earlier starts.
  Only observed exit zero qualifies. A pending invocation is visible as pending even if it completes a moment later.
  Co-committed successes tie under `earliest`. Empty and tied decisions are recorded and exit 1.
  This rule orders local observations. It cannot tell which worker actually finished first.
* Use `--json` for the decision ID, visible prefix, ordered candidates, statuses and winner.
  For a retry choose a fresh 32-digit lowercase hex `--id ID` on the first call and keep it.
  The same list and rule return the original decision even after more work arrives.
  A new ID makes a new decision. No pick launches a command.
* `--uses PICK` covers the selection value, including the identity of the winner.
  If your program also reads policy metadata, name the pick itself as an edit with `itl impact "$PICK"`.
  Matching selection values cannot establish reuse of the entire JSON record.
  `--input PICK FILE` requires the winner’s observed output.
* `itl impact --order earliest|listed` changes the rule for every recorded choice while holding the visible inputs fixed.
  It reports a later choice as unresolved if an earlier change reaches its inputs.
  A matching file can restore the inputs to another choice. The reader follows these matches through subsequent choices.
  Any dependency on a changed selection identity still requires fresh support, including a mixed file and identity input.
  Picks count as outcomes alongside invocations. The reader reports capture gaps independently of changes.

## What if we waited?

A pick can see a running command. To try it, use two terminals in the same project.
In the first terminal run this command and leave it waiting for input.

```sh
itl run -- sh -c 'read answer'
```

In the other terminal set `SLOW` to the invocation ID from the first.
Select by list priority and let a second command depend on the choice.

```sh
FAST=$(itl id)
itl run --once "$FAST" -- true
PICK=$(itl pick "$SLOW" "$FAST" --order listed)
itl run --uses "$PICK" -- true
before=$(itl impact --head)
itl impact --wait "$PICK" "$SLOW"
```

At this point the proposed wait has no known answer. Press Enter in the first terminal.
Back in the second terminal compare the same question at two saved revisions.

```sh
after=$(itl impact --head)
itl impact --wait "$PICK" "$SLOW" --at "$before"
itl impact --wait "$PICK" "$SLOW" --at "$after"
itl impact --wait-all --order earliest --at "$after"
```

Waiting for the preferred success changes the winner and reopens the consumer.
Choosing the earliest success keeps the original winner. Neither query waits in real time or runs any commands.

* Repeat `--wait PICK ID` for distinct picks. Each target must be pending in that recorded pick.
  The proposed decision sees every listed completion through the target's journal group, even when the target failed.
  Later results stay pending for that choice. A missing target completion leaves the choice unresolved.
* `--wait-all` applies one policy to every choice. Wait until **all** its candidates finish.
  Any `--order` override also applies to every choice. The default preserves each pick's recorded rule.
* The comparison counts the outcomes at the selected head. The original picks stay intact.
  It holds starts, completions and declared inputs fixed. It cannot say whether delaying a choice would have
  changed a worker's environment, caused a timeout or left the rest of the schedule possible.
  A consumer that depends on timing needs a separate check.

## Return to an earlier question

Save `itl impact --head` before running an experiment. Keep this pin independently of the journal.
`--at HEAD` reads exactly that revision, including commands that were still running.
`--since PARENT` with `--replace` or `--match` asks how a later observation changes support for the original outcomes.
It follows the new invocation's declared dependencies, leaving unrelated new work and late completions out of the comparison.
Both pins must be full journal heads in one verified history. A replacement must have started after the parent.
To reproduce a trial after more work arrives, use both pins.

```sh
end=$(itl impact --head)
itl impact "$SETUP" --replace "$OTHER" --since "$parent" --at "$end" --json
```

`trial.before` lists the original reopened outcomes. `trial.restored` lists every one that now has support, including indirect consumers.
A reopened outcome that becomes unknown still lacks evidence. It never counts as restored.
A later gap in a previously completed step, dependence on a late completion or dependence on the edited invocation prevents transfer.
The choice of which experiment to compare is yours. The journal establishes the order of observations and the captured bytes.
It cannot attest that the command implemented your proposed change.

## Connect a session to work

After reviewing the changes, supply the session ID printed by the harness.

```sh
itl link SESSION HEAD
itl why HEAD
itl log
itl withdraw ASSERTION
```

Use a commit ID, `HEAD~N`, `HEAD^N` or a saved colocated revision like `jj:@-`. A unique prefix of at least seven hexadecimal digits works too.
The link covers the session. The report includes later invocations in it as context.
Repeat the same link safely or add other sessions. Withdrawal by assertion ID keeps the original evidence.
A concurrent commit, the state of HEAD and a successful command alone never establish a contribution.
History retains the original full object ID after a rebase. Even if Git prunes
the object, `itl why FULL_ID` can show its recorded history with a warning.
Resolving `HEAD` and looking up a committed file still require the local object.

## Replay, privacy and removal

`itl replay` rebuilds the view from verified local frames. It runs no commands.
`itl path` prints the private directory for this worktree.
`itl replay DIRECTORY` works outside a repository, including on a private copy retaining the original directory name and permissions.
Use `itl snapshot` to save a complete private copy even while other commands are running.
Choose an existing owner-only directory outside the project and local state, with no symlinks in the path.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
folder=$(mktemp -d "$HOME/.cache/in-the-loop/review.XXXXXXXX")
head=$(itl impact --head)
copy=$(itl snapshot "$folder" --at "$head")
itl replay "$copy"
itl impact --head --offline "$copy"
```

The last command should print the saved head. Keep that value separately.
The snapshot prints its path on standard output and its head on standard error.
Here `--at` **requires the current head** when the snapshot starts. If the journal
already advanced, the command refuses. New recordings can continue while ITL
copies the files. They stay out of the snapshot. Keep the source in place until copying finishes.
Omit it to take the latest complete journal. A running command can still lack an outcome.
Use a fresh destination for each copy. To review an earlier question, pass its original `--since` and `--at` pins to
`itl impact` with `--offline "$copy"`.

**Keep the copy private.** It contains every recorded session, including unrelated observations and file fingerprints.
For a narrower disclosure, run `itl python --share .` beside `itl.py` and [share one question](../python/README.md#send-one-question-without-sending-your-history).
The [local store](../local/README.md) describes what a head check covers and how interrupted recordings behave.

### Read an older copy with missing attachments

Some older copies contain only `events` and `tip`. Try `itl sessions --offline "$copy"`,
then `itl show 1 --offline "$copy"`. You can still follow process outcomes,
declared handoffs and whole-session assertions. The text views mark incomplete
history. For a step with a missing detail, ITL hides that step's links and
suggestions because the missing file could contain a withdrawal. Other
steps keep their verified links. A missing application file makes `show`
omit the tool, application and reaction sections together.

Use `itl replay "$copy"` to identify the first missing file. If the original
history still exists, take a new snapshot and open it at the original
head with `--at`. Replay, new snapshots and JSON reports require the files
they read. A digest mismatch still stops the reader.

### Wait less for the disk

At first each payload of an event has a file of its own, and a write waits for the disk five times. After
`itl history upgrade`, all new payloads of this worktree go into one file, and a write waits only once. On a slow disk it
takes a quarter of the time.

```sh
itl history
itl history upgrade
```

- Programs that add events at the same time [write together](../local/README.md#many-programs-that-write-at-once). Until
  then each waits for all others.
- **Update every program that uses this worktree first**, also the one in the hooks. An older `itl` refuses the history
  from then on, and its error says `this history needs a newer itl`.
- IDs, heads and answers stay the same, and `itl` checks the whole history before it changes anything.
- `itl history downgrade` goes back. It gives each payload its own file again. Until then a snapshot needs the newer `itl` too.

[What is in the files](../local/README.md#the-second-format), and what a power cut can do to them.

### Compress what is old

After the upgrade, `itl history pack` compresses all but the newest part of the history. Our longest one went from 131 MB on
the disk to 14, and every answer stayed the same.

```sh
itl history pack
itl history pack --free
itl history check
```

- The first command reads back what it has compressed and compares it. The files that it replaces stay until `--free`,
  which checks the compressed parts once more before it removes anything.
- Other programs can go on meanwhile. They wait only for the moment in which new files begin.
- New events are never compressed right away, so a write takes as long as before. Run the command again now and then.
- `check` reads the whole history, or a snapshot if you name its folder, and fails if it finds damage or a missing part. It
  can't tell what was never recorded, who recorded it, or whether somebody who may write there has rewritten the history so
  that it fits again.
- It also compares the files for faster lookups, which follow from the records. If it finds that only those are wrong, it says
  so and still succeeds. It tries to set them aside, so that a later command makes them again. It is no fault if they aren't
  there yet, and in a snapshot `check` doesn't look at them.
- With `--all`, each of these goes through the histories of all your worktrees, also of those that are gone.
  `itl history --json --all` prints an object on each line, and `history` in it is the name of the folder.

### What stays on disk

By default the journal stores IDs, commit ancestry, client category, start time, exit or signal status, gaps and explicit associations.
An optional `--label` is saved verbatim in private storage and snapshots. Keep sensitive text out of labels.
By default the harness passes arguments and standard streams through. With `--tools`, it relays stdout and records selected metadata.
It saves no command line, environment, directory paths, file contents, prompts or transcripts.
Selected file names stay out of history unless you opt in with `--file-names`. They then travel with private snapshots, just like labels.
Every optional file fingerprint is a plain SHA-256. Someone with candidate files can test for a match. Use it only for shareable inputs and outputs.
A missing or unreadable selected file, symlink, non-regular file or file over 1 MiB leaves a gap.
By default a recorder outage prints a warning and lets the child proceed. With `--once`, `--events` or `--context-from`, a new start is required before launch. The same applies to `--tools` unless combined with [`--events-if-available`](#record-a-domain-event). A missing completion stays unknown.
While others write to the same history, `itl run` waits up to 30 seconds for its start and again for its end.
The [adapter contract](../adapters/README.md) describes supported Git versions, jj registration and signal delivery.

Remove the installed command with `cargo uninstall itl` or remove a separately copied binary.
Project state and private history remain in place. Use `itl path` before uninstalling if you want to keep a separate copy.

## Scale the same execution model

```sh
itl swarm
itl swarm 10000 32
```

This runs a [local simulation](../swarm/README.md) on a single thread without launching any agents.
It replays interleaved worker responses, including missing acknowledgements, duplicate replies and retries, and checks recovery for each logical partition.
It uses just the public execution API. The [workspace guide](../guide.md) shows how to change a rule or supply your own application.

Run the [adoption tests](tests/adoption.rs) with `cargo test --manifest-path core/engine/Cargo.toml -p itl --locked`.
They create their own Git project, inspect file bytes and modes, check the existing hook after removal, and use a stand-in executable.
