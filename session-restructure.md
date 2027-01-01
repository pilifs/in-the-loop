# Session history in ITL

**Coordination plan · 1 January 2027 · starting line `10b682f74888`**

A reviewer should be able to open a commit, find the exact sessions and helpers that contributed,
see which actions finished and tell where evidence is missing. A later resume, correction or
withdrawal must leave the history explainable without giving anyone new access.

**Start here.** The first comparison works on invented records. [Try it](#try-the-first-comparison),
then pick a [ready slice](#work-log). Live capture, commit attribution, storage, hooks and release
still use their current paths. This plan authorizes no switch or access to private material.

```sh
python3 factory guide session-restructure.md#work-log --full
python3 factory guide session-restructure.md#production-decisions --full
```

## Work log

Use the [repository plan](restructure.md#migration-status) for folder moves and launcher work.
Keep these IDs stable. Before editing, record the owner, workspace and base on the row. Split a
large row before sharing it. Use **Prepared** for tested work awaiting admission, **Done** once
verified on the writer line, and **Blocked** with the missing decision and its owner. Record the
revision, checks and unresolved differences. Keep private inputs and identifiers out of this page.

| ID | State and owner | Depends on | Exit check |
| --- | --- | --- | --- |
| S1 · Tool comparison | Prepared · `session-foundation` | Existing tool report | [Two root readers](factory/clients/session_tools.py), [common comparison](engine/python/itl_sessions.py) and [replays](replays/session-tools/). Ten [tests](factory/test_session_tools.py) passed in `af664482a9ed4881bff979bda9b0b582`. Verify admission next. |
| S2 · Thread lineage | Ready · open | S1 interface | Reconcile one parent, a helper and a fork with copied calls. Keep the original positions. Attribute each new action once, including after resume. Refuse an uncertain boundary. |
| S3 · Antigravity | Ready · open | S1 interface | Read an invented, consistent database snapshot with stable tool IDs. Omit a middle step from its JSONL companion and reverse two results. Report the gap without pairing by order. |
| S4 · Responses and usage | Waiting · open | S2, S3 | Count each Claude message once across blocks. Keep Codex running totals separate from per-response usage. Show a missing count, a real zero, an interrupted response and two effects of one call. Compare with [turn accounting](engine/python/turns.md). |
| S5 · Launcher comparison | Waiting · open | S2, S4, [P4.2](restructure.md#agent-turns-across-clients) | Link attempts only with explicit evidence. Preserve a lost launch, compaction, cancellation and unmatched hooks. Show the same supported facts to a consumer without any provider installed. |
| S6 · Rebuildable index | Waiting · open | S2–S5 | Try local SQLite on invented snapshots. Compare incremental and clean rebuilds after append, truncation, rewrite, late helper and interrupted write. Measure scratch, memory and latency. Discard the index and repeat. |
| S7 · Historical comparison | Blocked · Filip and the data custodian | S6, [Q234 preflight](factory/session-preflight.md#later-export-and-invocation-for-filip) | Authorize a bounded immutable export and independent expected inventory at one cutoff. Reconcile [commit effects](factory/session-effects.md), retained versions, losses and all five store identities. Return approved conclusions and gaps only. |

**Next parallel work.** S2 owns lineage and the Codex and Claude fixtures. S3 owns the Antigravity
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
  Only turns with basis `hooks` count. It derives the expected start and finish event IDs from the
  scoped call handle. All supplied ends must match. A wrong session, unsupported report, repeated
  hook event or malformed tool raises `ValueError` without echoing the input. Omitting the report
  records a gap. No component here authenticates the supplied report or establishes a common cutoff.
- `itl-session-tools/v1` keeps the two sources side by side. `agree` means the linked operation and
  known outcomes agree. `partial` identifies incomplete evidence. `conflict` preserves contradictory
  claims. `native-only` and `hook-only` identify unmatched operations. Inspect `gaps` as well as
  `counts`. Counts describe comparisons within one input, never coverage of a whole history.
- Native rows and blocks count from one in the supplied sequence. Pass a placeholder for an unreadable
  record so later positions stay accurate. Unknown record kinds leave gaps. S1 excludes Claude side
  chains and withholds a Codex snapshot with evidence of a fork or copied prefix. Verify the meaning
  of `subagent_history_start_ordinal` across versions before accepting any suffix.
- Treat handles, positions and joins as private. They can link observations. They grant no access and
  cannot serve as the independent aliases required by the [cut contract](factory/session-events.md#what-a-producer-supplies).
  Keep content under the existing redaction path. Use the writer's explicit stamp for commit attribution.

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
