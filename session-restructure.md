# Session history in ITL

**Coordination plan · 2 January 2027 · starting line `8fb9fe165ffb` · checked through `2f1525222acc`**

**Product direction.** Install ITL, choose the local harness histories this project may read
and keep working with Git or jj. With every optional hook off, a reviewer
should be able to open a commit, find the sessions and helpers that contributed, see which
actions finished and tell where evidence is missing. Follow the same links back from a session
to its commits. Enable a hook when a specific event should refresh a view or request an action.
Turning it off must leave history usable. A resume, correction or withdrawal must leave the
history explainable without giving anyone new access.

**Start here.** Check the [two fixed comparisons](#check-live-capture-evidence) before and after a
reader change. Try [an interrupted write without hooks](core/engine/python/sessions.md) or the
[invented comparison](#try-the-first-comparison) on any checkout. See
[Core session capture](#core-session-capture), [optional hooks](#hooks-and-lifecycle-events)
and the [proposed checks](#checks-for-the-new-design) for the target. Pick a [ready slice](#work-log).
Live capture, commit attribution, storage, hooks and release retain their current owners.
This plan grants no access to restricted material.

```sh
python3 factory test sessions s1-claude s1-codex
python3 build/checks/replay.py run session-tools
python3 factory guide session-restructure.md#work-log --full
python3 factory guide session-restructure.md#production-decisions --full
```

## Check live capture evidence

Run the named check from any workspace of this repository on the capture host. Naming both
references detects a missing case. Without names, `python3 factory test sessions` checks every
local reference. The ordinary test runner uses invented examples only.

| Local reference | Redacted rows | Paired | Agree | Partial | Only in cut | Only in hooks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `s1-claude` | 29,388 | 3,085 | 3,027 | 58 | 591 | 52 |
| `s1-codex` | 7,427 | 775 | 0 | 775 | 0 | 78 |

These observations from 1 January establish a reference for changes. The commit and journal can
end at different times. Hooks can record later work, miss calls or cover helpers that the root
reader excludes. The Codex example excludes 163 marked helper tools. The Claude example has a
capture gap. Its 3,149 unmodeled records include start hints whose IDs the capture filter omits.
Do not interpret them as 3,149 missing operations.

| Result | Action |
| --- | --- |
| `unchanged` · 0 | The same inputs gave the same detailed comparison. Existing gaps remain open. |
| `changed` · 1 | Inspect counter differences and run the synthetic cases. A change to one matched ID, position or outcome can trip the digest with equal counts. Record why the result changed. |
| `unavailable` · 3 | Check local custody, holds, workspace, ITL binary and journal history. A changed tool report at a pinned head is an input change. A failed resume check also stops the comparison. Keep the original reference. |

### Add a reference

Choose a Git commit ID with a sealed primary trace and the jj workspace that recorded the hooks.
The default is the integration workspace. Add `--trace NUMBER` to both commands when there are
several trailers, counting from one. A trailer identifies activity around the commit. Only the
writer can establish who made it.

```sh
python3 factory test sessions --rev REV --workspace NAME --json
python3 factory test pin-session CASE REV --workspace NAME --at HEAD
python3 factory test sessions CASE
```

Use the preview's full `head` for HEAD. Omitting `--at` takes a new journal pin before reading tools.
A pin requires at least one agreement or partial match. Choose a fresh lowercase CASE. For an
intentional reader change, keep the old result for review and create a new name explicitly.
Store only aggregate conclusions in the work log.

The [commands](build/commands/sessions.py) call the [comparison service](build/publication/sessions/session_comparison.py).
It uses local Git objects, jj for workspace selection, the installed ITL CLI and the host's
[verified redacted cuts](llm-dlc/tools/capture_store.py). It verifies the committed manifest,
cut identity, stream, generation, digest and size. It checks local closures, withdrawals,
reseals and holds on each read. It uses `itl impact --head` followed by a pinned
[`show --tools`](core/engine/cli/README.md#read-recorded-tools-in-a-program) without flushing the hook queue.
No provider starts, no remote download runs and no raw transcript is opened.

References are private, create-only files under `$XDG_STATE_HOME/in-the-loop/session-checks/`
(normally `~/.local/state/in-the-loop/session-checks/`), grouped by the shared Git directory.
They contain the revision, trailer number, workspace, journal head, counters and digests.
The integrity check detects damage. It supplies no independent authorization. The underlying
cut and journal must remain available. Cuts above 64 MiB or 100,000 rows are outside this check.

**Resume check.** On every Claude preview, pin and recheck, the service also splits the verified
cut halfway through its bytes. The [Core reader](core/engine/python/sessions.md#refresh-an-approved-source)
must resume to the same byte boundary, digest and complete snapshot as a single read. A record above
4 MiB stops that check. No extra files or replacement references are needed. For native Codex
records use [the interrupted command](replays/session-tools/made-up-resume.json).

**Coverage limit.** [Capture normalization](llm-dlc/tools/trace_cut.py) happens before the cut
is sealed. The [Codex cut reader](build/orchestration/clients/session_tools.py) uses surviving command and
patch IDs. A failure flag survives, but exit codes, original fork markers and some calls do not.
A false error flag alone cannot prove success. Compare native decoding with the synthetic cases
too. These checks do not replace S7's independent inventory at a common cutoff.

## Core session capture

**Target experience.** Run the harness normally. On the next session or commit query, ITL
catches up from the allowed native sources and local revision history. No wrapper, workflow
plugin, background service or Factory checkout is required. Bound each refresh. Leave pinned
and offline reads fixed. Show the last covered position, outstanding work and gaps for each
source. A hook can shorten the wait. A log removed before the next read may be lost.
Measure that loss before offering continuous capture.

**Available for trial.** A binary built with S1.2 exports [the Core readers](core/engine/python/sessions.md)
with `itl python --sessions .`. Give them approved bytes from one root conversation. They can
resume in memory and compare the result with a saved hook report. Discovery, permission checks,
commit links and durable catch-up still need the host work below.

| Question | What to reuse today | What to add |
| --- | --- | --- |
| Where did the session come from? | The [capture hook](factory/older/sync_commands/hook.py) checks a transcript path against the registry and [requests capture](llm-dlc/tools/capture_store.py). The [independent inventory](factory/session-commits.md#capture-boundary) is a rehearsal. | Discover retained sessions, helpers and silent ends independently within the approved repository and workspace scope. Reject ambiguous ownership. A callback path is only a hint. |
| What happened? | S1 reads named operations. [Redacted cuts](llm-dlc/tools/trace_cut.py) can already have lost exit codes and fork markers. | Decode structured facts once per harness before lossy rendering. Feed the [shared model](#what-the-comparison-proves) and approved renderers from that interpretation. Preserve gaps and hook-only facts such as denials. |
| What changed? | [Git and jj adapters](core/engine/adapters/README.md#local-history) resolve revisions. [Provenance v2](core/engine/cli/README.md#pin-and-replay-a-commit-report) tracks separate source positions. | Index the full commit ID, tree and ordered parents alongside session cuts. Link them only where evidence supports the relationship. Keep separate worktrees and operations on the same object distinct. Follow verified rewrite edges without moving an old claim to a new revision. |
| Who made it? | The writer can stamp the producer. The optional [Git observer](core/engine/cli/README.md#trace-an-ordinary-git-commit) can resolve a session or committing call. | Keep maker, asserted contributions and nearby activity separate. Without explicit evidence say **maker unknown**. A trailer, branch move, printed hash, command text or time overlap cannot establish it. |

[Project setup](core/engine/cli/README.md#set-up-a-project) currently writes guidance and a manifest.
[Agent recording](core/engine/cli/README.md#record-the-agents-in-a-project) installs hooks separately.
Show native history coverage, installed hooks and enabled actions separately. Turning off an
action leaves capture alone. A user's decision to disable recording or exclude a session must
also govern discovery. If a harness cannot preserve that exclusion, narrow the approved scope
or leave the source out.

### One reader per harness

- Report the format, version, persistence mode, retention rules and origin of each setting.
  Normalize equivalent names and units. Keep age, count, size and minimum retention distinct.
  Report disabled cleanup separately from disabled logging, ephemeral sessions,
  expiry, unreadable data and unknown settings. A missing file alone cannot establish expiry.
  Ask before changing settings. Decide source retention and ITL custody separately.
- Keep the original source position, stream generation and reader version. For JSONL, verify the
  prefix and resume at a complete record. Revisit a partial tail. For a mutable database, use a
  consistent snapshot and stable record IDs. On a rewrite or uncertain lineage, preserve the
  earlier boundary and expose the gap. Never count inherited history twice.
- Extract only permitted metadata into the private index and events. Keep raw content, paths and
  native identifiers out of payloads, diagnostics and plugin inputs. Route content through the
  [redaction and access checks](factory/session-redaction.md) before it leaves protected custody.
  Pin policy and decoder versions. Recheck holds, corrections and withdrawals on read and before
  an effect. Unavailable authority blocks disclosure.
- Extend the [local indexes](core/engine/local/README.md#commit-provenance). Save derived rows and
  source positions together. Rebuild from the same permitted inputs or show what is now missing.
  Only this projection is disposable. [Capture storage](llm-dlc/tools/capture_index.py) holds
  actual segment bytes. Keep sealed cuts, journals, bindings and receipts independently.

## Hooks and lifecycle events

```text
Native history + Git or jj  ──► local index ◄── ITL event ◄── enabled callback
                                     │               │
                                linked views    authorized request ──► action ──► receipt
```

Use the harness's own callbacks, VCS observations and explicit workflow signals. The existing
[plain commit hook](factory/older/sync_commands/hook_commit.py) checks command text and the jj
parent. Keep it during comparison. New plugins should take a confirmed operation from its owner
instead of parsing shell commands or model prose. Keep synchronous guards where the harness can
still block an operation.

1. **Receive.** Adapt an enabled callback to a versioned [ITL event](core/engine/python/events.md#contract).
   Reuse an existing event when it already states the fact. Identify the source, stable occurrence,
   kind and version. Record the repository and workspace scope, available session, thread, turn,
   call or operation handles, exact revision if known, and the outcome actually reported. Use
   the [existing scoped handles](core/engine/cli/src/events/hooks.rs) for private joins. Reference
   only inputs that exist. Key retries by source and occurrence, independent of delivery time.
   Reject conflicting retries.
2. **Reconcile immediately.** At receipt, look up the scoped keys in the local index and request
   a bounded refresh of the affected sources. Keep the callback short. The
   [hook queue](core/engine/local/README.md#the-queue-for-agents) can lag or lose an event. Keep a match
   pending while a log, commit or journal entry has yet to arrive. Revisit it as either side
   advances. Pin the positions used and add a link when evidence arrives. Keep ambiguous,
   conflicting and unavailable evidence visible. Never wait inside the callback for the harness
   to finish writing.
3. **Project.** Look up an event by session or commit and follow it back to both when known.
   Use [journal pages](core/engine/python/events.md#resume-a-projection) for recorded events and
   independent discovery for missed hooks. A native record can repair a view. It cannot supply
   a missing callback or guard decision. Imports, reads, replay and rebuild run no handlers.
4. **Act on an enabled live delivery.** Today's Rust hooks queue observations. Python
   subscriptions run only on fresh `emit` or `emit_many` calls through the configured client.
   Add a live adapter for selected callbacks. Save the trigger and chosen handler separately
   from the index. When required evidence arrives, recheck permission and the active binding.
   For an already recorded observation, emit a distinct domain event citing it once. A journal
   scan or a matching event name cannot start work.
5. **Account for the effect.** [Record the request](core/engine/python/events.md#check-a-reaction-without-running-it)
   before acting. Deduplicate at the destination by request ID. Save the outcome. If delivery
   was interrupted, check the destination before any retry. Surface missing requests and
   unknown outcomes even if the session index is current.

**Example.** A Codex command finishes before its native record is flushed. Show a pending
lookup. The later [native row](#try-the-first-comparison) reports exit 7 for the same call.
Show failure alongside the hook's unknown outcome. A duplicate delivery and a full rebuild
must leave one call and no extra action. All 775 paired operations in the pinned Codex
comparison remain partial. A reader cannot recover an exit code that the cut never retained.

### Plugins a user can choose

Offer the first three as opt-in defaults. A user can install ITL's bindings, wire an existing
workflow to the same event contract, replace a handler or enable only the view. Pairs and the
proof queue are examples of extensions. None is needed for capture.

| Signal | Evidence required | Example response |
| --- | --- | --- |
| Agent made a commit | Confirmed Git or jj operation and exact revision, plus a session binding for the agent claim | Refresh the commit view. Without the binding, show the commit alone. |
| Work stream completed | Explicit completion for a particular stream and attempt from its owner | Prepare a review summary. A turn stop, session exit or idle period is insufficient. |
| Agent pushed | A result for the destination and each ref, with accepted revisions and a separate agent binding | Update the pushed range for accepted refs. Keep pre-push, rejected and unknown results separate. |
| [Pairs](.itl/events/pairs.toml) or [proof queue](briefs/README.md) | The extension's own handoff, admission or result and the owner's permissions | Project a round or job. Only its authorized owner can request the next step. |

For example, an enabled commit plugin receives a verified revision before the session log
arrives. It can refresh the commit view immediately. A handler configured to draft a review
for the committing agent waits for the binding. If the user disables that handler before the
binding arrives, the view gains the link and no draft is created.

Package supported readers with ITL so the installed path has no Factory imports. Keep the
reusable event definitions and default rules in [Core](restructure.md#core). Build and project
adapters supply launch, Pairs and queue policy. Use the existing
[plugin rules](restructure.md#plugin-contracts) and [catalog](.itl/plugins.toml) when a second
implementation demonstrates interchangeability. Today's catalog covers harness planning
and run review. A lifecycle provider must declare supported events, required evidence,
effects and dependencies. Explain the selected provider, version, settings and origins without
executing it. Listing, enabling a callback and permitting an effect are separate choices.

### Lessons from other implementations

- In Pi `b1286258801c`, `packages/coding-agent/src/core/agent-session.ts` sends `message_end`
  to extensions before appending the message. Its `turn_end` can supply entry IDs and still
  allow continuation. Waiting for a matching row inside the callback could stall the write.
- Git AI `118f1084f47b` chooses progress markers by format in `src/streams/sweep.rs`.
  Its `src/daemon/ref_cursor.rs` accounts for late and missed Git observations per worktree.
  Use separate progress for indexing history and accepting live triggers.
- Gemini CLI `4b0312ccb8e6`, `packages/cli/src/config/settingsSchema.ts`, exposes
  `sessionRetention` with independent enablement, age, count and minimum settings.
  A single “days kept” field would misrepresent this policy.

## Work log

Use the [repository plan](restructure.md#migration-status) for folder moves and launcher work.
Keep these IDs stable. Before editing, record the owner, workspace and base on the row. Split a
large row before sharing it. Use **Prepared** for tested work awaiting admission, **Done** once
verified on the writer line, and **Blocked** with the missing decision and its owner. Record the
revision, checks and unresolved differences. Keep private inputs and identifiers out of this page.

| ID | State and owner | Depends on | Exit check |
| --- | --- | --- | --- |
| S1 · Tool comparison | Done · `session-foundation` | Existing tool report | [Two root readers](core/engine/python/sessions.md#use-already-decoded-rows), [common comparison](core/engine/python/itl_sessions.py) and [replays](replays/session-tools/). Original `744ebb842133`, review `3bf33fb25b12` and [follow-up](#rechecking-the-first-comparison) `0da64f40d1fe`. |
| S1.1 · Repeat a live comparison | Done · `session-foundation` on `c967be264876` | S1 | [Two references](#check-live-capture-evidence) repeated unchanged at `1ce6af595519` and after review `de54b05f96c0`. [Tests](factory/test_session_comparison.py) include equal-count drift and unavailable evidence. |
| S1.2 · Portable root readers | Done · main:4 in `session-foundation` on `869e35504d75` | S1, S1.1 | Initial `e54e957aec05`, review `f288bed679bf`, [reviewed implementation](#rechecking-resume-and-export) `b101cc12f567`. Both live references unchanged, including the Claude split. |
| S1.3 · Source discovery | Done · je-r in `in-the-loop-jet-followup` on `ddee75dd4c9c` at `6ac5d7c5f669` | S1.2 | [Disposable discovery](core/engine/python/session-sources.md) and [ten tests](core/engine/python/test_session_sources.py) cover two worktrees, an excluded session, a non-committer, rotation, unknown retention and equal selections with or without a hint. Synthetic checks only. No live comparisons or export change. |
| S2 · Thread lineage | Done · COR and co-r on `7f808fdf3d60` at `0cc072cc3592` | S1.2 | [Thread lineage](core/engine/python/sessions.md#check-one-family-of-supplied-threads) preserves positions through resume, counts a copied prefix only at its parent and refuses an uncertain boundary. [Nine checks](core/engine/python/test_lineage.py) include late ownership evidence. |
| S3 · Antigravity | Done · EVI in `in-the-loop-evi` on `7f808fdf3d60` at `8d08122380c3` | S1.2 types | The [invented SQLite reader](core/engine/python/antigravity.md) reports missing step 11. [Seven tests](core/engine/python/test_antigravity.py) cover reversed results linked by tool ID and separate database and byte positions. Export integration and fixed comparisons remain open. |
| S4 · Responses and usage | Done · COR and co-r on `ddee75dd4c9c` at `79d07f3e2ca4` | S2, S3 | [Response accounting](core/engine/python/responses.md) counts each Claude message once across blocks and keeps Codex running totals separate. [Tests](core/engine/python/test_responses.py) compare [turn units](core/engine/python/turns.md) and distinguish missing counts, zero, interruption and two effects of one call. |
| S5 · Launcher comparison | Done · COR and co-r on `79d07f3e2ca4` through `0441803d921f` | S2, S4 | [Launcher comparison](core/engine/python/attempts.md) needs an explicit reservation and cut. [Checks](core/engine/python/test_attempts.py) retain a lost launch, compaction, cancellation and unmatched ends. A provider-free consumer returned identical bytes. [P4.2](restructure.md#agent-turns-across-clients) is on the line. Live use stays off. |
| S6 · Rebuildable index | Done on invented inputs · EVI in `in-the-loop-evi` through `2910984cb9b3` | S1.3, S2–S5 | The [SQLite trial](core/engine/python/session-index.md) at `c5a29e3e48f2` gained [threads and usage](core/engine/python/session-index.md#measure-growth) at `9c455d04931b`, [S5 launcher evidence](core/engine/python/test_index_attempts.py) at `49d05ec00498` and [S1.3 frozen selections](core/engine/python/test_index_selection.py) at `2910984cb9b3`. Incremental and clean rebuilds agree after append, truncation, rewrite, a late helper and interrupted writes. [Real-data checks](core/engine/python/session-index.md#remaining-inputs) still need an authorized common cutoff for historical completeness, bytes read, cold and warm latency, hook delay and missed records. The installed-client trial with Git and jj must still cover rewrites, withdrawals and offline clones. |
| S7 · Historical comparison | Blocked · Filip and the data custodian | S6, [Q234 preflight](factory/session-preflight.md#later-export-and-invocation-for-filip) | Authorize a bounded immutable export and independent expected inventory at one cutoff. Reconcile [commit effects](factory/session-effects.md), retained versions, losses and all five store identities. Return approved conclusions and gaps only. |

The [S3 reader](core/engine/python/antigravity.md) and the S2, S4 and S5 readers use invented
inputs in this round. The shared package export is a separate step. S4 and S5 landed as
single-parent changes after their earlier review. Quick run `ebbbe0f3405f4573ac579f56a9544631`
covered `0441803d921f`. All seven linked S4 and S5 guards matched and 295 replays agreed.
The fixed live comparisons and slower suite did not run in this round.

### Parallel handoff

Start from `8fb9fe165ffb` or later. That line contains the [S1.2 review fixes](#rechecking-resume-and-export) at `b101cc12f567`.
For the original implementation at `e54e957aec05`, focused run
`01d7c7601e5345878da36ef2e5aeef1d` passed 39 tests. Merge run `701b2c20a0c743f19f0cd50bf2d4f652`
passed all 31 session methods on the first attempt and all 293 saved replays agreed. The slower
suite has not run. Use the workspace's own binary for the export test. An older installed binary
may lack the flag. Keep ordinary examples synthetic. Each owner
adds a separate test file and fixtures. Recheck the [six cases](replays/session-tools/) and both
[fixed comparisons](#check-live-capture-evidence) before handoff. Record any missing evidence.

| Owner | Files and boundary | What the next consumer can rely on |
| --- | --- | --- |
| S1.3 | New source selection module and tests. Start with [the disposable stores](build/publication/sessions/session_sources.py). Keep real homes, launches and settings untouched. | An approved source has a distinct stream per repository, worktree and physical source, an explicit generation and a policy version. An exclusion wins over a callback hint. Return reasons for gaps without paths or native IDs. |
| S2 | [Claude](core/engine/python/itl_claude.py), [Codex](core/engine/python/itl_codex.py) and [lineage fixtures](#provider-evidence-for-s2). Work from supplied snapshots while discovery is in progress. | The same operation keeps its source positions on resume. Preserve uncertain ownership. Compare a clean read against a late marker that changes an earlier claim. |
| S3 | New Antigravity module and synthetic database and companion fixtures. Use the [shared types](core/engine/python/itl_session_types.py) directly. | Stable IDs connect operations despite reordering. Preserve database positions separately. A JSONL byte offset has no meaning in a mutable database. |

Coordinate changes to the [shared types](core/engine/python/itl_session_types.py), [entry points](core/engine/python/itl_sessions.py)
and [CLI export list](core/engine/cli/src/main.rs) in one integration change. Bump the affected reader version
when its interpretation changes. Keep the [test strategy](llm-dlc/regressions/strategies/session-tools.json)
current. The [resume replay](replays/session-tools/made-up-resume.json) checks an early hook, a late
native result, duplicate reads and a clean rebuild. It does not exercise live dispatch or durable storage.

### Checks for the new design

These are proposals for the existing work streams. S2 and S3 can proceed independently.
Start with one invented session and one commit before expanding S6 to all readers.

| Where | Demonstration | What must hold |
| --- | --- | --- |
| S1–S3 · native discovery | Open the same project with hooks absent, then enabled. Include an excluded session, a non-committer, a late helper, a rotated log and an unknown retention setting. | The same allowed native facts appear once. Exclusions survive discovery. Report the gap without echoing content. Check the two pinned comparisons for unexpected changes. |
| S5–S6 · first consumer | From an installed client, follow a commit to a session and back in plain Git and a registered jj workspace. Put two sessions in one worktree, then amend or rewrite. Remove the maker evidence and repeat. | A direct binding selects the right session. Otherwise the maker stays unknown. The old cut remains pinned. A fresh clone still explains the revision with missing local history. |
| S6 · reconciliation | Deliver the event first, last, twice and never. Interrupt catch-up, change policy, withdraw a link and rebuild from the same pins. | Incremental and clean answers agree, including conflicts, unavailable sources and withdrawals. Count zero actions. Compare bytes read, cold and warm latency, hook delay and missed records with today's path. |
| Optional reactions · after the join works | Replace the default completion handler with an external one. Try a turn stop, explicit completion, partial push, disabled plugin and a crash after the destination accepts a request. | Only the enabled, evidenced occurrence requests the intended effect. Recover its receipt without resending. A new checkout can use Core without either handler. |

Keep the existing recorder alongside the trial. If a harness cannot retain a required fact until
the next read, measure whether a targeted wakeup or the existing launcher closes that gap.
Defer a resident collector, a general plugin interface and retirement until the evidence warrants
each one. S7 and [the production decisions](#production-decisions) still apply.

## Try the first comparison

Run from a checkout. These commands read invented inputs and start no agent.

```sh
python3 build/checks/replay.py run session-tools
python3 - <<'PY'
import json
from pathlib import Path
from core.engine.python.itl_sessions import codex, compare

sample = json.loads(Path("replays/session-tools/made-up-codex.json").read_text())["input"]
native = codex(sample["session"], sample["records"])
result = compare(native, sample["report"])
tool, = result["tools"]
print(tool["state"], tool["native"][0]["exit"], tool["hooks"][0]["status"])
PY
```

Expect `partial 7 None`. The hook saw the command finish. Only the rollout says it failed with
exit 7. In the [Claude case](replays/session-tools/made-up-claude.json), both sources support
completion. The session and event IDs came from ITL `804ed2845e2e` with disposable homes,
repositories and stand-in clients. The samples replace the invocation and journal head with
fixed values. No production journal, transcript or provider is needed.

## Interface and dependencies

| Owner | Contract today | Intended home and limits |
| --- | --- | --- |
| Core ITL | [`Observation`, `Snapshot`](core/engine/python/itl_session_types.py), [`compare`](core/engine/python/itl_sessions.py), [`read_jsonl`](core/engine/python/itl_jsonl.py) and [event identity](core/engine/python/itl_events.py) | [Export](core/engine/python/sessions.md) with Python 3.11+ and the standard library. [C1](restructure.md#core) moved the engine at `c2bb08d70954`. The in-memory reading is private, disposable state. |
| Harness maintainers | [`claude(session_id, rows)`](core/engine/python/itl_claude.py) and [`codex(session_id, rows)`](core/engine/python/itl_codex.py) accept decoded records from one supplied root snapshot | Core uses the [hook ID convention](core/engine/cli/src/events/hooks.rs) without file search, subprocesses or home access. [Factory](build/orchestration/clients/session_tools.py) keeps its import route and its normalized Codex cut reader. Launchers follow the clients to `build/orchestration/clients/`. |
| Hook and launcher owners | [`itl-tools/v1`](core/engine/cli/README.md#read-recorded-tools-in-a-program) and [launcher turn events](core/engine/python/turns.md) | Preserve the journal's [hook attribution](core/engine/cli/src/events.rs) and explicit attempt IDs. Hooks still signal lifecycle, enforce existing guards and observe some nested calls missing from logs. |
| Factory custody and publication | [Cuts](factory/session-events.md), [commit binding](factory/session-commits.md), [redaction](factory/session-redaction.md) and [release](factory/session-release.md) | Keep the existing owners through the [separate decisions](#production-decisions). The offline comparison has no writer or permission interface. |

The readers are ordinary functions under the [plugin rules](restructure.md#plugin-contracts).
When a consumer needs to select an interchangeable reader, test a second implementation outside
the checkout, define the compatibility cases and register the interface and providers through
[the catalog](.itl/plugins.toml). Keep selection separate from permission to open a source.

### What the comparison proves

- The proposed model is **session → thread → turn → response → call → effect**. A thread can inherit
  context. One model call can run multiple commands. S1 covers named Claude tool blocks and completed
  Codex command and file-change items. It records known turn and response handles, without guessing
  parent calls. It makes no claim about tokens, total work, who committed, or whether a turn settled.
- `compare(snapshot, report)` uses the supplied session and pinned head from a saved ITL tool report.
  Only turns with basis `hooks` count. A turn marked `subagent: true` contributes a `subagent-turn`
  gap with its invocation and tool count. Its events are validated and excluded from root matching.
  The reader derives the expected start and finish event IDs from the
  scoped call handle. All supplied ends must match. A wrong session, unsupported report, repeated
  hook event or malformed tool raises `ValueError` without echoing the input. Omitting the report
  records a gap. No component here authenticates the supplied report or establishes a common cutoff.
- `itl-session-tools/v1` keeps the two sources side by side. `agree` means the linked operation and
  known outcomes agree. `partial` identifies incomplete evidence. `conflict` preserves contradictory
  claims. `native-only` and `hook-only` identify unmatched operations. Inspect `gaps` as well as
  `counts`. Counts describe comparisons within one input, never coverage of a whole history.
  A pair spanning two different calls has its own conflict entry and marks both calls conflicted.
- Native rows and blocks count from one in the supplied sequence. Pass a placeholder for an unreadable
  record so later positions stay accurate. Known metadata is skipped. A Claude `call-started` without
  a matching start and unsupported Codex response calls leave `unmodeled-call` gaps. Unknown record
  kinds remain visible. S1 excludes Claude side
  chains and withholds a Codex snapshot with evidence of a fork or copied prefix. Verify the meaning
  of `subagent_history_start_ordinal` across versions before accepting any suffix.
- Treat handles, positions and joins as private. They can link observations. They grant no access and
  cannot serve as the independent aliases required by the [cut contract](factory/session-events.md#what-a-producer-supplies).
  Keep content under the existing redaction path. Use the writer's explicit stamp for commit attribution.

### Rechecking the first comparison

The [tests](factory/test_session_tools.py) and [four synthetic cases](replays/session-tools/) exercise
the following review findings. Repeating each small comparison with the original modules at
`744ebb842133` reproduced all eight. The first six changed at `3bf33fb25b12` (run
`ae37a345d42940d1892a5f7b23123004`). Run `fc1dc477aa234ddabfe9e41a67a760a7` checked the series through
`0da64f40d1fe`. All sixteen session tests passed on the first attempt and all eight guards matched.

| Original observation | Check to retain |
| --- | --- |
| [Exit 7 and completed hook](llm-dlc/regressions/esc-e099ca54600f4d6690a34f8623988dc6.json) looked partial | A preserved exit can establish a contradiction. An unusable native status cannot establish agreement. |
| [Mismatched hook ends](llm-dlc/regressions/esc-62bc85c9cb60497da6a9453436bd436a.json) counted a call twice | One implicated call carries the conflict even if a second hook supplies its missing end. |
| [Reversed source positions](llm-dlc/regressions/esc-03a4133df72b48ef9d8b2ede4d93552d.json) passed validation | Check position order and immutable gap pairs. |
| [Repeated invocation](llm-dlc/regressions/esc-20499b4b0e08440ca80e2fed315ce2e4.json) was accepted | Reject duplicate launches, malformed capture handles and ambiguous flags. |
| [Codex helper](llm-dlc/regressions/esc-741f5d8f99ce4fa1b67ae76cbb53ca25.json) appeared as root work | Check both forms of the helper marker, parent IDs and late evidence of a copied prefix. |
| [Claude parent tool ID](llm-dlc/regressions/esc-10bc117819a44175a327a9cf00cf00ab.json) was ignored | Exclude nested records and malformed sidechain flags. |
| [Marked helper turn](llm-dlc/regressions/esc-ca9c94bd30e04c33a15cc1eec7f240e0.json) matched a root effect | Even the same event ID cannot supply a root match from a marked helper. |
| [Cancelled command](llm-dlc/regressions/esc-b4f27d3ba0b6408b975de1352457b224.json) lost its outcome | Keep an explicit cancellation alongside exit 130. Exit 130 alone indicates failure. |

### Rechecking resume and export

The following checks reproduced the handoff problems at `869e35504d75`. Review `f288bed679bf`
corrected the first five and cleaned up returned write errors. A terminated process could still
leave a partial package visible. The [exporter](core/engine/cli/src/main.rs) now writes in a
separate directory and uses the same no-overwrite rename as [local snapshots](core/engine/local/src/snapshot.rs).

| Original observation | Check to retain |
| --- | --- |
| [Claude gap order](llm-dlc/regressions/esc-3dbe990052bf44c4b671a5028b9dc8a6.json) depended on a previously resolved hint | Split before and after the resolution. Preserve the physical order of two gaps in one row. |
| [An overflowing number](llm-dlc/regressions/esc-a5ffa76db369454298dae18886518fcf.json) passed silently | Leave an invalid-record gap at that line and preserve the next position. |
| [A saved boolean generation](llm-dlc/regressions/esc-7d8a216981d94134bd9c3fd40c6609bf.json) matched integer one | Require integer generations on both sides. |
| [An unchanged prefix](llm-dlc/regressions/esc-fab70da9efe3421a847a9f543defabe7.json) bypassed a lower row limit | Enforce the limit even when no new row has finished. |
| [A dangling module link](llm-dlc/regressions/esc-9fa8c14ff6a5435f9ec727cee907fb8c.json) allowed a shadowing package | Leave both possible import names untouched when occupied. |
| [A partial module](llm-dlc/regressions/esc-cd5613e600894d7ba14f1b24aa5d6eb3.json) blocked a retry | Limit each file to 64 bytes. Test a write error and termination. The final name stays free and retry succeeds. |

The [session tests](core/engine/python/test_sessions.py) passed in run `0b48b313d685433fa5b862548991882d`
and the [CLI tests](core/engine/cli/tests/adoption.rs) in `64b7dec7e3f54482af1f3ee0dd8c549c`.
Merge run `f1f41227c1ce43248824f9312fada487` checked `b101cc12f567` against both parents.
All six review guards matched and all 293 saved replays agreed.
Both [JSONL readers](core/engine/python/sessions.md#refresh-an-approved-source) now require
a fresh read after version 1. The saved comparison format and both live references are unchanged.

### Provider evidence for S2

These probes used disposable hooks and invented messages. Test actual provider formats only with
approved, independently selected evidence. The live readers stay unchanged.

- **Helpers.** ITL marked a Codex helper turn. [Claude helpers share root turns](core/engine/cli/src/events/turns.rs).
  In the stand-in, [`Events.lookup`](core/engine/python/itl_events.py) at the tool report's exact head
  returned `data.agent` on both Claude helper events. S2 should check those event IDs on the pinned
  history before proposing a new report field. A missing handle leaves ownership open.
- **Late results.** The hook reader paired a Claude result with its earlier start across prompt IDs.
  S1 keeps both turn handles and compares the named operation. A single result with structured
  `toolUseResult.interrupted` set to true reports cancellation. A row-level interruption spanning
  several results leaves the outcomes uncertain. Verify delayed and interrupted provider rows.
- **Intercepted patches.** [Codex hooks](core/engine/cli/src/events/hooks/codex.rs) closed the parent
  command when the stand-in reported a successful inner patch. Check which ID appears on the
  rollout's `FileChange`. With the parent ID S1 reports a category conflict. With the inner ID the
  two observations remain unmatched. Preserve both until explicit evidence links them.

## Production decisions

Keep [Q106's stop](llm-dlc/loops/age-q106-results.md#decision-for-each-stage) in force. Q99–106,
Q158 and Q171–176 established isolated checks. Reconcile the [later evidence](factory/session-preflight.md),
[large releases](factory/session-release-scale.md), [stream recovery](factory/session-stream-repair.md)
and restore checks before proposing a transfer. S7 can inform a decision. Filip decides each change
separately using the [operator checklist](factory/session-cutover.md#decide-separately-at-each-boundary).

| ID | Decision still open | Evidence needed and fallback |
| --- | --- | --- |
| E1 | Capture | Compare native readers beside hooks. Account for every helper, silent end, denial and [correction](factory/session-occurrences.md). Retain the recorder and last covered position on any gap. |
| E2 | Private transfer | Verify [immutable portions and replaceable heads](factory/session-archive.md), [destination isolation](factory/session-r2.md), receipts, budget and independent off-host restore. Preserve old bytes and uncertain requests. |
| E3 | Readers | A clean checkout must read old and new versions, [portable pages](factory/session-pages.md) and withdrawn links. Keep [compatible readers](factory/session-readers.md#reader-compatibility) for both eras. |
| E4 | Commits | Preserve the small `LLM-Trace` trailer and exact accepted cut. Compare every effect through interruption and retry. After an event-only commit, recover at that accepted tip with a compatible writer. |
| E5 | Serving | Keep a stable address for approved summaries discoverable from a fresh clone. Test withdrawal through an old URL and an unaffected neighbor. Approve full logs separately. Retain human promotion and pause unsafe delivery. |
| E6 | Retirement | Move generated pages and manifests out of Git only after checking historical references, backups and outstanding work. Check [VF-145](verification/findings.md#vf-145-the-old-recording-hooks-stay-until-this-repository-has-fully-moved-to-itl-agents) before removing launcher hooks. Preserve every recoverable version. |
