# OpenCode and Pi offline workers and trials

Only Claude Code, Codex and Antigravity are available for queue dispatch. The
OpenCode and Pi workers use a local fixture provider. They have no live
billing profiles and cannot replace a missing client in an existing binding.
The [terminal recording proposal](../../../docs/opencode-pi-terminal-recording.md)
describes a separate decision. No terminal recorder is installed by these workers.

## Interface and dependencies

The `clients` area owns agent CLI planning ([harness_rule.py](harness_rule.py), [harness_plan.py](harness_plan.py),
[harness_decision.py](harness_decision.py)), turn event decoding and recording ([turn_events.py](turn_events.py),
[turn_recording.py](turn_recording.py)), the rehearsal ledger ([turn_ledger.py](turn_ledger.py),
[harness_execution.py](harness_execution.py)) and the launchers ([agent_client.py](agent_client.py),
[managed_worker.py](managed_worker.py)). All five provider descriptors are declared in [`.itl/plugins.toml`](../../../.itl/plugins.toml)
for `harness-plan/v1` only. Execution and recovery use Python interfaces. Live launches require the configured
client binary and authorization from the operator or queue. Offline planning and rehearsals use Python 3.11 or later and the standard library
(see [test_harness_plan.py](../../../factory/test_harness_plan.py) and [test_turn_ledger.py](../../../factory/test_turn_ledger.py)).

## See what a client declares

All five clients are in the [catalog](../../../.itl/plugins.toml). They declare only [planning](harness-plan.toml).
`itl plugins explain harness.codex` shows what one declares. To see what it would run for a request, ask for a plan.

```sh
python3 -m factory.clients.harness_plan --client codex --model claude-opus-5-6 --effort high --requires queued-role
```

The JSON answer keeps the requested and the effective values, a reason for every change and the model's own family,
which stays the same through another CLI. A refusal gives its reasons and exits 1. `registered`, `capable`, `available`
and `authorized` are separate answers, and the last two stay `unknown`: no tool is looked for and no permission is given.

`agent_client.py` decides every turn and the offline workers theirs, both by [the same rule](harness_rule.py) and [the same
tables](harness_policy.py) as the plan. The words of a refusal are their own, and so is one old case. If a line break follows the effort in
the name of an Antigravity model, as in `gemini-4-carbon-max`, the launcher still lowers the effort, and the plan doesn't. [Saved cases](../../../replays/harness-plans/)
keep what the launcher answered while it had a rule of its own. A new name for a model or another highest effort is no change
of the rule. Edit the tables `MODELS`, `AGY_MODELS` or `AGY_MAX_EFFORT`.

### Keep a plan

Say a brief asks for `claude-opus-5-6` and Codex runs `gpt-6.2-sol` for it. Next month the operator maps that name to
another model. To be able to say later what ran and why, keep the decision.

```sh
python3 -m factory.clients.harness_decision freeze --client codex --model claude-opus-5-6 --effort high > decision.json
python3 -m factory.clients.harness_decision recover decision.json
python3 -m factory.clients.harness_decision compare decision.json
```

- **`freeze`** keeps the request, the plan with its reasons, all tables behind it, the digests of the provider's
  declarations and of the rule, and what `agent_client.py` decided for the same request. A refusal is kept as well.
- **`recover`** gives the original request and its basis and never looks at today's tables. `exact` means that the same
  rule gave the same answer again. If the rule or a declaration has changed since, it runs nothing, gives the plan as it
  was written down, names each difference under `gaps` and exits 2.
- **`compare`** lists what changed and gives three plans: the kept one, today's rule with the kept tables, and today's
  rule with today's tables.
- **Nothing keeps a decision by itself yet**, and a kept one is no permission to start anything. Its digest shows damage.
  It is no signature.

## Rehearse a turn

[`harness_execution.py`](harness_execution.py) starts, resumes, stops and recovers turns **with the stand-ins of this
checkout only**. It runs `agent_client.py` as the loops do, in an environment built from nothing, and has no setting
for a live client. No loop uses it.

| Operation | Claude Code | Codex | Antigravity | OpenCode, Pi |
|---|---|---|---|---|
| `verify` | sources | rendered | sources | sources |
| `start` `resume` `cancel` | no | yes | yes | yes |
| `inspect` `settle` | no | yes | yes | yes |
| `compact` | no | yes | no | yes |
| `recover` | no | records the miss | records the miss | yes |

```python
from factory.clients.harness_execution import Rehearsal

home = Rehearsal("codex", folder)  # an empty folder outside the checkout
first = home.start(session, "Do it.", "claude-opus-5-6", "high").finish()
second = home.resume(session, first["thread"], "Go on.", "claude-opus-5-6", "high").finish()
```

- **An operation that a client lacks is refused** before anything runs. Nothing stands in for it. These are ordinary
  functions outside the plugin catalog, because nobody chooses between implementations of them.
- **`resume` needs the thread that the host recorded.** With a missing, damaged or other binding it starts nothing.
- **`summarize` reads the stream of any client.** A turn is settled by one result at the end of its stream.
  A cut stream is `incomplete`, a second result `ambiguous`.
