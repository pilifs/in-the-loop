# Session history in ITL

**Coordination plan · 1 January 2027 · starting line `10b682f74888`**

A reviewer should be able to open a commit, find the exact sessions and helpers that contributed,
see which actions finished and tell where evidence is missing. A later resume, correction or
withdrawal must leave the history explainable without giving anyone new access.

**Start here.** Check the [two fixed comparisons](#check-live-capture-evidence) before and after a
reader change. The [invented examples](#try-the-first-comparison) work on any checkout. Pick a
[ready slice](#work-log). Live capture, commit attribution, storage, hooks and release retain
their current owners. This plan grants no access to restricted material.

```sh
python3 factory test sessions s1-claude s1-codex
python3 lib/tools/replay.py run session-tools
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
| `unavailable` · 3 | Check local custody, holds, workspace, ITL binary and journal history. A changed tool report at a pinned head is an input change. Keep the original reference. Missing evidence cannot pass. |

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

The [commands](factory/commands/sessions.py) call the [comparison service](factory/services/session_comparison.py).
It uses local Git objects, jj for workspace selection, the installed ITL CLI and the host's
[verified redacted cuts](llm-dlc/tools/capture_store.py). It verifies the committed manifest,
cut identity, stream, generation, digest and size. It checks local closures, withdrawals,
reseals and holds on each read. It uses `itl impact --head` followed by a pinned
[`show --tools`](engine/cli/README.md#read-recorded-tools-in-a-program) without flushing the hook queue.
No provider starts, no remote download runs and no raw transcript is opened.

References are private, create-only files under `$XDG_STATE_HOME/in-the-loop/session-checks/`
(normally `~/.local/state/in-the-loop/session-checks/`), grouped by the shared Git directory.
They contain the revision, trailer number, workspace, journal head, counters and digests.
The integrity check detects damage. It supplies no independent authorization. The underlying
cut and journal must remain available. Cuts above 64 MiB or 100,000 rows are outside this check.

**Coverage limit.** [Capture normalization](llm-dlc/tools/trace_cut.py) happens before the cut
is sealed. The [Codex cut reader](factory/clients/session_tools.py) uses surviving command and
patch IDs. A failure flag survives, but exit codes, original fork markers and some calls do not.
A false error flag alone cannot prove success. Compare native decoding with the synthetic cases
too. These checks do not replace S7's independent inventory at a common cutoff.

## Work log

Use the [repository plan](restructure.md#migration-status) for folder moves and launcher work.
Keep these IDs stable. Before editing, record the owner, workspace and base on the row. Split a
large row before sharing it. Use **Prepared** for tested work awaiting admission, **Done** once
verified on the writer line, and **Blocked** with the missing decision and its owner. Record the
revision, checks and unresolved differences. Keep private inputs and identifiers out of this page.

| ID | State and owner | Depends on | Exit check |
| --- | --- | --- | --- |
| S1 · Tool comparison | Prepared · `session-foundation` | Existing tool report | [Two root readers](factory/clients/session_tools.py), [common comparison](engine/python/itl_sessions.py) and [replays](replays/session-tools/). Original `744ebb842133`, review `3bf33fb25b12` and [follow-up](#rechecking-the-first-comparison) `0da64f40d1fe`. Verify admission next. |
| S1.1 · Repeat a live comparison | Prepared · `session-foundation` on `c967be264876` | S1 | [Two references](#check-live-capture-evidence) repeated unchanged. [Tests](factory/test_session_comparison.py) include equal-count drift and unavailable evidence. Verify admission next. |
| S2 · Thread lineage | Ready · open | S1 interface | Reconcile one parent, a helper and a fork with copied calls. Keep the original positions. Attribute each new action once, including after resume. Refuse an uncertain boundary. |
| S3 · Antigravity | Ready · open | S1 interface | Read an invented, consistent database snapshot with stable tool IDs. Omit a middle step from its JSONL companion and reverse two results. Report the gap without pairing by order. |
| S4 · Responses and usage | Waiting · open | S2, S3 | Count each Claude message once across blocks. Keep Codex running totals separate from per-response usage. Show a missing count, a real zero, an interrupted response and two effects of one call. Compare with [turn accounting](engine/python/turns.md). |
| S5 · Launcher comparison | Waiting · open | S2, S4, [P4.2](restructure.md#agent-turns-across-clients) | Link attempts only with explicit evidence. Preserve a lost launch, compaction, cancellation and unmatched hooks. Show the same supported facts to a consumer without any provider installed. |
| S6 · Rebuildable index | Waiting · open | S2–S5 | Try local SQLite on invented snapshots. Compare incremental and clean rebuilds after append, truncation, rewrite, late helper and interrupted write. Measure scratch, memory and latency. Discard the index and repeat. |
| S7 · Historical comparison | Blocked · Filip and the data custodian | S6, [Q234 preflight](factory/session-preflight.md#later-export-and-invocation-for-filip) | Authorize a bounded immutable export and independent expected inventory at one cutoff. Reconcile [commit effects](factory/session-effects.md), retained versions, losses and all five store identities. Return approved conclusions and gaps only. |

**Next parallel work.** S2 owns [lineage and the Codex and Claude fixtures](#provider-evidence-for-s2). S3 owns the Antigravity
adapter and its fixtures. Agree on any change to the common observation shape before editing it.
Use the [test strategy](llm-dlc/regressions/strategies/session-tools.json) to see which cases already
exist. Keep ordinary examples synthetic. A passing fixture proves only the behavior it exercised.

## Try the first comparison

Run from a checkout. These commands read invented inputs and start no agent.

```sh
python3 lib/tools/replay.py run session-tools
python3 - <<'PY'
import json
from pathlib import Path
from engine.python.itl_sessions import compare
from factory.clients.session_tools import codex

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
| Core ITL | [`Observation`, `Snapshot`, `compare`](engine/python/itl_sessions.py) and [event identity](engine/python/itl_events.py) | Follow [C1](restructure.md#core) to `core/engine/python/`. Python 3.11+ and the standard library. Checkout API initially. No installed export yet. |
| Harness maintainers | [`claude(session_id, rows)` and `codex(session_id, rows)`](factory/clients/session_tools.py) accept decoded records from one supplied root snapshot | Follow the clients to `build/orchestration/clients/`. Depend on the common types and [hook ID convention](engine/cli/src/events/hooks.rs). No file search, subprocess or home directory access. |
| Hook and launcher owners | [`itl-tools/v1`](engine/cli/README.md#read-recorded-tools-in-a-program) and [launcher turn events](engine/python/turns.md) | Preserve the journal's [hook attribution](engine/cli/src/events.rs) and explicit attempt IDs. Hooks still signal lifecycle, enforce existing guards and observe some nested calls missing from logs. |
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

### Provider evidence for S2

These probes used disposable hooks and invented messages. Test actual provider formats only with
approved, independently selected evidence. The live readers stay unchanged.

- **Helpers.** ITL marked a Codex helper turn. [Claude helpers share root turns](engine/cli/src/events/turns.rs).
  In the stand-in, [`Events.lookup`](engine/python/itl_events.py) at the tool report's exact head
  returned `data.agent` on both Claude helper events. S2 should check those event IDs on the pinned
  history before proposing a new report field. A missing handle leaves ownership open.
- **Late results.** The hook reader paired a Claude result with its earlier start across prompt IDs.
  S1 keeps both turn handles and compares the named operation. A single result with structured
  `toolUseResult.interrupted` set to true reports cancellation. A row-level interruption spanning
  several results leaves the outcomes uncertain. Verify delayed and interrupted provider rows.
- **Intercepted patches.** [Codex hooks](engine/cli/src/events/hooks/codex.rs) closed the parent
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