- **Every turn is in a [ledger](turn_ledger.py) first**, with the plan and what it rests on. Nothing follows a turn until it
  is closed there. See [what an interrupted turn proves](#what-an-interrupted-turn-proves).
- **`recover` starts no client.** An offline worker's records say how a turn ended without its host, and one that was cut
  off stays blocked. For Codex and Antigravity it [records the miss](#after-a-killed-host-or-a-damaged-binding).

### What an interrupted turn proves

Say the host dies in the middle of the night. The next host finds a session with an open turn and asks `settle`, which
reads the launcher's records and starts nothing.

| State | What is known | What may follow |
|---|---|---|
| `unsent` | No client was started for it, or the worker has proof that it sent nothing | The same turn once more, with `turn=found["turn"]` |
| `settled` | Its end is on record. `completion` has the answer, the thread, the tools and the tokens | The next turn. Asking again gives the same answer |
| `running` | Its launcher or client may still be at work | Nothing. Wait, or stop it |
| `uncertain` | It may have arrived, and no end is known | Nothing until `recover`. That gives up on it, and it is never sent again |
| `missed` | Somebody gave up on it | The next turn |
| `damaged` | A record is lost, can't be read or belongs to another request | Nothing. Go on in a new session |

```python
found = home.settle(session)
if found["state"] == "unsent":
    home.start(session, "Do it.", "claude-opus-5-6", "high", turn=found["turn"]).finish()
print(itl_turns.describe(home.history(session)))  # every attempt, and each token once
```

A missing file never proves that a turn wasn't sent, because it can be lost. So once the launcher has marked a turn, it is
never called `unsent`. A client that could not be started therefore holds its session too, as `damaged`.

An offline worker that was cut off with its turn stays `uncertain`, because nobody else can say what it did. That also happens
if OpenCode's worker misses its stop, in about 1 of 100 late stops (VF-219). The launcher
of Codex and Antigravity notes a client's process just after it starts it. If it dies between the two, `recover` and the
launcher's own `reconcile` both refuse, since that client may be running. [A person settles
it](#when-nobody-knows-if-a-client-runs), and `settle` then finds the turn `missed`.

Before and after a change of the launcher, interrupt the stand-ins at each of these points and count. It takes about ten
seconds and exits 1 if a case goes another way.

```sh
python3 -m factory.clients.harness_rehearsal
```

## Explain a kept stream

`agent_client.py` keeps what a client streams. [`turn_events.py`](turn_events.py) turns such a stream of Claude Code, Codex,
Antigravity or an offline worker into [agent turn events](../../../engine/python/turns.md), which say the same for every client.

```python
from factory.clients.turn_events import decode, itl_turns

rows = decode("codex", stream.splitlines(), session="s", number=1, attempt="a1", given=given, end=(0, "success"))
print(itl_turns.describe(itl_turns.explain(rows)))
```

- **`given`** is the record beside the stream (`.given.json`). **`end`** is the exit status and the `subtype` of the
  launcher's result, `MISSED` if the miss was recorded, or nothing if no end is known.
- **It reads and writes nothing else.** The rehearsal uses it, and a launch [if you ask for it](#record-the-turns-of-a-launch).
- **Codex doesn't stream a compaction**, so these attempts say that none was looked for. Antigravity's count of
  what it wrote into a cache is left out, because nobody has confirmed what it covers.
- **Claude Code's running cost isn't used**, because the share of a killed turn may be missing there. Give what the turn
  itself cost as `usd`. If the agent went on after a result, the tokens stay unknown, and only a result of that part ends the turn.
- **A lost turn's tokens** are in the next count of its conversation. The launcher gives them to the next turn alone,
  and the reader names both.

### Record the turns of a launch

The launchers can write the same events into the worktree's journal as a turn runs, beside [what they record
today](../../../llm-dlc/tools/client_events.py). **This is off, and nothing sets it.** Only the operator turns it on for a live client.
Name the clients in the environment of the loop or of `agent_client.py`.

```sh
ITL_AGENT_TURNS=codex,agy itl run --events -- python3 llm-dlc/tools/agent_client.py run --client codex ...
```

It needs the journal of a launch that is observed already (`ITL_EVENT_CLI`). Without one nothing is recorded. The launchers
and the loop keep the variable from the client. What the launcher prints, its records and its costs stay the same. Both records give an attempt
the same name.

| Client | When its events are recorded |
|---|---|
| Codex, Antigravity | As they come, in groups. A compaction of Codex comes from its own log. Without that log the attempt is `partial` |
| OpenCode, Pi | The same, and `compact` is an attempt as well |
| Claude Code | The loop runs it directly. So the attempt is reserved before it, and the rest follows from the stream that the loop kept. That stream counts only if ITL has observed the same bytes for this launch, since the loop writes every turn into one file |

- **Every attempt is reserved first.** Until its end is recorded, a note lies in `agent-sessions/turn-events/SESSION/`.
- **A missed end is recorded by the next turn** of that session. It reads the stream that the launcher kept, adds what the
  journal lacks and settles the attempt as `unknown`. It does the same with the real end if only the journal had failed.
  What it can't find again is marked as missing. That includes Codex's compactions if something else was launched since. An attempt whose host may still run is left alone.
- **A failing journal delays a turn and changes nothing else.** Each call gets five seconds. After one failure the rest of
  the turn is left to the next one, and a line on standard error says so.
- **Not recorded:** a compaction of Codex between two turns. Its tokens are in the next count of the conversation.

[`turn_recording.py`](turn_recording.py) does this, and [its tests](../../../factory/test_turn_recording.py) use made-up clients and a made-up journal.

## Compare session tools offline

Use [Core's Claude and Codex readers](../../../core/engine/python/sessions.md) on supplied root records.
[`session_tools`](session_tools.py) keeps both import names and reads Factory's normalized Codex cuts.
Pass the snapshot and a saved ITL tool report to [`compare`](../../../core/engine/python/itl_sessions.py).
The [worked example](../../../session-restructure.md#try-the-first-comparison) shows a failed command
whose hook saw only that it ended. [Scope and gaps](../../../session-restructure.md#what-the-comparison-proves)
explain when the readers withhold results. No launcher or live capture uses this comparison.

## After a killed host or a damaged binding

`agent_client.py` keeps what a session is bound to in `agent-sessions/SESSION.json`. These rules hold for the turns of the
loops as well as for the rehearsal.

- **A damaged file is an error.** `run`, `compact`, `exists`, `thread`, `binding` and `reconcile` exit 2 and leave the file as
  it is. The feature loop stops before its first turn. Until 2026-12-31 the next turn started a new conversation.
  A dead link counts as damaged, and so does a mark of an open turn that names no process.
- **A turn is marked as open before its client starts.** The mark names both processes by number, start time and boot.
  Until the client's process is noted, `starting` stands in its place. The mark goes when the end is recorded, whether the
  turn answered, failed or was stopped. A client that can't be started leaves none.
- **A compaction of Codex is marked in the same way**, from just before its server starts until that one has ended. Until
  2027-01-01 a turn could start beside it. If its end was missed, the last turn keeps the end that it had.
- **Of two commands that start in the same moment one wins.** Each looks at the session, and then takes it under the lock
  `SESSION.lock` if nothing has changed since. Each use counts up `claims` in the binding, so one that has already ended is seen
  as well. The other exits 2, starts nothing and says that another command was faster. Until
  2027-01-01 a turn and a compaction, or two of either, could both start on a conversation that was already known.
- **While one of them may still run, nothing else uses the conversation.** Until 2026-12-31 a second client could work in it
  beside the first. A process on another host counts as running, since nobody can see from here that it has ended.
- **Once both have ended, the loops go on by themselves.** The next turn records the end as missed. Its `init` event and
  its `.given.json` name the attempt in `after_missed_end`.

- **A lost first turn holds its session.** Until the client names the conversation there is no binding, only
  `first-turn.json` in the session's folder of attempts. If the host is killed that early, the client may or may not have
  worked on the text, so nothing starts until somebody runs `reconcile`. The feature loop stops and says so. Before
  this rule the next start launched a second client beside the first.

To settle a turn without starting another one, use `reconcile`. It says that the end was missed, never what the turn did.
After a lost first turn it binds the conversation if the client had named one. Otherwise it frees the session and keeps the
record as `*.missed.json`. Look at the attempt it names first, because the next turn starts a new conversation.

```sh
python3 llm-dlc/tools/agent_client.py reconcile --client codex --session "$session"
```

### When nobody knows if a client runs

Say the launcher is killed just after it started the client and before it noted the process. The mark still says
`starting`, so a client may be at work that nobody can name. Then `run`, `compact` and `reconcile` refuse, for a first turn
and for a later one. Until 2027-01-01 they took that client for ended and could start a second one beside it. A mark from
before then that names no client is held in the same way.

- **Only a restart of the machine counts as evidence** that the client has ended. After one, the session goes on as after any
  other killed host. That no such process can be found is no evidence, since a client can hide its files from others.
- **Otherwise a person looks.** The message names the attempt, and a process if one can be recognized by its error output or
  its arguments. Look for others with the time of the attempt in mind, and wait for the client or end it.

```sh
fuser -v "${attempt%.jsonl}.stderr"
ps -eo pid,lstart,args | grep -E "codex|agy"
python3 llm-dlc/tools/agent_client.py reconcile --client codex --session "$session" --no-client-runs
```

`--no-client-runs` is your word that none runs, so leave it out of scripts. It is refused while the host, a noted client or a
recognized process is there. It records the end as missed like any other `reconcile`.

If [the events of a launch are recorded](#record-the-turns-of-a-launch), a held session adds none. The turn after it is settled
records the lost attempt as `missed` and `partial`, since nobody saw whether its client started.

## Check the instruction sources

From the assigned checkout, run `python3 llm-dlc/tools/agent_client.py instructions --client CLIENT`.
Match the returned `client` and source digests to the intended checkout before using the result.
All three check the shared `CLAUDE.md` and its operating notes. A missing, empty or unreadable
required source leaves the check incomplete and the command exits nonzero.

- `claude` reports `verification=sources-only`. It reads `CLAUDE.md`, operating notes, skill entry
  files and any project settings. It reports the skill's user-only flag and checks that the settings
  contain a JSON object. It starts no client and makes no claim about loaded skills or active hooks.
- `codex` uses the local prompt renderer to check the root markers, skill links and visibility.
  The separate `projectTextMatches` flag requires the full UTF-8 text of `CLAUDE.md` on consecutive
  lines in one rendered value. It accepts CRLF and ignores surrounding blank lines. The ordinary
  preflight still checks markers. For the [Pairs comparison](../../../verification/experiments/pairs-adoption/README.md#review-the-saved-rehearsals-together)
  the flag must also be true. Two editions can share both markers.
- `agy` reports `verification=sources-only`. It checks `GEMINI.md`, its references to both
  shared files, skill links, hooks and exclusions in the checkout. The same problems stop the
  Antigravity preflight before a managed worker starts.

An existing conversation can still have older instructions. At a [Pairs switch](../../../factory/mailbox.md#operator-checks-and-rollback)
verify the role pages, actual client loads and shared reader separately.

## Exercise the four queue roles offline

On Linux with Bubblewrap, Git and Python 3.12 or newer, run the scripted
exercise by hand once per revision from the checkout root.

```sh
python3 -I build/orchestration/clients/trials/harness_roles.py
```

It accepts no archive, credentials, settings file or real brief. Two entries
exist only in memory. Each uses `fixture/local`, low effort, offline billing,
`session=new`, two domain cycles and `holdAfter=yes`. Each client takes the
domain and final roles once, with the other client on setup and review.
Choosing a different harness for the same model cannot establish an opposing
model family, so the reviewer must be explicit.

| Role | Sandbox | What must pass before the next step |
|---|---|---|
| Setup | Read-only | Inspect the fixture instructions in a fresh session. Give the domain the resulting checkpoint. |
| Domain | Disposable workspace-write | Reopen the same thread, compact at 2,000 tokens and answer a second request with the summary present. |
| Review | Read-only | Select the previous review session separately from domain history. Compact it and check a new answer for the exact fixture range. |
| Final | Disposable workspace-write | Start once on the stopped domain session with unchanged instructions, client, build, model, profile, store and checkpoint, including Pi's branch. End held. |

Every role stops during a fixed inspection. The exercise checks the stop
and explicitly continues that run on the same thread. A fresh final start
is refused. Missing evidence blocks progress. See the
[checks and limits](../../../llm-dlc/loops/oco-6-results.md) for error handling.

The exercise uses the queue's settings resolution, steps, session history
and handover checks with temporary worker state. It simulates controller
acknowledgement and uses checkpoint IDs for revision ranges. It never starts
a run, submits a job, lands a change or writes to the journal. Both clients
must still fail validation in `client`, `setupClient` and `reviewClient`.
Live roles require separate approval, subscription and model checks, role
permissions, controller and work evidence, and trials with the actual releases.

## Run an isolated worker

From the checkout root on Linux with Bubblewrap, Git and Python 3.12 or newer,
choose `pi` or `opencode` and use a new session UUID. The following commands
check the instructions, start a conversation, compact it and resume it.

```sh
adapter=llm-dlc/tools/agent_client.py
client=pi
session=$(python3 -c 'import uuid; print(uuid.uuid4())')
python3 "$adapter" plan --client "$client" --model fixture/local --effort low
python3 "$adapter" instructions --client "$client"
python3 "$adapter" run --client "$client" --session "$session" --model fixture/local --effort low "Check the instructions."
python3 "$adapter" compact --client "$client" --session "$session"
python3 "$adapter" run --client "$client" --session "$session" --model fixture/local --effort low --require-thread "Check again."
python3 "$adapter" binding --session "$session"
```

Each command uses the scripted client by default. To try an already available
[pinned release](#qualification-status), pass the same `--archive FILE` on
every `run` and `compact`. Each invocation checks the archive and version.
Both paths accept only `fixture/local` at low effort. Pi uses thinking off
and OpenCode uses its default variant.

The default sandbox and `--sandbox read-only` give the worker a read-only
view of the fixture workspace. Only the selected instruction files are
mounted from the target checkout. Its working files, Git metadata, accounts,
person-only commands and journal are outside this view. The worker gets
loopback networking, a temporary home, an empty Git root and a private
profile and session store. Queued roles, delegation, automatic compaction
and unrestricted access remain unavailable.

### Select skills and permissions

No skills load by default. Add `--skill NAME` for each read-only skill to
`plan`, `instructions`, `run` and `compact`. These two commands inspect the
resources and plan without starting a worker.

```sh
python3 "$adapter" instructions --client "$client" --skill brief --skill run-status
python3 "$adapter" plan --client "$client" --model fixture/local --effort low --skill brief --sandbox workspace-write
```

The [offline policy](offline_policy.py) pins the reviewed `SKILL.md` bytes
for `brief`, `briefs` and `run-status`. A changed source or a conflicting
link requires review. The launcher mounts each selected file separately.
Pi receives explicit paths with discovery disabled. OpenCode receives a
directory containing only these files. Before sending, the adapter checks
the exact skill list and paths through Pi's `get_commands` or OpenCode's
`/api/skill`. OpenCode also lists its bundled skills. The adapter waits for
the registry to load and keeps those entries separate. The fixture checks
the system and developer messages and tool definitions on every model
request, including the tool result and compaction. It also reads the
`<system-update>` blocks in user messages, where OpenCode puts later changes
for a provider without system updates. A bundled description,
path or body, or an unselected name in a skill entry or tool choice,
stops the check. A user's own words cannot establish skill availability.
On each prompt the fixture also requires the selected descriptions.
The fixture never carries out a skill's instructions.

| Requested sandbox | Effective workspace access |
|---|---|
| `auto` or `read-only` | Read-only, including `work/` |
| `workspace-write` | Only `work/` is writable in the fixture workspace. It starts empty and vanishes at the end of the attempt. |
| `danger-full-access` | Refused before launch |

Repeat the selected skills and mode on every turn and compaction. A changed
selection or an older binding without the current policy cannot resume.
Keep the original binding intact. Use a new UUID for a separate experiment.

The local model requests the same fixed inspection command once by default.
Use `--offline-commands` on `run` to change how the model asks for inspections.
A comma starts another model step. A plus sign groups calls in one message.

| Example | Model requests |
|---|---|
| `ok,fail` | Inspect once, then inspect again and exit with status 17. |
| `fail+ok,ok` | Ask for two inspections together, then a third after both results. |
| `ok+cancel+fail` | Complete one, cancel one and fail one in the same message. |

Only scripted clients support `cancel` and `hold`. With `cancel` they simulate an interrupted command
while the rest of the turn continues. With `hold` the command works until the turn is stopped. Cancelling the whole turn requires
[confirmation from the client](#an-interrupted-attempt). The options cannot supply shell text. Each sibling has
an adapter-assigned number and a separate one-use gate. The OpenCode profile
allows only the exact inspection commands needed for the widest message.
The launcher checks the mounts before starting the client. The command checks
access again from the client shell and prints the `CLAUDE.md` digest plus a
fixed diagnostic on a requested failure. Each result appears in call order
in `tool_results`, even when commands finish out of order. If an earlier
result is missing, `call` gives the original position starting at one.
The fixture checks that the failure reached the next model request.
A final reply and a confirmed settlement let the same session
continue. For example, `fail,ok` records the failure before the next command
in that turn. OpenCode supplies the exit code. Pi reports only an error flag.
[Permission tests](../../../llm-dlc/tools/test_offline_policy.py) exercise the
same mounts with a pseudo-terminal and no client process.

`instructions` checks the sources and rejects shadowing files. On the first
prompt the fixture also checks that the instructions reached the model.
After manual compaction it checks that the next prompt carries the summary.
A second compaction with no turn in between is refused before it starts.

Each attempt emits the usual progress stream and a single closing result.
Before the closing answer the worker pairs every tool use with a result
containing the call ID and error flag. Command output stays in private capture.
The adapter reports [the turn's own usage and cost](#usage-and-cost). `thread --session ID` prints an
opaque handle. `exists --client CLIENT --session ID` checks the local binding
and private checkpoint without launching a client. Dispatch also verifies the
build, instructions and native history under lock.

### Check a private transcript

The offline adapter saves a checkpoint before releasing a running command.
One snapshot can cover several calls. It saves another after the answer settles. A
manual compaction adds one checkpoint. In the three-command example above,
the first and fourth checkpoints are partial, the third is the compaction,
and the fifth includes the resumed reply.

```sh
python3 "$adapter" transcript --client "$client" --session "$session"
python3 "$adapter" transcript --client "$client" --session "$session" --cut 1
```

Both commands work without the client or release archive. The first checks
the latest capture and the second checks just the chosen prefix. They print
counts, costs, digests and the checkpoint's phase. They never print the conversation,
native session ID, file path or compaction summary. A changed binding, missing
prefix or mismatched hash stops the read. An incomplete later write cannot
change the answer for an earlier checkpoint.

- [OpenCode](../../../llm-dlc/tools/opencode_transcript.py) appends verified
  messages to a private JSONL file beside the native binding. It records
  the running command and later result separately so the first record stays
  unchanged. Further calls in the same step extend it with new rows that
  share one assistant message ID. It checks every previously captured byte before appending.
  Replay also returns the messages that OpenCode keeps beside a summary.
  For the small exchanges in the scripted client, a single turn is
  summarized in full. With two or more turns, `metadata.keepID` identifies
  the newest user message. As in the pinned release, the summary covers the
  whole conversation. The client includes the retained prompt, shell command,
  result and reply beside the summary when it reopens the session. This
  fixture covers exchanges that fit the retention budget.
- [Pi](../../../llm-dlc/tools/pi_transcript.py) keeps the native file as its
  source. Each checkpoint records the exact byte range that agreed with
  RPC and the selected leaf. The assistant message lists the calls before
  they start. Pi can save their results together after all have ended.
  Replay follows parents, branch summaries,
  the retained compaction range and context edits. The managed worker
  continues to refuse unrequested branch changes.

The [reader](offline_transcript.py) separates chronological history from
reconstructed context. The history uses the existing trace reader's message
format. Context can include private summaries and fingerprints of Pi's
system and tool settings. It does not establish the exact provider request.
These files stay in the private offline store. Automatic publication, job
attribution and commit linking remain disabled.

A capture failure reports a gap separately from the client's outcome.
Later turns of that session are not captured either.
Inspect an earlier checkpoint by number if needed. Never repeat an attempt
to fill a gap. A session created before transcript capture can have no
saved checkpoints.

### Seal and verify a private trace

From the worker's checkout, use the same session UUID and client name
(`opencode` or `pi`) as above. Keep `AGENT_CLIENT_STATE` set to the same
directory if you overrode the default. To seal the first running checkpoint
and then the latest available one, run

```sh
python3 llm-dlc/tools/sync.py writer capture "$session" --client "$client" --cut 1
python3 llm-dlc/tools/sync.py writer capture "$session" --client "$client"
```

The [capture store](../../../llm-dlc/tools/capture_store.py) checks the
binding, native prefix and checkpoint. It uses the writer line's redaction
policy for every included record, including shell input, output, diagnostic
text and summaries. It stores chronological history once. A turn retained
beside a summary does not appear twice. A Pi context edit has its own
redacted record and preserves the original message. The private capture excludes
reasoning and the system prompt. Raw native files stay in the worker store.
Neither command starts a client, registers a session for a commit or
publishes a trace. The hook option `--pending` is separate.

The receipt's `cuts[0]` includes `cutId`, `sha256`, the source boundary
and the verified line count. To check the stored segments again, use the
two digests from that same receipt. This also works after the original
worker store becomes unavailable.

```sh
python3 llm-dlc/tools/sync.py writer capture "$session" --client "$client" --verify CUT_ID SHA256
```

The command verifies the chain and the redacted byte digest without
printing the trace. An incomplete write after the selected boundary is
ignored. A change inside it prevents capture. A retry reuses verified
segments. Reopening an older checkpoint preserves the most recent one.

A refusal names its reason. While a worker is finishing a turn, the latest
checkpoint can need reconciliation for a moment. Ask again. On an error or
cancellation, a verified terminal snapshot adds a `failed` or `cancelled`
checkpoint. It keeps the observed work, including nonzero shell results,
partial replies, diagnostics and usage. A confirmed failure ends that turn
and permits a new prompt in the same session. A nonzero exit or an OpenCode signal can finish a
command within a successful turn. A lost or background shell cannot confirm
completion. The separate two-cycle trial still requires its one shell to succeed.
If the client disappears before a matching snapshot can be verified, the
last running checkpoint is still partial. For a failed request with no new
records, name an earlier checkpoint with `--cut`.

### Import worker history into ITL

Use the worker binding and a recorded ITL invocation. The invocation
identifies the recording in its ITL session. This offline declaration
does not identify who made a commit or submitted a job.

```sh
set -o pipefail
python3 "$adapter" transcript --client "$client" --session "$session" --stream |
  itl events "import-$client" "$invocation" --checkpoints
itl show "$invocation" --tools --json
```

The export verifies the saved prefixes before printing anything. Use
`--cut N` to select the last verified prefix of an interrupted run.
Each request appears once through that checkpoint. A running command has
no invented finish. The stream contains a checkpoint digest, request
boundaries, numeric usage, tool ordinals and outcomes. It omits native IDs,
text and tool arguments. A missing or changed record stops the import.
Repeat with the same bytes to check a recording after a restart. No client
program or archive is needed.

By default an export starts at the beginning of the conversation. One ITL history
records each turn for a single invocation and refuses it for a second one,
so that its tokens and tools never count twice. For a conversation that goes on, use a new
invocation for each turn and add `--last-turn` to the export. Import a turn
that is still running only if it will not continue. Its finished form is
refused afterwards. The digest that names a turn comes from random IDs and
reveals neither.

For saved command-line output, use the [native JSON stream import](../../../engine/cli/README.md#read-saved-opencode-and-pi-streams).
Pi RPC replies and raw session files do not have that format.

### Verify a worker action

Keep one guarded ITL invocation per prompt. With `itl run --events`,
the host can acknowledge the exact one-turn export through
`itl events worker-checkpoint` while the wrapper is active. The observer
uses the same UUID for the physical worker attempt and the selected
context. It validates the running cuts, terminal checkpoint, tool pairs
and exported turn digest. An incomplete fallback result cannot close
that chain. The receipt supports up to 256 commands in one prompt.
A failure of the observer leaves the worker result alone.

For [commit and job queries](../../../engine/cli/README.md#trace-an-opencode-or-pi-action)
import that prompt with `--last-turn`. An action recorder needs the
specific durable start ID returned by the host observer, supplied as
`ITL_EVENT_INPUT` for that action under the same launch. Never forward
the surrounding selection as the tool. These records confer no additional
permissions. The isolated worker still has only the fixed inspection
command. Previous runs without this acknowledgement and independent
action evidence have no attributable commit or submission.

### Usage and cost

The `transcript` answer has `turn` for the request ending at this checkpoint
and `totals` for all work through it. A running checkpoint describes partial
work. Never add snapshots together. The adapter's closing result gives
only the current attempt's `usage` and `turn_cost_usd`. As with Codex, the
compatibility field `total_cost_usd` repeats that turn amount.

For handover, `contextTokens` counts fresh input, cache reads, cache writes
and output of the last model call alone. It stays null for an incomplete
count or an interrupted turn. After a successful manual compaction
`compactedSince` is true and the summary size is unknown. The exercise refuses
to treat an unknown count as small or to use a threshold outside the
fixture's 32,768-token window.
Only this exercise uses the counts for handover. The live loop's
`single_run.session_context` would need support for these clients before
either could resume a queued session.

Fresh input, cache reads and cache writes are separate. Output includes
reasoning. OpenCode supplies reasoning separately and Pi already includes it
in output. An absent counter stays unknown. A completely empty set of zero
counters can be the client's initial placeholder. Individual zero counters
in an otherwise populated record are taken as recorded. A client can fill
in a zero without saying whether its provider sent one.
When a total is unknown, `known_usage` still shows the subtotal for each
available counter. `incomplete_steps` counts records missing input, cache
or output counts. `steps_without_usage` counts those with no counters at all.

* OpenCode records a tool step before its counters settle. The single result
  or the closing usage row for several calls supplies the counters once for
  that step. A compaction has its own counters. When the server
  supplies session totals the reader checks them separately. Title or
  generation requests can leave no corresponding message. The reader reports
  discrepancies in `issues` and never assigns a residual to a turn.
  For older recordings the private reader can recover omitted counts from
  the saved 2.6.7 database only when the ordered messages and parts reproduce
  the bound digest. No server or release archive is needed.
* Pi counts the whole file, including abandoned branches, retries, tool
  usage, branch and compaction summaries and standalone usage entries.
  An edit or a retained message adds no usage. A summary can aggregate more
  than one model request. The count of `steps` describes usage records.
  Neither reader admits copied history from a fork as new work.

Each record separates `reported_cost_usd` from the estimate calculated
with [the existing prices](../../../llm-dlc/pricing.json). Pi flags a provider
amount explicitly. Its catalog amounts and OpenCode's unclassified amounts
are shown separately from any confirmed price. The turn amount uses the
provider total when confirmed for every step, otherwise a complete list-price
estimate. `fixture/local` has no list price. Unknown amounts stay null,
even when the fixture client reports zero. `unpriced_calls` counts missing
estimates. A missing cache lifetime prevents an estimate when the rates differ.

### An interrupted attempt

An isolation or startup failure before the client is ready to receive a
request leaves the old binding intact. A first launch uses a provisional store.
After a forced stop, the next offline launch in the same state directory
reclaims abandoned preflight folders. It must acquire the session lock and
match the folder's ownership marker. Older unmarked folders, active stores
and sessions with a binding stay untouched. Another launch waits for this
clean-up instead of being refused.
The host saves its intent before permitting delivery. Cancellation asks the
owned client to stop. It has five seconds to confirm the end. After ten the
host ends the isolated process tree. Pi uses the requested compaction timeout within the host deadline.

When the client confirms cancellation, a model error or an empty answer,
the caller still receives an error. The binding becomes `ready` for the next
prompt. The previous failure stays in the transcript and counts toward
session usage. Nothing resends the request. OpenCode must supply the matching
closing `idle` message. Pi must settle and its saved entries must agree with
the idle client. A refused manual compaction can be retried when the native
history confirms the refusal. A process exit alone cannot release a session.

OpenCode 2.6.7 asks the model again by itself after an empty reply, a reply
cut by the output limit or a passing provider error. If nothing had arrived
yet, the same step waits and starts over. Otherwise a new one follows. How
the last step and the execution end decides the turn. After a cut the reply is joined from both
steps. OpenCode gives up after two more empty or cut replies, and the turn
then ends as `failed`. Pi ends the turn at the first one.

If the stop reaches the client after its answer has settled, the caller
still sees the interruption or timeout. The checkpoint says `settled` and
the next prompt continues on that thread. An OpenCode delivery that closes
with no assistant step or with only whitespace ends as `failed`. Until
the client supplies a matching terminal observation, the latest tool
checkpoint stays `running`.

The worker saves its own intent before it sends a request, and takes it back
if a stop comes before the first byte. Its binding then has the bytes of the
previous turn, and the host returns to that turn. After a crash `reconcile`
does the same and answers `unstarted`. Send that request again. The very first
turn has no previous one. It relies on the two links described below.

If `binding` shows `pending`, keep the files and run

```sh
python3 "$adapter" reconcile --client "$client" --session "$session"
```

This checks the saved completion against the exact attempt, prompt digest
and private checkpoint under lock. It can repair a lost final acknowledgement
for a turn or a compaction, including a confirmed failure, without launching
a client. `recovered` is true
only on the call that repaired the binding. A conflicting receipt or an older
pending attempt without evidence stays blocked.

On a first launch, two hard links connect the provisional folder to the
session lock and the public intent. They move with the folder. The worker
removes both links before giving the client permission to send. If the
process dies on either side of the move with both original links intact,
`reconcile` can return `unstarted` and clear the intent. The next matching
launch can make the same check. Once the store has moved, only the links
in that store count. Missing or copied markers cannot authorize a retry.

### Checks with the pinned releases

In the first four checks both clients completed a turn, a manual compaction and a second turn in one
conversation. Each run used the read-only fixture with `brief` and
`run-status` selected. On `8525b864819b` the denied-skill checks were active.

| Client | ITL revision | Evidence |
|---|---|---|
| Pi 1.11.0 | `d1328ce63bea` | [All three steps passed](../../../verification/experiments/harness-continuity/pi-worker-d1328ce63bea.json) |
| OpenCode 2.6.7 | `d0cd4059846b` | [All three steps passed](../../../verification/experiments/harness-continuity/opencode-worker-d0cd4059846b.json) |
| Pi 1.11.0 | `8525b864819b` | [All three steps passed](../../../verification/experiments/harness-continuity/pi-worker-8525b864819b.json) |
| OpenCode 2.6.7 | `8525b864819b` | [All three steps passed](../../../verification/experiments/harness-continuity/opencode-worker-8525b864819b.json) |
| OpenCode 2.6.7 | `1bbab8a0442f` | [Two commands, exit 0 then 17](../../../verification/experiments/harness-continuity/opencode-worker-1bbab8a0442f.json) |
| Pi 1.11.0 | `1bbab8a0442f` | [Two commands, success then error](../../../verification/experiments/harness-continuity/pi-worker-1bbab8a0442f.json) |
| OpenCode 2.6.7 | `e45e26a5058f` | [Completed after two failed commands](../../../verification/experiments/harness-continuity/opencode-worker-e45e26a5058f.json) |
| Pi 1.11.0 | `e45e26a5058f` | [Completed after two failed commands](../../../verification/experiments/harness-continuity/pi-worker-e45e26a5058f.json) |
| OpenCode 2.6.7 | `821bcc8c6522` | [Next prompt worked after a stop, an empty reply and a model error](../../../verification/experiments/harness-continuity/opencode-worker-821bcc8c6522.json) |
| Pi 1.11.0 | `821bcc8c6522` | [Next prompt worked after a stop, an empty reply and a model error](../../../verification/experiments/harness-continuity/pi-worker-821bcc8c6522.json) |

The two runs at 19:11 UTC on 25 December 2026 used `--offline-commands ok,fail`.
Both captured the two results and all three checkpoints without a gap.
ITL matched the three model steps and 6,006 input and 306 output tokens.
On `1bbab8a0442f` the adapter marked the turn failed and left the session pending.

At 22:05 UTC the same day, both releases ran `--offline-commands fail,ok+fail+ok`
on `e45e26a5058f`. Each continued after the first failure, handled three calls
in one message, kept all four results in order and left the session ready.
ITL recorded ten new events on first import and zero on repeat. The
[scripted checks](../../../llm-dlc/tools/test_offline_transcript.py) also cover
compaction and resume after a failed command.

On `d1328ce63bea`, the [first OpenCode check](../../../verification/experiments/harness-continuity/opencode-worker-d1328ce63bea.json)
stopped at compaction. The compaction finished between message pages. An early page
showed it running while a later one already showed the idle marker.
The [message reader](opencode_messages.py) in `d0cd4059846b` rereads the
pages until the ordered IDs agree. The adapter now refuses a changed prefix
and stops requesting more pages at the deadline.
The [regression test](../../../llm-dlc/tools/test_client_continuity.py)
reproduces this timing independently of the release check.

The later checks on `0a5bbc5bbe9b` ran **two turns before compaction**.
The linked summaries retain counts and the original report digests.

- [OpenCode 2.6.7](../../../verification/experiments/harness-continuity/opencode-worker-0a5bbc5bbe9b.json)
  completed compaction and a third turn. All seven checkpoints replayed.
  The context after compaction contained the summary and the second turn.
- [Pi 1.11.0](../../../verification/experiments/harness-continuity/pi-worker-0a5bbc5bbe9b.json)
  completed two turns and replayed four checkpoints. The local provider
  refused Pi's second request during compaction. The third turn did not run.
  The fixture in `efd49ebf3e4b` handles the earlier history and the start
  of the latest turn separately, and refuses an unfinished pair.
- [Pi 1.11.0 on `ead6aa8ffb56`](../../../verification/experiments/harness-continuity/pi-worker-ead6aa8ffb56.json),
  which contains that change, completed compaction and a third turn. All
  seven checkpoints replayed.

At 23:33 UTC the same day, both releases went through six prompts in one
session on `821bcc8c6522`. The first was stopped while two of its three
commands were running, the third got only empty replies and the fifth a
provider error. The normal prompt after each of them settled on the same
thread. Both clients confirmed the stop within half a second. OpenCode asked
twice more after the empty reply and retried HTTP 529 inside the same step.
The retry then got HTTP 400, so no run has shown a retry that succeeds.

The release checks did not exercise `workspace-write`, `reconcile` or a stop
during a compaction.

During development both [OpenCode](../../../verification/experiments/harness-continuity/opencode-worker.json)
and [Pi](../../../verification/experiments/harness-continuity/pi-worker.json)
completed these three operations with the pinned releases on the full checkout's
instructions. Those earlier checks predate the current recovery, skill and
permission policy.
The scripted [adapter tests](../../../llm-dlc/tools/test_managed_worker.py)
also check interrupted delivery, conflicting requests and changed instructions.

## What survives a restart

[continuity.py](continuity.py) keeps one private file per loop UUID, outside
the legacy thread lookup. The loop UUID also names the root trace. Creation
is explicit and holds the same exclusive lock as resume. A delivery records
its attempt, operation and exact UTF-8 prompt digest before sending anything.
The adapter syncs both the file and its directory before dispatch. A crash
during creation or delivery leaves a reason to stop. Only a verified
completion advances the checkpoint. Replaying evidence never sends a prompt.

- [OpenCode](opencode_messages.py) reads the session, inbox and all message
  pages in ascending order. The foreground server can return an empty
  experimental event log. The [event reader](opencode_client.py) remains
  available for older captures. Each checkpoint identifies its source.
  Match the delivered user message to the submitted ID and prompt digest.
  Check the project, creation time, location and completed history on resume.
  Reject a staged revert before it can discard messages. An instruction
  update can precede delivery, for example when the date changes. Include
  the notice in the captured history without counting it as a new prompt.
  For a running shell, hash only the messages before its assistant step.
  Record the step, tool, input digest and execution start separately. At
  settlement verify the same cut, completed status, zero exit, untruncated
  reply, successful idle message and matching session outcome. A second
  delivery in that interval makes attribution ambiguous.
- [Pi](pi_client.py) checks a complete version 3 session file before launch.
  It checks the file against RPC entries and walks the active leaf back to
  the root. An unchanged append cursor can hide a branch change. Refuse a
  changed path, unexplained append or changed ancestor. Only new entries
  can answer an attempt. The first of them is Pi's own system message, ahead
  of the prompt. A retry can follow `agent_end`, so wait for settlement.

Run `python3 llm-dlc/tools/test_client_continuity.py` to replay synthetic
records without either executable. The checks cover one prompt at a time,
with sequential and grouped shell calls in managed offline workers. They assume a private store and an
exclusive worker. Interactive sessions, children and concurrent writers need
separate attribution before dispatch can open.

## Run the two-cycle trial

From the checkout root on Linux with `bwrap`, Git and Python 3.12 or newer, run

```sh
python3 -I build/orchestration/clients/trials/harness_trial.py opencode
python3 -I build/orchestration/clients/trials/harness_trial.py pi
```

The default commands launch [scripted clients](harness_standin.py). Each gets
a fresh home, an empty environment apart from fixture settings, two linked Git
worktrees, a private store and only loopback networking. The trial refuses to
run without isolation. A [local model](trials/harness_fixture.py) serves exactly
four responses. The second prompt must reach it with the summary returned by
the compaction request. A missing acknowledgement never causes another send.
Direct launches use Bubblewrap. The prepared jobs already run in the runner's
isolated filesystem and network namespaces. The trial checks the mounts and
interfaces there and starts its processes with a fresh home and environment.

1. The first prompt asks for one shell command. The adapter withholds the
   acknowledgement and verifies delivery from native evidence. The command
   waits for the adapter to write the active checkpoint and verifies its own
   native identifiers against that handoff.
2. While the tool is open, the command submits a build job to a disposable
   copy of the jobs pipeline. It passes the checked trace UUID with
   `--session` and simulates the run scope. It commits the job and a receipt
   with Git plumbing. The trial reads the committed blobs back, checks the
   job digest and submitting turn, and verifies that the final history still
   contains the captured prefix.
3. The trial stops the first client after saving terminal evidence and
   deliberately leaves the attempt pending. [Offline recovery](trial_transport.py)
   takes the lock again, checks the exact attempt, replays the evidence and
   verifies the cut before advancing the binding. An earlier crash without a
   terminal observation stays unresolved. Automatic Pi compaction or extra
   OpenCode synthetic input during this controlled prompt also stops the trial.
4. A new process opens the original session, compacts it, then resumes.
   Attempts with the wrong worktree, profile or build, a competing lock, and
   missing or conflicting native evidence must fail for the expected reason
   before a new intent or provider request. The namespace and Git history
   are disposable. The JSON report keeps the links and hashes for that trial.

The current trial moves the disposable OpenCode session through its HTTP API.
It waits for the original ID and creation time to appear in worktree B, then
checks that the binding for A refuses the move. The Pi trial appends a
synthetic version 3 branch summary to the original file. Its parent is the
parent of the saved leaf. This must stop before launch, separately from an
unexpected append on the same branch. The Pi stand-in also changes the
reported leaf without touching the file to exercise the RPC check.

## Qualification status

Both pinned Linux x64 releases passed the offline two-cycle trial. Each
run used loopback only and made four model calls. Two prompts produced one
shell call, one local job and one commit. The adapter reconciled the first
turn from saved records and the provider saw the compaction summary on
resume. The reports contain the archive and fixture digests, the synthetic
job receipt and the refusals observed in that run.

| Stock client | ITL revision tested | Protocol | Evidence |
|---|---|---|---|
| OpenCode 2.6.7 | `c087cb38d98b` | HTTP session messages and outcome | [Passing report, six refusals](../../../verification/experiments/harness-continuity/opencode-stock.json) |
| Pi 1.11.0 | `ecd6c3cadd6e` | JSONL RPC and version 3 file | [Passing report, nine refusals](../../../verification/experiments/harness-continuity/pi-stock.json) |

Only OpenCode ran on the later revision. It changed the provider's response
to a requested summary template. Each report's `base` and `commit` identify
the disposable Git history. The table identifies the ITL source that ran.

The original [OpenCode job](../../../verification/jobs/2026/12/24/20261224-185456-harness-continuity-opencode-214467a3.json)
and [Pi job](../../../verification/jobs/2026/12/24/20261224-185456-harness-continuity-pi-4a0728d5.json)
failed on an earlier revision. The [OpenCode log fixture](../../../verification/experiments/harness-continuity/opencode-standin.json)
and [Pi RPC fixture](../../../verification/experiments/harness-continuity/pi-standin.json)
also predate the changes that made the stock trials pass.

The [stock batch](../../../verification/experiments/harness-continuity/manifest.json)
asks readiness for the Linux x64 archives by their published
[OpenCode](https://github.com/anomalyco/opencode/releases/expanded_assets/v2.6.7)
and [Pi](https://github.com/earendil-works/pi/releases/expanded_assets/v1.11.0)
SHA-256 digests. The resolver alone may fetch missing archives. The test uses
`--archive FILE` in the same isolated trial and checks the digest and executable
version before launch. The two jobs can pass or fail independently. Check the
job result for the actual build and tested refusals. A scripted run supplies
no stock qualification.

These trials exercise explicit attribution and a disposable writer. Production
shell discovery, trace publication, live billing checks, interactive recording
and standalone stream import remain separate work. A synthetic branch tests
the Pi reader. A branch selection made inside the stock Pi process remains
unverified. The [offline role exercise](#exercise-the-four-queue-roles-offline)
covers the scripted clients only. Keep both clients outside dispatch.
