# LLM traces

Every LLM session in this repo is published alongside the code it produced.
The aim is to make sharing LLM traces normal: a reader can see the code, the prompts,
the model's reasoning, and every tool call that led to each commit.

A session is Claude Code's, Codex's, or Antigravity's (`agy`). A Codex session's log is its rollout file (`~/.codex/sessions/YYYY/MM/DD/rollout-<time>-<session id>.jsonl`), and an Antigravity session's log is its untruncated transcript (`~/.gemini/antigravity-cli/brain/<conversation-id>/.system_generated/logs/transcript_full.jsonl`, discovered per workspace and parent/subagent link via `conversation_summaries.db`). All three are stored the same way: as they are, redacted, named by their SHA-256. Only reading differs: [`tools/codex_rollout.py`](tools/codex_rollout.py) and [`tools/agy_transcript.py`](tools/agy_transcript.py) give Codex rollouts and Antigravity transcripts as entries shaped like a Claude Code transcript's, one for one and in memory, so the summary, the manifest, the metrics and `check` read all three clients with the same code, and `manifest.client.tool` says which it was (`claude-code`, `codex`, or `agy`). A Codex session belongs to a checkout when it started in it (`session_meta.cwd`), and an Antigravity session when its `workspace_uris` include the checkout; the session that runs a command is named by `ANTIGRAVITY_CONVERSATION_ID`, `CODEX_THREAD_ID`, or `CLAUDE_CODE_SESSION_ID` (in that order, since a nested worker started from another client's session may inherit its variables unless stripped). A loop's run record names the thread or conversation that carried its session (`Codex thread THREAD carries session SESSION.` or `Agy conversation CONV carries session SESSION.`), which is how the record's published copy finds it. A thread that was only asked a question (possible until 2026-12-23, [retired](retired.md#questions-to-codex)) is not a session of the checkout: its record is the exchange file. A model with no row in `pricing.json` has tokens and no dollars, and a sum over it says how many calls it left out (`unpriced_calls`).

This page is the specification. [`llm-dlc/README.md`](README.md) has the procedure that agents follow, and the index of sessions.

## Layout

```
llm-dlc/index.json                                        checked in; one row per session
llm-dlc/traces/README.md                                  checked in; every session added up
llm-dlc/traces/metrics.json                               checked in; every session added up, as data
llm-dlc/traces/loops.json, loops.md                       checked in; the loops up to 2026-11-18 added up, kept as history
llm-dlc/pricing.json                                      checked in; list prices, written by hand
llm-dlc/allowlist.json                                    checked in; false positives by value, proposed and approved
llm-dlc/reviewed-findings.json                            checked in; false positives a person reviewed, by hash
llm-dlc/traces-readme-template.md                         checked in; the template for that README
llm-dlc/summary-template.md                               checked in; the template for summary.md
llm-dlc/session-notes/<session-id>.md                     checked in; optional, written by hand
llm-dlc/traces/<session-id>/manifest.json                 checked in
llm-dlc/traces/<session-id>/summary.md                    checked in
llm-dlc/traces/<session-id>/metrics.json                  checked in
llm-dlc/traces/<session-id>/runs/<record>.md              checked in; a loop run's record, redacted
llm-dlc/traces/<session-id>/logs/<sha256>.jsonl.gz        gitignored; uploaded to blob storage
llm-dlc/decisions/<name>.jsonl                            checked in; a parallel run's decisions, appended by decisions.py
llm-dlc/decisions/<name>.md                               checked in; the review view of that record, generated
llm-dlc/artifacts/YYYY/MM/DD/promotion-<id>.json          checked in; a promotion's summary, naming its private inventory
llm-dlc/publication-summary.schema.json                   checked in; what every such summary carries
```

- **Index:** the global manifest, a light list of every session with its title, time span, current log and the commits it made.
  It answers "which session made this commit" and "what happened in October" without opening every manifest.
  The same rows appear as a table in `llm-dlc/README.md`.
- **Traces overview:** `llm-dlc/traces/README.md`, totals and tables over all sessions: tokens, tools, commits and logs. It is rendered from the manifests and session notes alone, when it is published or asked for (see *Rendering* under [Workflow](#workflow)), and `check --rendered` fails if it does not match them.
- **Run record:** what `llm-dlc/tools/feature-loop.sh` wrote of one run in `llm-dlc/loop-summaries/<record>.md` (gitignored): the session it ran, the instruction, a line per commit and how the run ended. The record of a single run, the only kind there is now, stays private: it goes to the private archive and is never published. The records of the loops of before 2026-11-19 have a published copy, each line redacted by the transcripts' rules, beside the session the record's header names, and that session's `summary.md` lists them under *Loop runs*. `check` scans each copy: what the redactor would still change is an error, and what it leaves to judge a warning.
- **Session note:** a correction or context that the log and commits cannot give, such as work committed to another repo. It is written by hand, and appears as *Notes* near the top of `summary.md`.
- **Manifest:** the detailed metadata of one session, meaning one context window plus any windows after a compaction.
  It holds stats, the commits with their full messages, and every referenced log.
- **Summary:** the human-readable view of the session, rendered from `llm-dlc/summary-template.md`: each commit with the message the agent wrote, then each prompt with the final reply.
  It is in the same tree as the manifest, so the summary in a commit describes exactly the log that the commit points at.
- **Decision record:** what a parallel run's conductor decided without the user, and the questions it queued for them (`llm-dlc/loops/stream-conductor.md`, Design 3 and 4). One JSON line per change of state, validated against `llm-dlc/decisions/schema.json`; `llm-dlc/tools/decisions.py` writes it, and nobody edits it by hand. The review view beside it is rendered on every sync and by `regenerate`, and `check` fails if a record breaks the schema or the rules the schema can't state (seq order, ids that exist, a decision the conductor may not take alone, a review it wrote for the user), if its view does not match it, or if the redactor would still change something in it.
- **Log:** the full redacted transcript (prompts, responses, thinking, tool calls and results, and raw API request records), stored gzipped.
  Subagent transcripts are separate logs in the same folder, listed under `subagents`.

Metadata is split this way, a small global index plus a detailed file per session, for two reasons.
A session's manifest changes on every turn of that session only, so separate sessions never edit the same detailed file.
The index is small and fully derived, so a merge conflict in it is resolved by running `sync.py sync`.

## Identifiers

These are the stable part of the design. Everything else may change.

| Identifier | Definition | Properties |
|---|---|---|
| **Session ID** | The UUID that Claude Code assigns to a session, Codex to a thread, or Antigravity (`agy`) to a conversation | Names the folder |
| **Log ID** | `sha256` of the **uncompressed** redacted JSONL | Content-addressed: the file `<sha256>.jsonl.gz` never changes. A new state of the transcript is a new file. Any blob store keyed by the hash can serve it. |
| **Commit → trace** | One message line per session: `LLM-Trace: <session-id> sha256:<log-sha256>` | Standard git trailer syntax: `git interpret-trailers --parse` reads it |
| **Links** | Commits made before 2026-11-21 carry two lines above it: `LLM-Trace-Summary:` (the summary on GitHub, on the `main` branch) and `LLM-Trace-Log:` (the log on the CDN) | For readers only, and no longer written: both said where things would be after a promotion that had not happened yet. Tools ignore them, and take a commit with or without them. `sync.py trace REV` says what a commit's identifier resolves to now: the session, its summary, and its log, public at its URL, withdrawn, or pending and where it waits |
| **Trace → commits** | `manifest.commits[]`: each entry has a jj `change_id` (survives rewrites), plus `commit_id` (the git SHA) once the commit is immutable | Derived from the commit trailers on every sync, so the two directions agree |

**Invariants**, which `sync.py check` verifies:

1. Every `sha256:` in a commit message names a log whose content hashes to that value.
2. A log that a commit points at contains the whole conversation up to that commit.
   Logs are append-only: a later log of the same session starts with the exact bytes of every earlier one.
3. For a commit made with `jj trace-commit`, the `manifest.json` inside that commit's tree has the same `log.sha256` as the commit message.
   Older commits keep their manifest where the layout was at the time: `traces/<session-id>/manifest.json`, then `changes/traces/<session-id>/manifest.json`.
   This holds for a plain `jj commit` or `git commit` too, because a hook reopens the new commit and syncs into it. If `@` already holds trace files, the hook leaves the commit for the next sync, which stamps it with a newer log, and `check` notes that.
4. The tools never change a pushed (immutable) commit. A change gets its `LLM-Trace` line once, when it is committed.
5. `@` stays empty unless someone is working: only `commit` and `push` write tracked trace files, and `push` writes nothing after it pushes.
   So a pushed manifest does not know its own commit's SHA. The next commit records it.

**What a trace line means** (the user's decision, 2026-11-28, VF-079). A commit's `LLM-Trace` line says that the
session was at work when the commit was made. The writer includes the session that ran the command and can also
include other sessions recently active in that workspace. Older commits can carry lines assigned by author date.
Today `link_commits` needs a record that the session made an earlier mutable ancestor before adding its line there.

[`itl why REV`](../engine/cli/README.md#let-a-commit-name-its-session) shows the recorded sessions named in the
commit message and, for a merge, in the messages it brings in. There can be several or none. Those names alone
cannot tell you whose command made the commit. On the machine that made it, `sync.py trace REV` lists the
sessions the writer recorded for that change (`made by`). The writer attributes the change to a single session
only when all its records agree. A damaged session on that change or an unreadable change identifier leaves the
maker unknown. A damaged session on an identifiable different change has no effect. These records stay local.

The writer also keeps a private [operation receipt](../engine/cli/README.md#find-the-command-that-made-a-commit)
for `sync.py commit`. The optional `origin` v1 field sits beside the event data on the original `CommitPrepared` or
`LandingRequested` record. The same Git transaction pins both. The receipt identifies one command and its candidate
occurrence, the repository and workspace, original snapshot, effective source, tree and ordered parents. Separate
digests cover the sorted selected and generated path sets. A partial merge uses the selection after held files are
removed, even when the command returns 1. The caller observation carries private journal handles or an explicit gap.

A managed Codex attempt can supply a verified launch, selection, delivery and thread binding in place of a
native tool start. It cannot identify the committing turn. The optional private `integration` v1 field of a
workspace landing records the selected incoming tip, ordered resolutions, candidate and whether the writer
made a merge. The reader checks the ordered parents before following that relationship. An admission retry
refers back to the first request for the same frozen attempt.

This evidence has no authority over admission. It stays out of the request key, shared event data and dark feed.
Reading an existing request preserves its original observation. A request to integrate an incoming tip does not
inherit that tip's caller. Trace selection, sealing and publication continue independently.

The [landing relay](../factory/README.md) copies only declared landing facts from durable records after the
writer releases its lock. A missing or delayed copy cannot change admission. The [pinned reader](../engine/cli/README.md#pin-and-replay-a-commit-report)
checks shared and private evidence separately and deduplicates the same occurrence. A queued hook identifies
pending work only. The journal must confirm it before the command can link to an inspectable call.

**The session that makes a commit is one of them, wherever it was started.** `sync.py commit` syncs the session
that runs it (`ANTIGRAVITY_CONVERSATION_ID`, Codex's `CODEX_THREAD_ID`, or `CLAUDE_CODE_SESSION_ID`) even when its client keeps the transcript in
another workspace's project folder. Until
2026-12-03 a sync read only the checkout's own project folder, so a session started in one workspace and committing
from another left commits with no line of it, and `check` reported nothing (the advisor's session, 2026-12-02). The
command, and the hook that traces a plain commit, also record which session made which change, in
`commits-made.jsonl` in the state folder every workspace of the machine shares. `check` reads it: a change of this
line, not yet on `main`, that a session is on record as having made and that carries no line of it is a warning while
it can still be described (`sync.py sync SESSION` stamps it), and a note once a checkpoint has published it. The
record says who made a commit; a trace line still says only who was at work.

A log's bytes depend on the redaction rules, so `manifest.redaction_policy` records the version the current log was
made under. A new policy that changes a log produces a new log ID, and that manifest takes the new version; a log the
new rules leave as it is keeps its manifest as it was (until 2026-12-03 every manifest took the new number at its
next sync, and the first commit after a bump carried hundreds of manifests whose only change it was). The rules'
own version is `REDACTION_POLICY` in `redaction_rules.py`, and that no stored log would change under it is what
`check` verifies. Logs that commits already point at are kept.

## Manifest fields

| Field | Content |
|---|---|
| `schema` | `llm-trace-manifest/v1` |
| `session_id`, `status` | `open` if the transcript changed in the last 10 minutes when last synced, otherwise `ended` |
| `title`, `first_prompt`, `client`, `models` | What the session was and what ran it. `client` is `{tool, version}`, for example `claude-code` |
| `started`, `ended`, `duration_seconds` | Time span |
| `stats` | Turns, API calls, tool calls and errors, compactions, peak context tokens, and token usage (input, output, cache read, cache write) |
| `tools` | Count of calls per tool |
| `files_touched` | Files written by Edit and Write (repo-relative) |
| `context_windows[]` | The same stats for each window between compactions |
| `log` | The current log: `sha256`, `bytes`, `lines`, `gzip_bytes` and the local `path` |
| `subagents[]` | For each subagent: its stats and its own `log` |
| `commits[]` | Oldest first: `change_id`, `commit_id`, `immutable`, `summary` (null until described), `body` (the message without its summary line and trailers), `log_sha256` |
| `logs` | Every log still referenced (the current one, subagent logs, and each log a commit points at), keyed by `sha256`: `bytes`, `lines`, `gzip_bytes`, `url` once uploaded, and `withdrawn` (the reason) for a withdrawn snapshot, and `withheldOccurrence` for new withdrawals after a verified restore from restricted storage. `resealed` names the log this one was sealed again as before its upload ([Redaction](#redaction)): that log is listed too, with the `url`, and this one never has one |
| `redaction_policy`, `generator` | How the files were produced |

The manifest is derived data. It is rebuilt from the transcript on every sync, and `summarize()` runs on the redacted entries, so it can also be rebuilt from a published log. Changing its schema is cheap; the identifiers above are not.

## Metrics

`metrics.json` holds what a chart needs, so nobody has to parse a log to draw one. `sync.py` writes it when the session is rendered (at a promotion, a push, or a sync by hand: see *Rendering* under [Workflow](#workflow)), using `tools/metrics.py`, next to the summary it belongs to. Like the manifest it is derived data, and changing its schema is cheap.

It is a function of three inputs and nothing else: the session's current log, its manifest, and `llm-dlc/pricing.json`. So it contains no clock, and `check` rebuilds it and fails if it differs. `check` also fails if its token totals differ from the manifest's, which are counted by separate code, and warns about a model with no price. Free text (prompts, tool labels, error heads) is cut to 200 characters and redacted again after the cut, and the file is scanned like the summary. The file is JSON with one table row per line, so a commit's diff is the rows it added.

The file holds no row for a single model call or tool call. Until 2026-11-21 it did (`llm-trace-metrics/v1`, tables `calls[]` and `tools[]`), and those two tables were 48 MB of the 51 MB the 207 session files came to, 9 MB of them in one two-day session's file, rewritten whole each time. They are the same function of the same three inputs, so they are not stored anywhere: the file names their text by its length and SHA-256 (`events`), and `python3 llm-dlc/tools/sync.py events SESSION [--to FILE]` builds it again from the session's log, read from this workspace or from its public URL and checked against its name, and says whether it is the text the file names. It is, at the revision that rendered the file; under a later price list or `metrics.py` the rows can differ, and the command says so. The text is `llm-trace-metrics-events/v1`: `session_id`, `source`, `pricing_as_of`, and
- `calls[]`, each model call: `seq`, `agent`, `line`, `start`, `end`, `window`, `prompt`, `commit`, `model`, `effort`, `stop_reason`, `context_tokens`, usage, `thinking_ms`, `tools`;
- `tools[]`, each tool call: `seq`, `agent`, `line`, `name`, `call`, `prompt`, `commit`, `start`, `end`, `ms`, `status` (`ok`, `error`, `no_result`), `error_kind`, `result_chars`, `family` (the program, for Bash), `label`, `error`.

A file written before then is still read (`metrics.bounded` gives the same file from it, with no log needed), and the next rendering rewrites it; `check --rendered` reports one that is left.

**Session file** (`llm-trace-metrics/v2`):

| Field | Content |
|---|---|
| `source`, `pricing_as_of` | The log the file was built from, and the price list used. `withheld_subagents` names the subagents that it leaves out, if there are any (see *Logs that nobody may read*) |
| `totals` | Prompts, commands, commits, compactions, subagents, tool errors, peak context, and the usage block below |
| `after_last_commit` | The usage block for work no commit points at yet |
| `time` | `elapsed_ms`, `agent_ms`, `model_ms`, `tool_ms`, `busy_ms`, `compaction_ms`, `paused_ms` (see *Time*) |
| `reported` | What Claude Code itself counted, or null (see *Cost*) |
| `by_model`, `by_effort`, `by_tool`, `by_bash_family`, `by_cache_cause` | Group totals, most expensive or most used first |
| `by_day[]` | The usage block of the model calls that started on each UTC day |
| `windows[]` | One row per context window: span, prompts, peak context, usage |
| `compactions[]` | `ts`, `line`, `window` (the one it starts), `trigger`, `pre_tokens`, `post_tokens`, `ms` |
| `pauses[]` | Gaps of 30 minutes or more between records: `start`, `end`, `ms`, `after_prompt` |
| `commits[]` | Oldest first: `change_id`, `summary`, log sizes, `ts`, and the prompts, agent time and usage since the commit before |
| `prompts[]` | Each thing that started work: `kind` (`human`, `command`, `task_notification`), `text`, `chars`, `window`, `commit`, its usage, models and time, and of its model calls the `peak_context_tokens` (the session's own agent), the `efforts`, and `by_model[]` (`model`, `api_calls`, `usd`) |
| `cache_events[]` | Each large cache write and why it happened (see *Cache events*) |
| `events` | The per-call tables this file leaves out: `schema`, the number of `calls` and `tools`, and the `bytes` and `sha256` of their text |

The **usage block** is the same everywhere: `api_calls`, `tool_calls`, `input_tokens`, `output_tokens`, `thinking_tokens` (part of the output), `cache_read_tokens`, `cache_write_tokens` (which is `cache_write_5m_tokens` plus `cache_write_1h_tokens`), `usd`, `uncached_usd` and `unpriced_calls`. A row's numbers add up: the usage of `prompts[]`, of `windows[]`, and of `commits[]` plus `after_last_commit` each equal `totals`.

**Rollup** (`llm-dlc/traces/metrics.json`, `llm-trace-metrics-rollup/v2`): the same totals, time and groups over all sessions, plus `by_day`, `sessions[]` and `commits[]`, where a commit that several sessions worked on is one row naming each of them. It is a function of the session files and the manifests, and each sum in it is the sum of the sessions' own figures. Its `by_tool` and `by_bash_family` rows have no `median_ms`, which `v1` had: a median over all sessions cannot be had from each session's median, and each session's file has its own.

**Loops** (`llm-dlc/traces/loops.json` and `loops.md`): what the unattended loops up to 18 November 2026 cost and produced. Both stay as they were last computed ([why](retired.md#loop-statistics)). The page explains its tables.

**How rows connect.** `prompt`, `commit`, `window`, `call` and `seq` are indexes into the tables of the same file. `line` is the line of the session's log, counted from 1, so any row can be found in the log. A commit's log is a prefix of the session's log and redaction works line by line, so the line count of that log says which calls came before the commit, even when the two logs were made under different redaction policies. A commit whose log was withdrawn has no line count and shows no work; that work moves to the next commit. Subagent rows have an `agent` id. Their `line` is in the subagent's own log, and they are placed in a prompt by time.

**Logs that nobody may read.** A person can withdraw a log, and the redaction rules can refuse it after a rule changed. Both close it, and often only this machine knows. The pages then go without it: a subagent's work is missing from the totals and the subagent is named in `source`, a commit shows no work, and a session whose current log is closed keeps its page as it was. The manifest doesn't change. A log that is simply missing still stops the render. If the rules pass a refused log later, it's back with the session's next render. `check --rendered` holds the named subagents against the manifest and against what this machine knows. A fresh clone can't tell a log that was closed later from an open one, and takes the page's word.

**Cost.** `usd` is tokens times the list price, and `uncached_usd` is what the same calls would cost if nothing were cached. Both are estimates of list price, not a bill: fast mode and web search are not priced. Logs leave out some calls, namely compactions and Haiku side calls, so the sum of `calls[]` is lower than the real cost. Claude Code writes its own count in a `cost-state` record when a session stops, and `reported` keeps the last one: `usd`, per-model usage, `api_ms`, `tool_ms`, lines changed, and `unattributed_usd`, the part of that cost that no call in the log explains. A session that has not stopped yet has no `reported`. That count is the session's running total, carried over every resume, so it is never a run's cost by itself. What a run's own turns cost is a third record, kept outside the traces as the run goes: `llm-dlc/tools/session_costs.py` records each turn's own cost with the session's total beside it (`turn-cost/v1`, in the run's directory and the session's ledger under `llm-dlc/loop-summaries/`, neither committed), from the client's count for Claude Code and from the thread's or conversation's priced calls for Codex and Antigravity (`agy`). The Proof Workflow's spend cap reads that record.

**Time.** `agent_ms` is the span from a prompt to the last record of its turn, summed over prompts. `model_ms` is the time covered by at least one model call, from the request to the last block of the response. `tool_ms` is the same for tool calls, and `busy_ms` for either. These are unions because tool calls run in parallel, so a sum would count overlapping time twice. `tool_ms` comes from timestamps, so it includes time spent waiting for a person to approve a call; `reported.tool_ms` does not.

**Cache events.** A call starts an event if it read under half of the previous call's context, which means the cached prefix was lost, or if it wrote 20,000 tokens or more with the prefix intact. `cause` is the first of these that applies, and `also` lists the others:

| Cause | Meaning |
|---|---|
| `session_start` | The first call of a session or subagent |
| `compaction` | A compaction came between this call and the last |
| `model_switch` | The model changed; caches belong to one model |
| `cache_expired` | The last call started longer ago than the TTL: an hour once the session has written a 1-hour entry, otherwise 5 minutes |
| `effort_change` | The effort level changed |
| `unexplained` | The prefix was lost and the log does not say why |
| `large_input` | One large input, such as a skill or a big tool result. `after_tools` names what the previous call ran, `later_calls` counts the calls in the window that read it again, and `reread_usd` is what those reads cost |

`tokens` is the size of the write, `write_usd` its cost, and `excess_usd` what it cost above reading the same tokens from the cache.

## Workflow

`.claude/settings.json` runs two hooks, and `sync.py` does the rest:

- **End of a turn or session** (`Stop`, `SessionEnd`, `sync.py hook`): asks the integration service to capture the session's log, and leaves the repo alone. It does nothing in a clone without that service. Nothing depends on it: a transcript stays on disk until a commit or push records it.
- **After a shell command** (`PostToolUse`, `sync.py hook-commit`): if the command was a plain `jj commit`, `jj new` or `git commit`, traces the new commit as below.
- **Codex.** Both commands read the same payload from Codex, whose `transcript_path` is the session's rollout: from `.codex/hooks.json` in a checkout a person trusts and has reviewed the hooks of, and from `tools/agent_client.py` after each turn of a loop it carried, where Codex would not load a project's hooks.
- **Antigravity (`agy`).** `.agents/hooks.json` wires three hooks using Antigravity's camelCase payloads: `PreToolUse` runs `tools/agy_guard.py` (empty stdout on allowed calls per `agy` 1.5.25's contract, JSON `{"decision": "deny", "reason": "..."}` on blocked person-only commands/files and secrets), `PostToolUse` runs `sync.py hook-commit`, and `Stop` runs `sync.py hook` (both prefer sibling `transcript_full.jsonl` over `transcript.jsonl` and print `{}`). [`agy_client.py`](../build/orchestration/clients/agy_client.py) also invokes both post-turn hooks idempotently for headless `agy -p` turns.
- **On a commit** (`sync.py commit`): syncs each session whose inputs or outputs changed since it was last synced, which always includes the one committing, wherever its transcript is on this machine (named by Antigravity in `ANTIGRAVITY_CONVERSATION_ID`, by Codex in `CODEX_THREAD_ID`, or by Claude Code in `CLAUDE_CODE_SESSION_ID`; besides any of the checkout's own whose transcript changed in the last 10 minutes); a session left alone is one that syncing again would not change (see [Local caches](#local-caches)). For each, it redacts what the transcript gained since the last commit, stores a new log snapshot, rewrites the manifest, the summary, the metrics, the index and the overview (each file only if its content changed, and the files over all sessions once, after the last session), stamps the `LLM-Trace` lines, and deletes logs that nothing points at. Earlier changes made in a session get a line only if they lack one. After `jj new` it runs `check` on the result, with the caches below, so the check costs what the commit added rather than the whole history: it prints errors and warnings, counts the notes, and fails if there is an error, though the commit stands. A plain `jj commit` traced by the hook is not checked. With `--only PATH ...` the commit is made beside the working copy and `@` is never the commit: a new change on the line, which is `@`'s first parent, takes what `@` changes in the named paths; `@` is moved on top of it, beside its other parents when it is a merge in progress, and keeps its change id, its description and every other change, so no file on disk is written and nothing another session left is in any commit. The sync stamps that change and lists it, and the trace files it writes go into the commit exactly as written; `@` is stamped for nobody. The command prints, for each path, `in the commit: PATH` or `NOT in the commit: PATH: WHY`, and exits 1 when a path had a change the commit does not hold (a change made on top of a merge in progress whose other side changed the same part of the file) or when no path has a change, in which case no commit is made. A named file is taken whole.
- **On a push** (`sync.py push`): does the same, stamping `@` for every session with log that no commit points at, runs `check`, uploads the logs, runs `check` again, and freezes `@` as a *Record session traces* commit. It makes that commit only if a log or upload is new, so a repeated push changes nothing. The first `check` runs before anything is uploaded, and the upload itself refuses a log in which the current redaction rules would still change something, so a leak that the rules know about cannot reach the CDN. The second `check` reads the files on disk, so before `jj git push` a last gate reads the revisions the push would move bookmarks to (those named by `--bookmark`, `-r`, `-c` or `--all`, otherwise every bookmark ahead of the remote ones) from git: each must hold, byte for byte, the trace files that `check` read (manifests, summaries, metrics, session notes, the index, the overview, the rollup, the two loops files and the two review lists), and no other file where those live, such as a log; and every `LLM-Trace` line of a commit that the push makes public must name a log whose manifest records its URL, or that was withdrawn. Otherwise nothing is pushed. It costs one `git ls-tree` per revision and a hash of each of those files.
- **Rendering.** The files generated from the manifests and the logs are a session's `summary.md` and `metrics.json` and, over all sessions, `index.json`, the table in `llm-dlc/README.md`, `traces/README.md`, `traces/metrics.json` and the loops' two files. Until 2026-11-21 every commit rewrote them: twelve generated files a commit, megabytes of them for a long session, and a conflict in the global ones at every merge of two lines. Since then a commit and the commit hook write the session's `manifest.json` alone (and a session's first commit its summary and metrics, so that links to them resolve). The rest is rendered when it is published or asked for: by `sync.py release render`, by `sync.py push`, and on demand by `sync.py sync` (also spelled `sync.py render`) and `sync.py regenerate`. A session whose transcript is in another workspace's folder, as every session is for a promotion's candidate, is rendered from its stored current log and its manifest, which records the workspace path the summary shortens file names by. So on `develop` these files describe the sessions as they were at the last promotion, and on `main` they are current. `check` compares them with their inputs only when asked (`check --rendered`, as a promotion and a push ask); it always scans them for what the redactor would change, and always checks the manifests, the logs and the trailers.
- **After a merge** (`sync.py regenerate`): the generated files are rewritten from the session files, and a session's manifest that both lines wrote is merged first (`trace_publication.py`). One line that froze the manifest and only recorded addresses, beside one that went on, gives the growing side with the addresses. Two snapshots of one session, as when a standing session commits from its own workspace while another checkout's commits sync it too, are merged as a union: what is derived from the log is the later snapshot's (by the session's last activity, then the redaction policy, then the log's size), the commits are both sides', and the union keeps referenced logs, logs with publication URLs, and withdrawals from either side. Only a real disagreement is left in conflict for the session's own sync or a person: one log given two sizes or two addresses, one current log described two ways, or two current logs of the same moment. Until 2026-12-03 only the first case was merged, and the second conflicted at every landing. A session's `summary.md` and `metrics.json` that both lines rendered (each line's first commit for a session writes them, so two lines that met the session after they parted both did) are then rendered again from the merged manifest and the inputs required by the rendering, resolved individually from verified custody. A session whose log has no verified copy keeps the two in conflict, and `regenerate` says which log: a summary of some other log is not written in its place.
- **A landing's time.** The queue and `single_run.py land` share one attempt in `llm-dlc/loop-summaries/single-RUN/landings.jsonl`. The writer records admission and checkout. [The timing reader](../build/landing/landing_timing.py) also understands older records with separate stages for merge, regeneration and checks. Use `python3 factory change show REV` to see outstanding follow-up work.
- **A finding's id in a commit message or a log.** A finding is written under a provisional id (`VF-NEW-` and a slug) and numbered on the line by the writer's `finding-numbers` projection. Numbering updates citations in tracked pages and code. Commit messages, session logs, collected results, phase records and saved replay data keep their original ids. A replay can depend on the provisional id it was given. The map in `verification/finding-ids.json`, committed with the numbering, resolves each id to its number (`finding_numbers.py resolve ID`).
- **What a review found, and the list it reaches.** A Proof Workflow review's `review.json` carries `findings` when it was published on or after 2026-12-04 (the list reads every record's claims, so an earlier review's are listed all the same): each claim registered as a `Remaining defect`, each claim the fix side did not bear out and each question for the maintainers, with an id (`RC-` and ten hex digits) made from the pull request, the two revisions, the kind of finding and the claim, so that publishing again writes the same ids (`tools/review_findings.py`). The writer's `candidate-page` projection generates `verification/review-candidates.md` from the admitted review records and decisions. Never edit the page by hand. `verification/review-candidates.json` (`review-candidates/v1`) holds what was decided about a candidate, and no publication writes it. Records from before the judgments have a classification: why, the evidence, who and when, the digest of the observations it was made for, and the entry of the register that holds it. The historical register of upstream investigations is VF-065 in `verification/findings.md`, written by hand; an entry there that cites a candidate's id marks the candidate as registered.

- **What a result is worth.** The session that ran the proof [judges it](finding-confirmation.md) in the case's `judgments.json` (`judgments/v1`, `tools/judged_results.py`). The projection `candidate-page` turns each judgment into a full assessment in `verification/review-candidates.json` when the case lands, and adds a revision when its evidence or the newest release says something else. Filing choices are separate and only a person's. An earlier assessment of a claim that a narrower one leaves out keeps its scope.
- **A run's record when a login runs out.** The loop's record of a run (`loop-summaries/*-single-NAME.md`, published redacted) ends with `Stopped STAMP: a person must sign in (WHEN): the client's words; session ID keeps what it had.`, a `Stopped` line as any other. The loop's exit status is then 4, and the run's state holds `needs` until it is started again (`tools/single_run.py`).
- **Archived dead letters.** A person or watcher can use `brief_queue.py archive --entry NAME OUTCOME REASON` for an entry that a provider stop holds, or that was set aside in a round sealed before December 2026. Choose `recovered`, `superseded`, `policy-held` or `successor-planned`. Repeat `--entry` to apply decisions together. `--dry-run` previews them. Repeating a decision is harmless. A conflicting decision or ineligible entry rejects the whole request.
  The queue keeps each original blocker, hold, generation, run and round binding. The archive decision adds an actor, time, outcome and reason in the queue, its entry history and an `archive-dead-letter` journal row. The ordinary list omits these entries. `list --archived --json` includes their original records. The viewer labels these cases archived and excludes them from its active dead-letter count. Archival gives no permission to restart a session or to reuse held material.
- **The brief queue's records.** The queue itself (`loop-summaries/queue.json`) is not committed; every change to it is a line of its log, committed by the command that wrote it (`add`, `set`, `move`, `remove`, `hold NAME`, `release`, and `next` for its steps) with `commit --only`, so a line never rides in another session's commit. An entry that is set aside gets a `dead-letter` line with its blocker, the line's commit and its place, then a `hold-entry` line, and `release` when it is put back. Older lines also hold `unblocked`, `reopen`, `reassess`, `family` and the steps of rounds, which nothing writes any more. `loops/dead-letter-holds.json` names the batches whose published reviews are not rewritten. The queue's two locks leave a note of their holder beside them (`queue.lock.holder`, `queue.next.lock.holder`), which is not committed (`tools/brief_queue.py`, `tools/dead_letter.py`, `tools/queue_lock.py`).

  **The log's form.** Since 2026-12-07 each line of the log is a file of its own, `loops/queue-journal/DAY/STAMP-DIGEST.json`: `DAY` is `YYYY-MM-DD`, `STAMP` the UTC time to the microsecond (`YYYYMMDDTHHMMSS.ffffffZ`), chosen after every name the folder already has, and `DIGEST` the first 12 hex digits of the SHA-256 of the line; the file holds that one JSON line and its newline. Two sessions that log at once, from two working copies or in one, add two different files, so their changes merge with no conflict (on 2026-12-07 at 22:14Z a round's staging and a watcher's `set`, appended to one file, met as a conflict that was resolved by hand). The lines before that date stay in `loops/queue.jsonl`, frozen: nothing writes it again. The log is that file, then the folder's files in the order of their paths. `tools/queue_state.py` is its one writer and its one reader (`journal_rows`, `journal_lines`, `journal_bytes_at` for a revision); a file is written beside the queue's state and moved into place, so no snapshot sees part of a line. A queue command's commit names the folder (`commit --only llm-dlc/loops/queue-journal`). `python3 llm-dlc/tools/queue_history.py` with no file replays the checkout's whole log.
- **This machine’s home path** (2026-12-07). Commit messages, briefs, results pages, queue and setup records, and reasons for review or allow-list decisions may name the home directory as written, including the dashed spelling used for a client’s project folder. Git keeps the original commit text. The trace manifest and the pages rendered from it show `~` and `-home-user` in copies of that text and in withdrawal annotations. Published session logs use the same replacements automatically. The queue and setup tools continue to produce portable paths in their generated records. [Operating notes](operating-notes.md#home-paths-in-repository-records-and-session-logs)
- **What `check` says besides the traces** (VF-053): an example whose `records/` hold more than 50 loose per-case files in one `cases/` folder is an error, with the command that packs them (`examples/tools/targets/case_pack.py pack ID`; the bytes stay in the repository, in one file a folder); more than 2,000 files under one example's `records/`, or 1,000 entries in one of its folders, is a warning. One hundred commits of the line on neither `develop` nor `main` is a warning too: a checkpoint publishes them. So is a verification result submitted since 2026-11-22 whose `result.json` is over 256 KiB (`verification/layout.py`): a receipt lists every output file, and one that lists thousands says its job should pack them.
- **One at a time** (`Operation` in `sync.py`). The commands `sync`, `commit`, `push`, `upload`, `unpublish`, `stamp`, `allow`, `review`, `delegate`, `init` and the commit hook use an exclusive lock on the repository for writes. Nested calls on one thread share the lock, journal and pending decisions. Another thread takes its own lock. The commands `allow`, `review` and `delegate` give the lock back before committing their decisions, since the commit writer takes the lock itself. The commands `check` and `scan` hold a shared lock, so they never read a sync half done. A command that finds it held says which command holds it and waits; the commit hook waits at most 15 s and otherwise leaves the commit to the next sync, which stamps it anyway. The Stop hook takes no lock: it writes only its own cursor. Before each step that an interruption would leave half done, the command writes it to a journal, and clears it after: the commit hook's switch of the working copy to the commit it records, a commit's describe-to-`jj new`, a sync's sessions and global files, and a push's stages. A command that is killed leaves the journal behind, and the next writing command recovers it before it starts: it puts the working copy back if it is still on the recorded commit, rebuilds the global files, and names what an interrupted commit or push left to be run again. SIGTERM and SIGHUP (a hook's 60 s timeout, a closed terminal) unwind like Ctrl-C, so the working copy is put back at once. The lock is `flock`, released by the kernel when its holder dies, and it, the journal and the holder's name are local, in `~/.local/state/llm-traces/locks/`, keyed by the repository's path. Taking the lock costs about 0.1 ms, and the first journaled step one `jj op log` call (about 11 ms), which the journal records so `jj op log` can show what an interrupted command did.

```bash
python3 llm-dlc/tools/sync.py init      # once per clone: jj file-size limit and the two aliases below
jj trace-commit -m "Summary line" -m "Body"   # finish @; its message and its manifest point at the same log
jj trace-push --bookmark main          # record outstanding traces, upload, check, push; leaves @ empty
python3 llm-dlc/tools/sync.py check     # verify hashes, trailers (in the history of @) and redaction
python3 llm-dlc/tools/sync.py check --from REV  # only the trace lines and logs that the commits after REV bring, as a run asks at its end
python3 llm-dlc/tools/sync.py check --rendered  # and that every generated file is what its inputs give, as a promotion asks
python3 llm-dlc/tools/sync.py render    # bring the summaries, metrics, index and overview up to date now (the same as `sync`)
python3 llm-dlc/tools/sync.py trace REV # what a commit's LLM-Trace line resolves to: session, summary, and the log's state
python3 llm-dlc/tools/sync.py regenerate  # after a merge: rewrite the generated trace files and decision views, settling their conflicts
python3 llm-dlc/tools/sync.py check --full  # the same, trusting no cached result (LLM_TRACES_FULL=1 for sync and push too)
python3 llm-dlc/tools/sync.py scan      # preview a publish: what was redacted, what to look at (writes nothing)
python3 llm-dlc/tools/sync.py sync --all  # backfill every session of this repo (plain `sync`: only those that changed)
python3 llm-dlc/tools/sync.py perf      # where the last commands' time went (LLM_TRACES_PERF=1 prints it as each ends)
jj log -r 'description(substring:"LLM-Trace:")'   # changes that have traces
```

Plain `jj commit` and `jj describe` also work. The hook adds the `LLM-Trace` lines on the next turn.

The [queue state store and transition table](../build/orchestration/queue/queue_state.py) define the versioned queue format and the roles allowed to change a brief's lifecycle or the global hold. The [JSON schema](../build/orchestration/queue/queue.schema.json) describes the durable file. The store migrates legacy input on read and persists version 1 on the next successful write. Reads of a landed file use one ordered committed parent throughout the observation. A concurrent withdrawal keeps its place and a human hold keeps its issuer; an outstanding transition intent is settled under the queue lock before the next save. If the intent is damaged, or a file in the queue's log holds something else, nothing is written to the log, the intent stays and every further save stops until a person has looked at it. The watcher drains old writers before landing a format change.

At the first deployment of queue format 1, let in-flight writers finish and stop older watcher processes before allowing a new writer to save. A hold prevents admission but does not finish an in-flight save. Copy the queue and journal together at that point and run `python3 llm-dlc/tools/queue_history.py JOURNAL --snapshot QUEUE --root CHECKOUT` with the checkout holding the matching records. The report must have an empty `differences` list. Reading migrates the snapshot in memory. The first successful write persists version 1; ongoing writers must then use that version.

## The brief queue’s turn

Each workspace has one turn. [`queue_order.turns`](../build/orchestration/queue/queue_order.py) gives it to the first unfinished brief of that
workspace, in the queue’s order, that has begun and was not moved back, else to the first unfinished one. A brief keeps
the turn until its work has landed. Briefs in different workspaces run side by side, and an
[early setup](early-setup.md) can run ahead of its turn. Landings stay one at a time.

The order is a person’s or the watcher’s to change, and nothing else changes it.

- **Moving a brief.** `brief_queue.py move` also takes one that has begun, while no run of it is at work and nothing of
  it waits to land. The entry is then marked `parked` with the time and who moved it, and the brief waits at its new
  place. When it has the turn again the mark ends.
- **An agent that may be at work** keeps its brief in place. `move`, `hold NAME` and `remove` refuse while a run is at work, and also
  while the state of one can't be read. They name the file then and change nothing.
- **An interrupted domain run** can wait the same way. The queue requires an immediate stop request for the selected leg,
  a matching completed writer command and exit 130 receipt for that generation, no live controller or loop lock, and a
  clean registered workspace. The workspace’s head must descend from the start revision and be on the admitted line. The
  writer checks the line and pinned private preparations beyond that revision for commits tracing the session. A review
  launch or review record prevents it. The mark keeps the run’s name and its end receipt, so the checkout is free without
  a landing or a review. When the brief has the turn again, `next` names the run, which continues the original session
  from the current admitted parent. The next leg restores normal review and landing.
- **Setting a brief aside.** `hold NAME` takes one brief out of turn and keeps its state, runs and place. `release NAME`
  puts it back. One that had begun then waits behind the brief at work in its workspace. A stop by a provider’s filter
  (`--policy provider-filter-stop`) is not released. A person can make one exception: `release NAME --end-review` ends a
  stopped review that has finished and committed at least one round, before any final pass. The brief goes on to its
  author’s final pass. Its history keeps the stop, the rounds that never finished, and who ended the review. The stopped
  session stays flagged, and no run starts with it. No other review of that work starts either, under any name, client or
  model, until it has landed.
- **Holding the queue.** `hold` lets what is under way finish and land, and nothing new starts until `resume`, in any
  workspace. That includes a review, a final pass and a restart of a brief at work. A hold a person set is not ended from
  inside a run, and a session’s hold never takes the place of a person’s. A brief with `holdAfter=yes` holds the queue
  when it is done, and also when it is set aside after it has begun.
- **Planning a hold.** `hold --after NAME ...` holds the queue once every brief named has landed, or was set aside or
  removed. It is accepted while they run and lasts across sessions. Until then the workspace of a brief that is over
  starts nothing more. A brief whose domain run has started when it takes effect goes on to its review, final pass and
  landing. One that is still in its setup lands that setup and waits.
  `--finish-setup NAME` lets an early setup under way get ready. `status` shows the plan before it takes effect.

A start blocked by unlanded workspace commits becomes eligible again once that workspace’s head is on the line. The
original failure remains in the journal and normal start checks still apply. Other start errors still require attention.

**Looks.** `brief_queue.py watch` is for a watcher with no run of its own to wait on. It looks every 30 seconds and
returns when a job came back, a preparation moved, a submission arrived, or a phase ended that is not landed.
`single_run.py wait` looks for the same things beside a run. Neither lands work or starts a brief’s next phase: that
is `next`, which the watcher runs. Both can start an early setup that a brief allows.

Until December 2026 the queue worked in families of entries, and a brief could hand cases to separate sessions in rounds
([retired workflows](retired.md#families-and-rounds)). The records of finished rounds stay under `loops/rounds/` as
plain JSON.

## Storage

Logs are gitignored in the repo and published on Cloudflare at a deterministic URL:

```
https://terminalvalue.net/raw-traces/<session-id>/<sha256>.jsonl.gz
```

so anyone can turn the `LLM-Trace:` line of a commit into a download, then check it:

```bash
curl -s https://terminalvalue.net/raw-traces/<sid>/<sha>.jsonl.gz | gunzip | sha256sum   # equals <sha>
```

- **R2 bucket `llm-traces`** holds the files. The object key is the URL path.
- **Worker `raw-traces`** ([`llm-dlc/infra/cdn/`](infra/cdn)) serves them on the route `terminalvalue.net/raw-traces/*`.
  It runs ahead of the Pages site on the same domain, so the site is unaffected and a site deploy cannot remove the logs.
  It is read-only (GET and HEAD only), rejects keys that are not `<uuid>/<64 hex>.jsonl.gz`, serves `application/gzip` without re-encoding, and caches each log at the edge forever (`immutable`).
- **`sync.py upload`** uploads only the logs that commits point at, plus subagent logs; it skips `@`, whose log changes every turn.
  After each upload it downloads the log again through the CDN, verifies its SHA-256, and only then records the URL in `manifest.logs[<sha256>].url`.
  It handles four logs at once (`LLM_TRACES_UPLOAD_JOBS`), so that the CDN reads overlap, and puts each log in R2 through R2's S3 API, signed with SigV4 from an R2 API token in `~/.config/llm-traces/r2-credentials` (`account_id=`, `access_key_id=` and `secret_access_key=` lines; create the token under R2 → Manage R2 API Tokens with *Object Read & Write* on the bucket `llm-traces` only). Every one of those requests, the CDN reads included, is admitted by the host's transfer budget (see [Original outputs](#original-outputs), *One transfer budget*), which also bounds the puts at two at once whatever `LLM_TRACES_PUT_JOBS` says. A put only creates: a log is named by its content, so an object already under its name is never written over, and when the CDN then serves other bytes there the upload fails and names it as a case for a person (`transfers.py attention`). Without that file it falls back to wrangler, one put at a time, since every wrangler process shares one OAuth login. Wrangler's put replaces whatever is under a name, so the fallback asks the bucket first (`wrangler r2 object get`) and sends nothing unless the name is free: the same bytes there are a put already done, other bytes are refused, and no answer is refused too (until 2026-12-03 the fallback wrote over an object; two uploaders that both find a name free can still both put, since wrangler has no put that only creates). `unpublish` deletes the same way. Before a put it verifies the stored `.gz` file against the log's name and scans the log, through the caches `check` keeps (by the `.gz` bytes, then by content), so a log `check` has just scanned is not scanned again; `LLM_TRACES_FULL=1` reads and scans everything. Each URL goes into its manifest as soon as the CDN serves the log, so an interrupted push keeps what it verified.
  `~/.local/state/llm-traces/uploads.json` is the upload record, local to the machine: each log a push started to upload, as *attempted* (written before the put, so the object may be in R2) or *verified* (the CDN served its content afterwards). A log not in it was never attempted from there. The next push names the logs an interrupted one may have uploaded; the manifests and the CDN still decide what is uploaded, and `unpublish` removes the log's entry.
  `jj trace-push` runs the upload before pushing, and its last gate refuses to push a commit that points at a log with no recorded URL, so no pushed commit points at a log nobody else can fetch.
- **`sync.py check --remote`** downloads every recorded upload again and checks its hash.
- **`sync.py unpublish <sid> <sha256> [--reason TEXT]`** takes a log down, for example after a redaction miss. Only a person can run it, from their own terminal. It deletes the R2 object, purges the URL from every edge cache, and removes the URL from the manifest. With a reason, withdrawal first requires the watcher to verify a restore of the exact snapshot. The manifest records the reason and the restricted archive occurrence. The local copy stays. The same custody check applies to `review withhold`, `delegate withhold` and withholding through `mask`. Each of these, and `unpublish` with or without a reason, also records a publication fact for the machine (`~/.local/state/llm-traces/facts/publications.jsonl`: `withdrawn`, or `unpublished` when no reason was given), and the latest fact for a log stands over the fact of its upload. The uploader skips withdrawn snapshots, and refuses one that is on record as withdrawn on this machine whatever the manifest of the asking checkout says: a log withheld in one workspace is sent from none.
  Purging needs a Cloudflare API token that wrangler's login cannot grant. Create one with the permissions *Zone → Zone → Read* and *Zone → Cache Purge → Purge* for the zone only, and save it as `~/.config/llm-traces/cloudflare-token` (mode 600). Redaction removes the token from logs.

Deploying the Worker: `cd llm-dlc/infra/cdn && npx wrangler deploy`. Wrangler 4.149 uploads the script, then fails with error 10007 before it creates the route.
The route (`terminalvalue.net/raw-traces/*` → `raw-traces`) was created through the zone's Workers Routes API and already exists, so redeploys only need the script upload.

**History note.** Redaction policy 6 (2026-11-22) replaces the reasoning Codex records encrypted by OpenAI (`encrypted_content`). It was never readable and never a credential, but each blob was a fresh `long-token` warning that no evidence could vouch for: an Astra run left some sixty a day for a person to approve. Logs published before keep their blobs, and `check` audits them as it does any policy change. Redaction policy 7 (2026-11-23) removes the same ciphertext where an agent quoted it in text, in a command's arguments, a tool's output or a file it wrote, by its Fernet form (`gAAAAA` and at least 60 more URL-safe base64 characters). Neither policy audits older logs for it as a leak: a blob is no secret, and a log stored before keeps its `long-token` warnings.

Redaction policy 5 (2026-11-18) added the account identifiers and the account usage that Codex records, before any Codex session's log was stored: the first test logs of a Codex session, never published, held the OpenAI user id, the ChatGPT account id and the credit balance, which policy 4 left in and `check` did not flag. No published log changed: `sync.py stamp --equivalent` found the same results under both policies for every transcript, log and published file there was.

Redaction policy 4 (2026-10-31) added the hostname, Windows account names, account identifiers inside strings, third-party emails, wrangler's tokens and the broader credential formats above, after a review found the Anthropic organization UUID, the hostname and a third-party email in the logs of the first session. Those logs are policy 3 and stay as they were published; `check` reports what the current rules find in them. The findings were reviewed the same day and judged innocuous, so the maintainer accepted them: these 13 logs are listed in `ACCEPTED_LOGS` in `sync.py`, `check` reports them as a note that needs no action, and withdrawing them is not worth the trouble. The answer is more thorough review before publishing from now on, not cleaning up what is already out. On 2026-12-08 the user accepted two more the same way: the published snapshots `4e63b53eff6e` and `762be10c5e09` of session `2e359813…`. They hold a GitHub release download link whose Azure SAS signature, issued on 2026-11-01 for a public jar and long expired, the `signed-url` rule of 2026-11-29 flags ([VF-129](../verification/findings.md)).

The first three commits were made before this layout and redaction policy 3 existed. On 2026-10-24, before anyone had cloned the repo, they were rewritten so that every commit resolves to a log: their logs were regenerated from the same transcript prefixes under the current policy, their `LLM-Trace` lines updated, and the author email switched to a GitHub noreply address. The rewrite itself is in this session's log. The traces moved from `traces/` to `changes/traces/` later the same day; the identifiers and URLs did not change.
On 2026-10-30 they moved again, to `llm-dlc/traces/`, when the repo was split into `examples/` and `llm-dlc/`. Before the repo was shared, the `LLM-Trace-Summary` lines of earlier commits were rewritten to the new path, so those commits have new git SHAs. Their change IDs, trees, log IDs and CDN URLs did not change. Manifests inside older trees can still name the earlier SHAs; the change ID is the stable key.

**Adopting logs.** `sync.py adopt-logs [--json] [--local] [--session SID ...] [--digest SHA ...] [--materialize]` gives a checked answer for every full digest this tree's manifests name (or only the named `--session`s / `--digest`s): `present` (stored here, and its content is that of its name), `archived` (verified in this machine's shared host archive custody, spool or retained, without copying bytes into the calling workspace — the default when neither `--session`, `--digest`, nor `--materialize` is passed), `adopted` (materialized into this workspace with `--session SID`, `--digest SHA`, `--materialize`, or when no host archive is active, and checked against its digest), `public` (not stored here, published at its URL or superseded by a published resealed copy), `resealed` (superseded by a newer digest in the manifest and never materialized), `withdrawn` (never materialized), or `missing` (no verified copy anywhere it looked: the bytes are what is missing). A file here that is not the log of its name is set aside beside it (`.damaged`) and the log is looked for again. Explicitly requesting a withdrawn, resealed, or closed digest via `--digest SHA` refuses materialization and exits 1. Apart from the bytes it reports each *missing binding*: a trace line of a commit not yet published whose log no manifest in this tree lists, with the workspaces whose manifests do list the digest and those holding a verified copy, so that its owner is known. It exits 1 for missing bytes, a refused explicit digest, or any reachable binding absent from the tree under audit (on ordinary side-workspace `commit` / `check`, an inherited shared-ancestor binding listed unambiguously in a producer workspace's working copy is reported as a note naming the producer workspace and revision; locally introduced unbound trailers, ambiguous origins, previously bound digests that disappeared, and strict integration `--trace-inputs`, `--rendered`, `--full` and `push` checks remain errors). `--local` asks no store.

The workspace byte verifier identifies its loaded implementation, shared cache code and Python version independently of the scanner. A changed verifier must hash the stored encoding and establish its plain digest and length again. Findings remain reusable under that digest, the loaded scanner and its literal identity. A full audit reads the bytes and scans again. The first check after migrating from unversioned verifier records pays the verification cost once.

**Workspace trace inputs.** A new worker starts at its jj parent with the parent's manifest references. Workspace creation performs no trace recovery. A checked commit applies the current policy to the working tree. A landing runs `sync.py check --trace-inputs --json` on its integration parent and returns the revision, counts, problems and warnings under `logs`. The checker reuses results for identical session files, effective manifests, policy and available objects. Host verdicts live in a private per-session store with up to eight input versions. A digest-cache save by an older checkout leaves them available. Reachable immutable history can be shared by workspaces of the same repository. The mutable provider and sync caches remain workspace-specific. For an explicit audit use `sync.py check --full`, with `--remote` to verify publication URLs.

Metrics read the main and subagent snapshots and resolve historical snapshots whose cut points or sizes are missing. Missing required bytes identify the operation, session and full digest. Readers consult archive closure and publication decisions before recovery. Legacy peer inputs are verified at ingress and held read-only. When current policy refuses admission of a previously published input, the audit can verify it at a permitted peer. A cached audit of that input also checks the peer and its file identity. The reader isolates legacy spool objects from older tools that can still hard-link the spool into another checkout. New seals carry a receipt for the independently owned inode. Each verification receipt lists the verified copies of one digest by device, inode, size, modification time and change time. Sealing can reuse the spool identity while a checker reuses a separate retained copy. Eviction or replacement invalidates the affected identity. Cleanup verifies a surviving copy before retiring a workspace file.

Receipt reuse requires a regular, read-only, singly linked file. A full byte audit bypasses these receipts. Checked commits and `sync.py perf` report `archive snapshot byte verifications`, `workspace snapshot byte verifications` (identifications that read bytes) and `workspace bytes inflated for identification`. The workspace counters exclude reads to scan the identified content. A session verdict still depends on the active check fingerprint and on the available copies. For upload, the verifier hashes the exact outgoing gzip, including a resealed successor. The transport receives a private copy of those checked bytes after the uploader checks withdrawals again.

The queue records handover wait and occupancy in `llm-dlc/loop-summaries/queue.next.timing.jsonl`. Each leg records workspace creation or reuse and launch time in its run's `workspace-timing.jsonl`. Compare the first cycle-start event with that leg's start, the first commit's `sync.py perf` record and the landed `trace-inputs` stage.

## Checkpoints

The optional [review inventory](loops/itl-redaction-implementation-brief-results.md) observes the same
eligible targets as `sync.py review`. An explicit `review refresh` replaces the workspace's observations
in one transaction. Workspaces share review numbers. The index keeps source references, observation and
decision states and available delivery evidence. It excludes values, masks, reasons and excerpts. A repeated
snapshot can include the same text as an earlier one. Publication checks never read this index.

Attention belongs to the person. The preview releases its locks before confirmation. One local transaction
checks every selected version and records the prior and requested schedule, actor, time and action number.
Undo records the inverse and can itself be undone. A new warning, missing evidence, changed policy or a
new indication of prior exposure can bring an item back before its date. No reminder confers approval.

Only `hold.json` decides a hold. The person's [private decision](finding-confirmation.md#before-the-next-push)
writes the earlier and intended settings beside it under the existing registration lock. After interruption,
the next inspection reconciles the intent with the authoritative document. A mismatch marks a gap.
Restore is a fresh decision preserving all registrations and notes. Every public transfer still checks all holds.

`python3 factory redaction impact [--rev REV]` checks only hold coverage against local `origin/develop` and
`origin/main`. It includes every merge parent, counts each distinct path and blob pair once and reports
the first affected step on the first-parent line. It never fetches or authorizes a push. A later checkpoint
receipt can already cover the selection. Only the authorized public selection is eligible in a protected rehearsal.
The [local comparison](loops/itl-redaction-implementation-brief-results.md) cannot answer for claims, retained
history or scanning. For the definitive check use `python3 llm-dlc/tools/sync.py checkpoint --dry-run --rev REV`.

`sync.py checkpoint --rev REV` ([`tools/checkpoint.py`](tools/checkpoint.py)) puts one committed revision on `origin`'s `develop`, so that another agent, or a planner on another machine, can read the code while this machine is still at work. It is not a promotion: it runs no test, renders no trace file, uploads no log, waits for no proof job and no uploader, and confers no test, proof or release status. `main` moves only by a promotion.

- **What it reads.** Git objects and commit messages only. Every jj call it makes ignores the working copy, so another session's uncommitted files are neither snapshotted nor moved, and uncommitted work stays local: `REV` must name exactly one revision that has a description.
- **Where it pushes.** Exactly `SHA:refs/heads/develop` on `origin`, forward only: `develop` must be an ancestor of the revision, and the push carries the commit `develop` was read at, so it cannot land on a branch that moved meanwhile. Any other ref, remote, pattern or force is refused as an argument. If the push's answer is lost, the remote is read before anything is said, so a repeat is one logical push. What the receipt will say is written beside it before the push, so a command killed between the remote's answer and its receipt is finished by the next checkpoint, whichever commit it names, once the remote's `develop` holds the commit: it writes that receipt, binds the commits and pushes nothing (until 2026-12-02 only a checkpoint of the very same commit did, and a watcher's next one is of a later commit). When neither the push's answer nor the remote could be read, nothing is known: the command says so and what the receipt would say is kept, where it used to be removed and a push that had landed then had no receipt and no bindings. The same holds for a push given up on as unanswered while the remote does not show the commit yet. What is kept of a push that never left is dropped when a later checkpoint publishes its commit, since that checkpoint's receipt covers it (a later command used to find the commit under `develop` and write a receipt of a push that never happened). When the remote is seen to hold a commit whose push had no answer, this repository's view of the remote's `develop` is set to it, as a fetch would: git moves that view only on an answer, and jj counts a commit as published, and immutable, by it. A dry run finishes nothing and says what waits. One checkpoint runs at a time on a machine, from before the remote is read: a second one says that it waits, and gives up after 15 minutes behind one that is stopped or hung. `--bootstrap` creates `develop` at `main`'s commit, once.
- **What it refuses.** Everything the push would expose for the first time is read, through every outgoing commit and merge parent, since a file deleted at the tip still travels in the parent that held it: every new blob, every outgoing commit as its object holds it however many there are (the whole message, a part after a NUL included, and the header: the author's and committer's names and whatever else was written there, which `git log`'s `%B` never showed), and every path an outgoing commit puts a file at, whether or not the remote already holds those bytes under another name (bytes that passed as code are read by the trace files' rules when a commit places them among the trace files). Refused: an unresolved conflict (asked of jj, read from the paths jj writes a conflicted commit with, and refused too when jj cannot answer: no answer is not "none"); a raw payload path (a session's log snapshot, a private run record, the runner's state, an environment or credential file, the private archive's spool); an unsafe file name; a blob over 16 MiB; a commit with no message or one that `commit --only` set aside; a recognisable credential, or this machine's own secrets or account identifiers, in any blob or message; anything the redactor would still change in a file the trace tools publish; and a redaction decision no person is recorded as having taken. The redactor's context-shaped kinds (`KEY=value`, a home directory) are refused in trace files only: in code and test fixtures they match ordinary text. A gzip blob is read as what it opens to, every member and whatever follows the last, since a pack of an example's per-case records (`examples/tools/targets/case_pack.py`) publishes each byte inside it; one that opens to more than 512 MiB is refused as unread, and is carried only by the very same bytes at a base; a member that breaks off (a wrong check sum, a damaged block) is read up to the byte that is wrong, as `zcat` prints it, and a member after zero padding is opened too, as Python's reader opens it, which the repository's tools read a pack with. The same holds for a zip (every member, by its name and its bytes, and the stored file itself), for xz, zstd and bzip2 streams, and for one inside another to four levels, all within the same 512 MiB. Text in UTF-16 or UTF-32 is read as text: decoded by its byte order mark, and without one, a run of characters each followed by NULs is read with them taken out, beside the bytes as they are. What nothing here opens is refused, and no acceptance clears it: an encrypted zip, a zip whose members cannot be listed, and the containers no reader in the standard library opens (7z, rar, lz4, lzip, compress), since a value inside one would be published unread (until 2026-12-03 each of these passed as bytes that match no rule). A summary under `llm-dlc/artifacts/` is held to its size at every path its bytes are committed under, not at the one path git lists the blob by. A local replace ref, or a graft, would have the scan read one object and the push send another: while either is in effect the checkout is refused before anything is read, and `review --checkpoint` with it. A blob git gave less of than it holds, a file placed among the trace files that git could not size, or a list of what the push would expose that was cut short, stops the checkpoint: nothing is judged, or kept as a verdict, from a part.
- **A made-up value new to the remote.** A value that is in the same file on the remote's `develop` or `main` is carried and not refused; one that is not is refused in every outgoing commit that holds it, so an edit at the tip does not clear it. `sync.py review --checkpoint REV` lists each such value, masked, with its path and blob, by the same comparison the checkpoint makes, and the refusals no acceptance clears: the structural ones (a conflict, a path, a name, a size, a message, a decision) and a blob holding a kind that is never waived. A person accepts a listed value as a reviewed false positive with `sync.py review accept ID... --checkpoint REV --reason "why"`, which works the findings out again for `REV` and asks for the same typed confirmation at a terminal. The checkpoint then leaves that exact value out; a changed value is refused again.
- **Whose decisions.** The reviewed findings and the allow list in force are the ones the pushed commit holds, read from the commit, as a promotion reads the promoted one's (until 2026-12-03 a checkpoint applied the files of the checkout it was asked from, so an acceptance nobody had committed cleared a push, and one committed on the line was not seen from another workspace). An acceptance therefore counts once it is in the commit being pushed: `review accept --checkpoint REV` says so, the decision is committed on the line, and the checkpoint of that commit passes. When the asking checkout's files hold decisions the commit lacks, the refusal says how many.
- **Cost.** What the rules find in a blob is kept by its git id under the policy version, the rules and this machine's literals, in the machine's detection store ([Local caches](#local-caches); finding ids and counts only), so a checkpoint scans the bytes that are new. The decisions in force are applied when the answer is read: accepting a value clears the blobs that hold it and no blob is read again (until 2026-12-02 the decisions were part of the key, and each one emptied it). The policy version is 6 since 2026-12-03 (5 on the day before: what was kept under 4 included verdicts from the earlier reading of a damaged gzip, and what was kept under 5 was read without opening zip, xz, zstd, bzip2 or wide text).
- **Receipt.** Written outside the tree, to `~/.local/state/llm-traces/checkpoints/SHA.json`, and sealed into the private archive as a `checkpoint-receipt`: the commits and tree, what was scanned, and the evidence status. A trace log is `public` when its session's manifest in the pushed tree gives its URL and `pending` otherwise; the private archive's custody is given by state, with what exists on this machine only.
- **Published means immutable.** After the first push the repository's jj configuration counts `develop@origin` among the immutable heads, so no later `sync.py commit` stamps a trailer on a commit others have fetched.

## Promotions

Only the user can request a promotion. [Check the preview](#reading-the-promotion-preview) first.
A zero exit status can accompany `BLOCKS`. Stop if any blocker remains.

### Reading the promotion preview

Read the `BLOCKS` lines and blocker count even when `sync.py release --rev REV --dry-run` exits zero.
Stop on a blocker. If the remote lacks atomic push support, have the operator enable it. If it refused
preparation, resolve that refusal first. A fresh promotion stops before publication in either case.
There is no alternate writer. Repeat the preview after correction. Only the user can request a promotion.

An inconclusive capability probe is different. The [writer](tools/promotion.py) still requests an
atomic update. Git will refuse an unsupported push before sending refs. Other publication work may
already have happened by then.

### Promotion records and guarantees

Each trace command binds the repository, local state, traces, decisions and operations services at invocation. Release and rehearsal use the same bindings as the CLI. The durable release records remain readable across changes to the writer. The [uploader](tools/trace_uploader.py) owns object transport, the pre-publication scan and reseal, served-byte verification, and the purge credential. The [publisher](tools/trace_publisher.py) renders summaries, run records and indexes from recorded evidence. A successful verification precedes the publication fact.

A new covering default-run receipt identifies its test run and distinguishes a clean pass from verified recovery. An open checker or evidence investigation on the covered tree keeps the promotion waiting. The test runner records the investigation against a later clean execution of the original cases, profile and tree. Historical receipts retain the outcome they recorded. [Test evidence and investigations](../lib/README.md#tests)

For a missing trace reference, the promotion preview lists the registered workspaces whose manifests name its digest and those holding a gzip copy with the matching uncompressed SHA-256. It identifies damaged copies separately. Finding the material leaves the frozen candidate blocked until its own evidence is complete.

**`main` is a commit of `develop` itself** (the user, 2026-12-02). `sync.py release --rev REV` ([`tools/promotion.py`](tools/promotion.py)) moves `origin`'s `main` forward to exactly `REV`, a commit that is already on `develop`, and records the promotion in an annotated tag on that commit. Nothing is committed on top of it and nothing is merged back, and work on `develop` goes on throughout. It says of the commit what a promotion always said and a checkpoint does not: the default test run passed for this tree, the logs its commits name are published or withdrawn, and the originals behind it are verified in the private archive. `main` moves when the user asks. Its tag is an **alpha release tag**, `promotion-alpha/<the whole commit id>`. The writer's trial ended with the first promotion made with it: on 2026-12-05 the user promoted `0d3841859eb3` from `472c73dab0c1`, and considers the trial run. Promotions are made with this writer. The [earlier writer](retired.md#the-earlier-promotion-writer) was retired on 2026-12-07. Readers continue to support its records. Release tags retain the `promotion-alpha/` prefix.

- **The frozen set** is the earlier writer's: `P` is `main` as the remote gives it, `D` the revision named, which must already be on the remote's `develop`. The promotion covers `ancestors(D) − ancestors(P)`, merge parents included, and nothing that lands on `develop` afterwards.
- **Prepared before, not during.** What a promotion needs exists before anyone promotes. A commit's logs are sealed in the private archive under the digests its trailers name when the commit is made ([Original outputs](#original-outputs)). A checkpoint binds each commit it publishes to its trailers and jobs. Each log is read under the rules as it is sealed, what was found is kept in the machine's detection store ([Local caches](#local-caches)), and what the rules and the decisions in force made of it (`eligible`, `needs-a-person`, `refused`) is recorded as a fact with its time; the check at the end of the commit, and every later one, records it again only when it changes. The uploader verifies custody as objects are sealed. The promotion reads those records and Git. It reads no working copy and changes no workspace: no log is adopted, no manifest rewritten, no session synced, and it can be asked from any checkout. The one working-copy file it reads on purpose is a `withdrawn` mark in a workspace's manifest (*Publication*), which can only keep a log back.
- **Publication** is the promotion's, as it always was: a log becomes public when a person promotes the commit that names it. The logs are the snapshots the commits' trace lines name, and the logs the manifests of the range's sessions list that no trace line names: each subagent's log (`subagents[].log`) and the session's current log (`log`: a session that wrote on after its last commit, or made none and was written down by another's commit). `sync.py upload`, and so the earlier writer, always published both with the session. The range's sessions are those a trace line of the range names and those whose manifest differs between `P`'s tree and `D`'s, so the expected set is a function of Git alone, the same before and after the promotion publishes (members of kind `subagent-log` and `session-log`, counted apart as `expected.subagent_logs` and `expected.session_logs`). Until 2026-12-02 it was of the trace lines alone. Subagents' logs were added that day by a rule that asked whether a log was already public, so that one the promotion itself published dropped out of the inventory it then sealed and out of its receipt; a second review found that, and that the current logs were never published (on that day's line, 3 current logs and 7 subagents' logs that no trace line named were to publish). Each log of the frozen commits that is on record nowhere as public or withdrawn is taken from the asking checkout, else from the archive by its digest alone (this machine's spool, then the store), else from another workspace of this machine, which is recovery and is counted as such. It is read under the rules in use and the decisions in force when it is published (the promoted commit's, below), from the detection store when these bytes were already scanned under these rules, so a change of rules or of an approval between the scan and the upload is never passed over. What the redactor would still change blocks. The put never writes over an object, the log is verified from the served URL, every request goes through the host's transfer budget, and each publication is recorded as a fact when it is verified, so a promotion that stops afterwards has nothing to publish again. A log named by a commit and listed by no manifest of its session in the tree is found by its digest and counted in the receipt (`unlisted`); the earlier writer could not publish it. **A withdrawal anywhere on record keeps a log from being published**, and stands over a publication: a withdrawal fact of this machine (`unpublish --reason`, and since 2026-12-02 `review withhold`, `delegate withhold` and what `mask` withholds), the `withdrawn` mark of the session's manifest in `D`'s tree, and the same mark in a session's manifest in any workspace of this machine, which the promotion first records as a fact said to be inferred, and from where. A promotion reads the commit and the facts and never a working copy, so a mark that was only in a workspace's manifest was until then no bar to publishing the log. A withdrawal stands over whatever is recorded after it: an upload that was already under way when the log was withheld, or a take-down with no reason afterwards, does not make the log publishable again, and the uploader asks once more just before each put. A log taken off the CDN with no withdrawal (`unpublish` with no reason) is a fact too (`unpublished`): no reader gives its address back from the fact of its upload, and it is open in the inventory until a person publishes it again (`sync.py upload`) or withdraws it. A promotion does not put back what a person took down.
- **The decisions in force are the promoted commit's.** A log is published, and the receipt read, under the allow list and the reviewed findings as `D` itself holds them, whichever checkout the promotion is asked from, and each of them counts only when it is in a published commit or recorded as a person's (*What blocks*). The earlier writer read them so, from its candidate workspace on the commit. This writer read the asking checkout's files until 2026-12-02 (an independent review found it): a decision `D` did not carry, or an edit nobody had committed, could waive a finding in a log `main` then named, and a stale workspace raised findings long decided. A decision taken after `D` is not in force for `D`: it is committed and checkpointed, and that commit is promoted. One taken back after `D` is still in force for `D`, as it was for the earlier writer; what keeps a log from being published whatever the two files say is its withdrawal. The review view says how many decisions the commit holds, and how many the asking checkout's files have that the commit lacks, or lack that the commit has. A commit whose two files cannot be read blocks: no answer is not "no decisions". The rules and this machine's literals are the asking checkout's and the machine's, as the tools are.
- **What blocks.** A log whose bytes are nowhere: it is named with the commit that points at it and the session whose owner can seal it again. An original of a frozen job, session or commit that is not `remote_verified` after one pass of the uploader for exactly those occurrences. A private archive that cannot be asked, because this machine has no journal of it or the journal could not be read: nothing found unverified is then no finding, and a promotion is made on a machine that has the journal. A redaction decision nobody is recorded as having taken. A manifest of one of the range's sessions that is no JSON object in `D`'s tree (a checkpoint does not parse a manifest): what it lists cannot be accounted for, and it is named. A failed default run. A receipt that may not be published. A remote that does not take `main` and the tag in one update, or that lets this machine prepare no push at all: it is asked before anything is published (*The update*), so a promotion to such a remote publishes no log. A job with no original at all is a disclosed gap, as before. When what blocks is a log that is nowhere or an original that is not verified, the review view names the newest earlier commit of the range that owes none of them and that holds the base (a line merged in from before the base cannot be promoted), with how many of the commits a promotion of it would cover; it names none when an open original, or a missing log that only a manifest lists, belongs to no commit it can point at: an older cut whose own obligations are complete can be promoted, and the rest waits for a later promotion.
- **The gate.** A passed default run must cover `D`'s tree, which is the tree `main` will be: there is no generated commit whose tree it could be instead. When none does, the default run is made in the promotions' workspace (`REPO-promote`, the earlier writer's candidate workspace, with its working copy put on `D`), in a memory cap of its own. `--skip-tests REASON` is the user's alone, and the reason is in the tag's message, in words.
- **The inventory and the receipt.** The release inventory of the range (below) must be closed: nothing open. It is sealed as an ordinary occurrence (`release-inventory`) and verified in the store before `main` moves. The receipt (`itl-release-receipt/v1`) is the small public record: the repository, `P`, `D`, the tree, the expected counts, what is held by state, the withdrawn logs by session and digest, the subagents' logs and the sessions' current logs it accounts for as public where the manifest in the tree does not give their address (`subagent_logs`, `session_logs`: listed one by one like the withdrawn ones, since no trace line names them), the inventory's digest and occurrence, the covering run or the reason none was required, the policy versions, and when and from what kind of session it was asked. It is the tag's message, after a paragraph that says the same in words. Before the tag exists, the message is read by the redaction rules as strictly as a commit's message and refused for a credential's field, or when it is over 64 KiB apart from its withdrawn logs (those are listed one by one, since a clone knows them from nowhere else, and a range with many of them must stay promotable; the whole message may be 4 MiB). A promotion whose tests were skipped says so in its receipt (`test.passed` is false, with the reason).
- **The update** is one atomic push: `main` from `P` to `D`, only if it is still `P` and forward only (the push itself asks that `P` is an earlier commit of `D`'s line, whoever calls it: the lease alone would not), and the tag, only if the remote has none of that name. Whether the remote takes two refs together or neither (git's `atomic`) is asked of it first, by the dry run and by the promotion before it publishes a log (`promotion.one_update`): with a push that is a dry run and names `main` at the commit the remote already has it at, so that neither the flag nor the ref could change anything, and git's packet trace of what the remote announces to whoever pushes. See [the preview decision](#reading-the-promotion-preview) for the three failure and uncertainty cases. The tag is made as an object with no name in this repository (held from the collector under `refs/in-the-loop/release-tags/`, which no reader of tags looks at), pushed by its id, and given its name here only once the remote is seen to hold exactly that object: a tag this repository has is one the remote took, and a try whose push did not land leaves nothing a reader could take for a record. Both or neither; `develop` is not written, so a commit that reached it meanwhile is untouched. Whatever git answered, the remote is then read and its state is what counts: a lost answer with both refs there is a finished promotion, and a command killed after the remote took the update is finished by the next one from what the remote holds, with no second push. A remote that took `main` without the tag is sent the tag alone by the same command, as an update of one ref, which asks nothing of the remote that any remote lacks. A push the remote is seen to have taken nothing of leaves no intent behind, so nothing is finished later from a try that failed; and a promotion that did land is acknowledged from the remote's tag even when `main` has since moved on by a later promotion, or when its push was given up as unanswered and landed afterwards (the remote's tag is the object this promotion made). The acknowledgment also sets this repository's view of the remote's `main` to what was observed, as a fetch would, since a tag is read as a record only on it. One promotion runs at a time on a machine, from before its state is read: a second command is refused and writes nothing over the first one's record, and a state file that says it is another promotion's is refused, not continued. When another promotion moved `main` in between, nothing is changed and the same command works the range out again from where `main` is: what was published and verified are facts, and stand. When another machine promoted the very same commit first, its tag is the record and is left as it is: this promotion marks itself superseded, and never records that its own push went out. A `main` that is not an ancestor of `D` is refused: `main` is never forced, and a tag is never moved or deleted. Taking a promotion back is ordinary forward history: a commit on `develop` that reverts the change, checkpointed and promoted like any other.
- **What the view says of the logs to publish.** The review view (the dry run's, and the promotion's own) lists the logs to publish that held a finding nobody had decided on when they were last read, which are published with a warning as they always were, and counts as blocking those the rules in use would still change. It reads the facts recorded when each log was sealed and checked under the rules in use on this machine (a line another workspace wrote under other rules says nothing, either way), and says how many logs were not read under them yet; the promotion reads each log again when it publishes. The view also says whose redaction decisions apply, and names the tools that judge a promotion when the range itself changes one (the test runner and its record of what was tested, the redaction rules, the checkpoint, this writer): the run that covers the tree was made by the tree's own runner, which is no bar and is for the person deciding to know.
- **Reading a promotion.** `sync.py release show [REV]` prints the record of the promotion that made `REV` `main`, from wherever its writer left it: the release tag on the commit, or for the earlier writer the newest summary under `llm-dlc/artifacts/` in the commit's tree. A log's address is read the same way by every reader of a manifest (`sync.with_publications`): the URL in the manifest, else a publication fact of this machine, else a release tag this repository has. From Git alone: every `LLM-Trace: SESSION sha256:DIGEST` line of the commits a release tag covers names a log at `https://terminalvalue.net/raw-traces/SESSION/DIGEST.jsonl.gz`, unless the tag's receipt lists it as withdrawn, and so does each log the receipt lists (`subagent_logs`, `session_logs`). A log a receipt lists as withdrawn is withdrawn for every reader, whether or not a trace line names it, and for every later promotion: the inventory reads the tags too, so a machine that has lost its facts does not publish what an earlier promotion recorded as withdrawn. A withdrawal on record stands over a publication, and so does a log's having been taken off the CDN. A release tag counts as a record only when its name is `promotion-alpha/` and the commit it points at, that commit is `main` or an earlier commit of `main` as the repository last saw the remote's, its receipt is for that commit with an id of the writer's form, and the receipt's base is an earlier commit of it. What a tag that passes says is as good as the remote's protection of the tags.
- **Rendering is an ordinary change.** The promotion writes no page. `sync.py release render` brings a checkout up to what is on record: each manifest takes the URLs of its published logs, each release tag gets a public summary (`llm-dlc/artifacts/YYYY/MM/DD/release-ID.json`, [the schema](publication-summary.schema.json) of the earlier writer's, with the tag's name), and the summaries, the metrics, the index and the overview are rendered from them. It is committed like any change, and a session's own next sync does the same for its manifest. A page that is behind is a rendering job: the promotion it would describe is already verified. The overview (`llm-dlc/traces/README.md`) says in its table which promotion was on record when it was rendered (*Rendered when `main` was*), so a reader of a later `main` can tell that the page is of an earlier promotion and that the logs published since are not counted in it; the release summaries name their promotion themselves.
- **State and measurements.** The state of a promotion under way is in `~/.local/state/llm-traces/releases/`, keyed by `P` and `D`, and the receipt of a finished one beside it (`ID/receipt.json`, sealed as a `release-receipt`): the steps with their times, what it published, scanned and took from where, and that it adopted nothing, rewrote no manifest and made no commit. `sync.py release pilot` prints the measurements of the trial: seal to verified custody, seal to redaction decision, eligible cut to `main` apart from the time a test run took, interventions by hand, and what waits. The range's commits are listed once a promotion and the covering run looked up once for a tree and a list of runs: each costs seconds on a long range, and the writer asked for them five times and twice.
- **A rehearsal.** `sync.py release rehearse --rev REV [--base REV] [--keep]` ([`tools/rehearsal.py`](../build/landing/rehearsal.py)) runs the whole promotion of `REV` with a stand-in for everything it writes to, and changes nothing else. It makes, in a folder of its own under `~/.cache/in-the-loop/rehearsals/`: a bare repository for the remote, whose `main` is where the remote's is (or the commit `--base` names, to rehearse a range that was already promoted), whose `develop` holds `REV`, and which borrows this repository's objects; a clean clone of that repository alone, on the commit the asking checkout is on, with no log, no cache and no other workspace; a state folder with a copy of this machine's facts and of its detection store; a private archive that is a copy of the journal, a folder for the store, and a spool that holds only the logs still to publish, each put there from where the promotion would take it; and an empty folder for the CDN. That clone's own `sync.py release` then runs to its end, and the rehearsal checks from outside the writer what the stand-ins hold: `main` is the commit, the tag is on it and carries the receipt, `develop` was not written, each log published holds the content of its name, and the asking repository has no tag of it. Two things differ from the promotion, and the report says both: no default run is made (the receipt says the tests were skipped, and where no run covers the tree the promotion would make one first), and a log only a workspace of this machine holds reaches the clone through the stand-in archive's spool. Nothing real is written by the way it is built: the clone knows no remote but the folder, a writer started as a rehearsal refuses a remote that is not a folder on the machine and a checkout that is not its rehearsal's clone, and with a folder standing in for the CDN `sync.py` refuses every request to the real one. The stand-ins cannot be taken by a real command (an independent review, 2026-12-02, found that they could): `LLM_TRACES_CDN=dir:PATH` is taken only as its rehearsal sets it, all of it (`ITL_REHEARSAL` names the rehearsal, and the folder that rehearsal made and marked holds the stand-in and the state folder), and is refused otherwise, never passed over; `sync.py upload` refuses under it; `ITL_ORIGINALS_STORE=dir:PATH` is taken only with an archive named beside it (`ITL_ORIGINALS_HOME`), never with the machine's own journal; and the clone is marked, so that no `sync.py` command runs in a kept one outside its rehearsal, where everything but its remote would be real. The guard is of both sides (a second review, the same day): a rehearsal's state folder, which holds its records of logs as public at their real addresses, is used only by commands in that rehearsal's clone and named by it, and with `XDG_STATE_HOME` left pointing into one anywhere else every `sync.py` command refuses and a hook does nothing. A rehearsal that starts removes what an earlier one left when it was killed: each folder records the process that runs it and whether it is to be kept. A commit that is not on `origin`'s `develop` is rehearsed with the stand-in's `develop` put on it, and the result says that the promotion itself refuses it until a checkpoint has put it there. The folder is removed afterwards unless `--keep`; a small record stays in `~/.local/state/llm-traces/rehearsals/`, and `release pilot` lists the rehearsed cuts with their times. Like the dry run it promotes nothing, and anyone may run it.
- **Protecting the tags** is the remote's setting, and the user's to make: a ruleset that forbids updating or deleting `promotion-alpha/*`. The user set it on 2026-12-05, before the first promotion. The writer itself never forces or deletes one.

- **The release inventory.** `sync.py release inventory --rev REV [--base REV]` ([`tools/promotion.py`](tools/promotion.py)) works out, before anyone promotes and changing nothing, what a promotion of `REV` must account for and what holds each member (`itl-release-inventory/v2`). The expected set comes from Git alone: every commit of the range, every `LLM-Trace` pair it carries (two for one session included; a line from before logs were named by their hash is listed as legacy) and every job whose result it added. Each member has an explicit kind and says whether its bytes are `verified` (a custody receipt, a publication verified from the served URL), `recorded-absent` (a disclosed gap, a withdrawal), only `claimed` by an older record (`basis: inferred`, with what from), or `open`. Digests are whole and algorithm-qualified (`sha256:<64 hex>`), the expected counts are stated, and the inventory has a digest of its own. It is closed when nothing is open and a passed default run covers the tree. Two kinds of fact feed it, each written once by the command that saw it happen, kept as lines in `~/.local/state/llm-traces/facts/` and sealed in batches into the private archive (`release-facts`): a checkpoint *binds* each commit it publishes to its trailers and jobs, and an upload records each log's *publication* when the CDN serves it (a withdrawal is a later record, and the latest stands: the latest by its time, and by its place in the file within one second). The sealed batches are the copy that survives the machine, and `sync.py release facts` reads them back: every batch is fetched and checked against its inventory, and the command says what the machine's files lack. With `--restore` it adds that, and only adds: a binding for a commit that has none here, a publication record that is not here word for word. A record that a log is public or was taken down is added only for a session the checkout has a manifest of (one of a session it does not know is left in the archive until its commits arrive); a withdrawal is added whatever the session, since a log can be withheld before a commit names it, and it stands wherever in the file it is. A restore is of everything the archive holds or of nothing: when a batch could not be read, the store could not be listed, or a batch this machine sealed is not verified in the store yet, nothing is added and the command says so, since a record that a log is public without the take-down that followed it would make the log read as public. Restoring is recovery, after the state folder was lost or on a machine that takes over, and is a person's or the watcher's to run; the decisions `check` records are not sealed, since they are worked out again from the logs and the rules. `--of PROMOTION` builds the inventory of a promotion already made and compares it with what that promotion recorded, per commit, job, trace and original; a 12-digit hash of the earlier inventory (`itl-promotion-inventory/v1`, still read as written) is resolved only through a unique full trailer, and an ambiguous one is listed. For the two promotions of 2026-11-27 (612 commits) and 2026-12-02 (816 commits) every member is the same and no difference is unaccounted for.

### The earlier writer

The candidate-workspace writer was retired on 2026-12-07. Its summaries and inventories remain readable through `release show REV` and `release inventory --of ID`. [Writer history](retired.md#the-earlier-promotion-writer)

## Original outputs

Keep originals private. [Look up an ordinary artifact](#read-an-ordinary-artifact) with
`python3 llm-dlc/tools/artifacts.py list`, then `fetch ID --to DIR`.
Only the watcher can [analyze restricted material](#restricted-outputs). This includes transcripts,
private run records and unclassified items. Agents may preview withdrawal with `withdraw --dry-run` only.

### Capture and identity

What a job, a run or a session produced is kept whole and private, apart from the redacted traces above, by [`tools/artifacts.py`](tools/artifacts.py). A producer hands its bytes to `capture` before it shortens, replaces or deletes them. This section is the contract; `python3 llm-dlc/tools/artifacts.py --help` lists the commands.

A registered ordinary proof input can be streamed from its immutable generation. The originals writer temporarily encodes one large part and one small-file pack, verifies each part by remote readback and keeps the manifest in the permanent spool. Its private intake records identify the streamed parts. `artifacts.py verify` reports verified streamed custody separately when checking the local spool. A missing file owed by an ordinary spooled capture remains a discrepancy even when a replay input shares its digest. A fresh restore verifies all members through the archive reader. [Storage router](../jobs/storage.md) · [Current-drive measurements](loops/in-the-loop-proof-storage-current-drive-brief-results.md)

- **Occurrence.** One capture of one logical output: a job attempt's logs, a run's records, a segment of a session transcript. Its id is made at capture from the time, to the microsecond, and 40 random bits (`20261121T180102Z-0412839f2c41a07b`), and ids sort in the order they were made, so a path captured twice, or identical bytes captured twice, are two occurrences. An occurrence records its kind, run, session, job and attempt, the source commit, its logical path, when and where it was captured, and whether it is `complete`, `partial` (with the expected members that never materialized) or `missing` (a gap: nothing to keep, with the reason, whether the bytes were lost or never existed, and what derivatives survive).
- **Object.** Stored bytes, named by the SHA-256 of the *original* bytes they hold: a whole file, a part of a file over 256 MiB, a pack of files under 1 MiB (closed at 32 MiB), or a manifest. Stored gzipped at level 6 with `mtime=0`, as the trace logs are, unless the content is already compressed. The encoding, stored length and stored SHA-256 are recorded apart from the original length and SHA-256. An object is never rewritten, so identical content is stored once per access class.
- **Manifest.** The private inventory of an occurrence, as canonical JSON (`itl-original-manifest/v1`): every member's relative path, type (`file`, `dir`, `symlink`, `other`), mode, length and SHA-256, and the objects, offsets and lengths that hold its bytes. Empty files, links and special files are listed. Its own SHA-256 is the occurrence's inventory digest. On extraction a manifest is refused if a path is absolute or escapes, two members share a path, or a member lies under a file; a link that would leave the tree is reported and not made.
- **Stream.** An append-only file (a session transcript) is captured as segments: each records its generation, byte offset, length, predecessor and the SHA-256 of the whole prefix it completes, so any past prefix restores exactly. A file that no longer begins with what was captured (rotated, replaced, truncated) starts a new generation, whole. A sync, and a commit through the writer, seal two things this way, into restricted custody, so they start leaving the machine with the commit that follows them: the transcripts of the sessions it synced, and each file of the workspace's private run records (`llm-dlc/loop-summaries/`), of which only one whose size or time changed since it was last sealed is opened. A commit's run records are sealed as soon as it is made. If that fails, the commit stands. The failure is said on stderr and in the answer of a plain commit's hook, except Antigravity's. If a retry could be noted, `artifacts.py status` names the folder, and the next commit or sync of any workspace tries again. A retry reads only what remains and can't show what was gone by then ([what to do](README.md#run-records-that-are-not-archived-yet)).
- **A trace log, by the digest its commits name.** When a commit is made, each redacted log its session's manifest names is judged under the rules in use and then sealed as a `trace-log` in the ordinary class (`seal_log`), unless the rules would still change it or it could not be judged just then (it is sealed at a later commit, once it was): such a log (one redacted under earlier rules) is not for the class any agent reads, and a withdrawal keeps it in the restricted one. A log that cannot be sealed is passed over and the session's others are sealed. What is sealed is one object whose digest is the SHA-256 of the uncompressed log, which is what the `LLM-Trace` line carries. So the store's key for a snapshot follows from the trailer alone (`objects/sha256/<2 hex>/<sha256>.gz`), and `log_from_archive` reads it by that key from this machine's spool or from the store, with no listing and whatever became of the workspace that made it. The archive owns a read-only inode for the gzip encoding. A materialized workspace copy can change independently. A file that does not hold the content of its name is never sealed under it. `sync.py adopt-logs` (below) and a landing resolve from there first. A sealed log does not stay readable whatever becomes of it: see *[Withdrawal and closure](#withdrawal-and-closure)*.
- **What else is sealed, and when.** The runner and the collector seal a job's attempt as it ends and as it is collected (`verification/capture.py`). Each attempt has a record and folders of its own on the machine that ran it (`jobs/attempts.py`), so a rerun clears nothing: an attempt whose runner was killed, or whose capture failed, stays where it is until `pipeline.py recover` seals it, and `pipeline.py prune` removes a work directory only once the original sealed from that very attempt is `remote_verified` and its job's result is collected. `python3 llm-dlc/tools/vm_inventory.py protect` seals what no producer does, and can be run again at any time: run and work directories from before the runner captured, what a person set aside from the runner's state (`verification/.state/set-aside/`, restricted, each work directory as what it holds beyond the commit its result names), and the example records of the runs it names. An example's records made outside a job are committed, packed and whole, so Git and `develop` are what keeps them.

### Spool and custody

- **Spool and journal.** `~/.local/share/in-the-loop/originals/` (`ITL_ORIGINALS_HOME`), on persistent disk outside the checkout, the runner's work directories and `/tmp`. Bytes are streamed to a temporary file, fsynced and installed under their name; then the occurrence's intake record is installed the same way; then a SQLite journal (WAL, full sync) commits it; only then is the capture acknowledged. `recover` journals an intake record a crash left behind and registers sealed files that no record names. A capture that would leave less than the reserve (2 GiB) free fails before it seals anything, and the producer keeps its source.
- **Custody.** `expected → locally_sealed → transferring → remote_verified`, and `retryable_error`, `missing_input`, `integrity_failure`. The uploader (`upload`, restartable, any number at once) takes an object's lease as its work starts, commits the attempt before a byte moves, creates the object only if none is there, then reads the object back with a credential, decodes it and compares the original bytes' SHA-256 and length with its name; a size, an ETag or a successful PUT proves nothing. An object already there, from a lost answer or another worker, is judged the same way and is not sent again: a retry asks the store first, and a put that went out with no answer is settled in the same attempt by what the store then holds. Other bytes under the same name are an `integrity_failure`, and the sealed copy stays in the spool. A lease carries a generation, and a worker whose lease ran out and was taken by another does not record its outcome. The lease's clock starts again when the budget admits the put, so it covers the transfer and not the wait for a slot before it, and a worker that finds its lease taken at that moment sends nothing (until 2026-12-02 the lease ran from the claim, and a wait longer than it had two workers send one object). An attempt that ends in an error no store raised is recorded as one that failed, with what happened, and the pass goes on. A transfer that failed waits before it is tried again: 30 s doubled each time up to an hour, half of it at random, and never less than a delay the provider asked for. When every object of an occurrence and its manifest are verified, an immutable receipt is written to the store, last. `status` shows bytes and counts by state, the oldest unverified capture, disk headroom, retries, and how many original bytes exist on this machine only. Nothing in the tool deletes a byte, in the spool or in the store.

### Withdrawal and closure

Agents may use only the dry run. What nobody should read any more is marked, not deleted. `artifacts.py withdraw [ID ...] [--run|--job|--session|--kind|--source|--digest ...] --reason TEXT` marks occurrences captured on this machine as `withdrawn`: a person's command, as allowing a source is, refused from an agent's session and without a terminal, where only `--dry-run` looks; a person types the count back. A withdrawn occurrence is in nobody's queue (no intent, no object of its own and no receipt is sent for it; bytes that only withdrawn occurrences need leave the queue unless the store already holds them, and come back into it when a later capture needs them), is not in `list` (`list --withdrawn` shows it, with that state), and is refused by `fetch` and every other read through the tool, on this machine at once, by its journal, and on every other machine once the uploader has published its mark (`withdrawn/<YYYY>/<MM>/<DD>/<id>.json` in the ordinary bucket: which occurrence, when, by whom, and why unless the occurrence is restricted). A redacted log sealed in the ordinary class is *closed* to readers when it is withdrawn from publication (`unpublish --reason`, a delegated `withhold`: for good) or when a later check's rules would still change it (until they pass it again, by a decision a person recorded or a rule that changed: `promotion.record_decisions` and `record_publication` tell the archive as they record the fact). A closed log is not handed out by `log_from_archive`, so no adoption and no landing takes it, from the spool, the cache or the store; its occurrences are withdrawn with it, and it is not sealed again. Its marks are `closures/<sha256>.gzip/1.json`, then `2.json` and so on (closed, opened, closed), which a reader asks for by name: a log nobody closed costs one request that finds nothing, and no listing. A store that cannot be asked whether a log is closed hands nothing out. Until 2026-12-03 a log sealed in the ordinary class stayed readable there by any agent, and a record sealed by mistake (the made-up ones a hand-run test sealed on 2026-12-02, the 2,178 published logs an over-wide rule queued) could not be taken back by anyone. What a mark does not do: remove bytes. An object the store already holds stays in the bucket, readable with the ordinary token by whoever asks the bucket itself, until a person deletes it there; the tool has no delete.

### Transfer and storage

- **One transfer budget.** Every request to a store or to the CDN, private or public, read or write, is admitted by the host's budget ([`tools/transfers.py`](tools/transfers.py)): four requests in flight and two writes among them (the pilot's settings, in `budget.json` in `~/.local/state/in-the-loop/transfers/`, and for the host's own budget set there alone: a variable in one process's environment sets only a budget that was named, a test's or a rehearsal's), held as file locks, so the bound holds across every process and a dead one gives its slots back. A request over 1 MiB, a read as much as a write, leaves one slot of each kind to the small ones, so a receipt never waits behind large objects. Each request is one measured line (endpoint, method, bytes, wait, duration, attempt, and how it ended: `ok`, `absent`, `exists`, `retryable`, `throttled`, `unauthorized`, `mismatch`), and `transfers.py report` adds them up with the journal's time from seal to verified custody. The private uploads are worked by the spool's one uploader, started when something is sealed and staying while transfers wait out a retry (`artifacts.py upload --drain --stay`). A systemd service that seals something starts it in a unit of its own (`kick(own_unit=True)`): what a service starts itself counts towards its limits and is stopped with it. The uploader of the machine's own archive is the default checkout's code under the host's environment, whichever checkout sealed: `kick` starts `artifacts.py` from the jj workspace named `default` (`ITL_DEFAULT_CHECKOUT` names another) with the variables that say where things are on the host and none of the starter's (no session marks, no `ITL_` variable, so no budget or state folder of the starter's own; an archive that was named, a test's or a rehearsal's, is served by the code and under the names of whoever named it). The one that stays records its process, its code's digest (`artifacts.py` and `transfers.py`) and when it started in `uploader.json` beside the journal, and between two passes compares the default checkout's code with what it loaded: after a landing that changed it, it gives its place to that code by becoming it (the same process, nothing in flight), and the journal and the leases are what the new code goes on from. Until 2026-12-03 the uploader was the code and the environment of whoever sealed first, an unlanded line's included, for up to six hours. It holds the uploader's place while it makes passes and gives it back for each sleep, so a log sealed meanwhile is sent by the uploader its seal starts; one process at a time stays, and it tries again every five minutes a receipt that failed after its objects were verified. A caller that needs its own occurrences now (a promotion) puts them first in line and waits (`Archive.settle`): it starts no pool of its own and forgets no other transfer's backoff, and when it takes the uploader's place itself it works what was asked for and nothing else (the intents, objects and receipts of those occurrences, not the backlog behind them) and starts no request after its deadline. No agent runs any of it: the cases it cannot settle itself (an integrity failure, a credential a store refuses, a transfer still failing after eight attempts or eight times ended with its worker, a receipt still failing an hour after its objects were verified, a slot one process has held for an hour, a spool near its reserve, a published log served as other bytes, a journal that cannot be opened, an uploader that stays on the spool with other code than the default checkout's) are data (`transfers.py attention`, each with what would settle it), shown by `jobs/pipeline.py status` and told to a run's watcher once.
- **Storage.** Two private R2 buckets, with no public URL, no domain, and no binding to the Worker that serves traces: `in-the-loop-originals` (the *ordinary* class: job logs, outputs, diffs, results, work directories, example records, the redacted trace logs) and `in-the-loop-originals-restricted` (the *restricted* class: source transcripts, private run records, the daily backup of itl's journals, and every kind not yet listed as ordinary). Keys: `objects/sha256/<2 hex>/<sha256>.gz|.raw`, `intents/<YYYY>/<MM>/<DD>/<id>.json` (written at capture: a pending occurrence is discoverable), `occurrences/<YYYY>/<MM>/<DD>/<id>.json` (the receipt), `withdrawn/<YYYY>/<MM>/<DD>/<id>.json` and `closures/<sha256>.gzip/<n>.json` (the marks of *[Withdrawal and closure](#withdrawal-and-closure)*, in the ordinary bucket for both classes). For a restricted occurrence the ordinary bucket holds a stub under `restricted/` that says it exists, with no path and no inventory. Three tokens in `~/.config/in-the-loop/` (`r2-originals-writer`, `-reader`, `-restricted-reader`), each scoped to its buckets and saved as three lines, `account_id`, `access_key_id` and `secret_access_key`, each with `=` and its value: the uploader writes, every project agent reads the ordinary class, and only the watcher's private analysis, or a person who fetches a backup, reads the restricted one. `artifacts.py canary` exercises all of this on made-up bytes, and its probes are admitted by the budget and measured like any request, under endpoints of their own (`canary:...`), as is a download by `tool_time.py --fetch` (until 2026-12-03 both went out beside it).

### Read an ordinary artifact

With `artifacts.py`, `list` (by run, job, attempt, session, source revision or digest; `--include-attempts` for every attempt of a job; `--captured 20261225T00` to ask the store only for IDs that begin so) and `show` tell pending, verified, restricted and missing apart, from the store's receipts, intents and stubs, and on the capturing machine from the journal. `fetch ID --to DIR` reads the receipt, the manifest and the objects, verifies every object and every member, and lays the members out under `DIR` at the occurrence's logical path; `--prefix` restores a stream as it was at that segment. What it verified stays in a private cache (`~/.cache/in-the-loop/originals-cache/`), so the same read works offline. Evidence that is missing, pending, restricted or damaged gives a specific *unavailable* answer, never other bytes. Reading queues no job, applies no output and changes no verdict.

#### Reading another archive

If `ITL_ORIGINALS_HOME` names a different archive and `ITL_ORIGINALS_CACHE` is unset or empty, the reader
uses a private `reader-cache/` inside that archive. The machine's own archive, including another name for
the same folder, keeps its usual cache. An explicit isolated `ITL_ORIGINALS_CACHE` still works, and
`Reader(cache=...)` takes precedence. An unusable cache or a redirect to the ordinary cache stops the read.
Selecting a cache does not select a store.

**If you used an alternate archive before**, its new default starts cold. Nothing is copied from the old cache.
An offline list or a list during a store outage can be empty even with a local journal. Ask for a fresh list
with the intended store available to populate the new cache. Only receipts known there appear offline.
The warning about an unavailable store still applies.

A listing alone cannot confirm a read. Earlier withdrawals and closures may have been recorded only in the
former cache. On the first read, the alternate archive must check the individual withdrawal or closure marks
with its store and confirm that the corresponding receipt or object exists there. This applies to retained
copies and the spool too. An empty store cannot clear a refusal. The reader remembers a successful check for
that item and store for offline use. Known refusals still win, and normal access and byte checks still apply.
If a read is refused for lack of evidence, retry with the intended store available.

### Restricted outputs

Only the watcher uses this command. `analyze ID --purpose TEXT` returns lengths, counts and digests of a restricted occurrence, never its bytes or its members' names, and logs the id and the purpose first. With `--verify-snapshot SHA256`, the watcher restores a single restricted `withheld-log` from its remote receipt, inventory and objects, verifies the gzip bytes, decompresses in memory and checks the historical JSONL digest. A successful check is recorded in the local archive journal. Run this check on the machine making the withdrawal. A failed or interrupted repeat requires a fresh successful check. In its ordinary form, analysis reads this machine's journal and spool when they hold the occurrence, and otherwise the store, with the restricted class's reader: the verified receipt and the inventory it names, checked against its digest, held in memory and kept nowhere.

One restricted kind can come back whole. A person can `fetch` an `itl-backup` in their own terminal, for example to [have the journals on a new machine](operating-notes.md#the-daily-backup-of-itls-journals). An agent's session is refused.

### Capture in tests

- **Switching it off.** `ITL_ORIGINALS_OFF=1` makes every capture a no-op; the journal, the spool, the objects and the receipts stay as they are.
- **Under a test.** A process started as a `test_*.py` file, by `python -m unittest` or by pytest, and whatever such a process starts (`ITL_UNDER_TEST`), captures nothing unless it names an archive of its own with `ITL_ORIGINALS_HOME`, and takes no slot of the host's transfer budget unless it names a budget. So a test seals nothing into this machine's archive however it was started: by the runner, which sets the switch, or by hand, which on 2026-12-02 sealed made-up records there (`test_artifacts.py`, *a test run by hand seals nothing*, runs a made-up test file the three ways beside a tool that does seal).

## Redaction

Policy 11 masks a hash-shaped query value in an HTTP or HTTPS URL in session logs as `[REDACTED:url-query-hash]`. Any parameter name qualifies. Whole hexadecimal values of 32 or more characters qualify. At 8–31 characters they must include a hex letter, so seven-character Git abbreviations and ordinary short decimal values remain readable. Canonical base64 and base64url encodings of 16, 20, 28, 32, 48 and 64 bytes also qualify, including padded, unpadded and URL-escaped forms. Conventional MD5 and SHA prefixes are recognized. Existing signed-URL rules still take precedence. A digest elsewhere in the text retains its meaning.

Policy 12 (2026-12-23) adds no rule about a value. It reads a log as JSON does: a line ends at a line feed and nowhere else. Until then a line whose text held U+2028, U+2029 or U+0085 was cut there. Neither part was JSON, and a credential, address or path after an escaped line break in it stayed readable, and no scan reported it ([VF-115](../verification/findings.md#vf-115-values-of-review-kinds-are-redacted-by-default-what-was-built-what-the-replays-showed-and-what-is-left)). In the newest log of 997 sessions 62 lines had been cut that way. None hid a credential. A log sealed before keeps its bytes. Half a character, which a client can leave when it cuts an emoji in two, is written as `?` and no longer stops the sealing.

This is a permanent log transformation. There is no finding to accept or value to restore for it. A scan caches whether a sealed log needs this transformation before publication. For pending historical logs the uploader applies it after restoring any approved review markers, verifies the successor, and records it under the existing resealing contract. The original retains its digest. Previously published bytes keep their URL. Other credential findings still block upload.

Traces are published, so `sync.py` redacts every JSON string, including keys, before hashing. This is redaction policy 10:

- **This machine.** Your home directory becomes `~`, your username becomes `user`, your hostname becomes `host`, and Windows account names in `/mnt/<drive>/Users/<name>` and `<drive>:\Users\<name>` paths become `user`. Your git, jj and Claude account emails (including the part before the `@`, in any letter case) become `user@example.com`.
- **Your accounts.** The identifiers Claude Code records (`organizationUuid`, `accountUuid`, `userID`) are removed wherever they occur: under those keys in the transcript, and inside strings, such as a transcript or `~/.claude.json` echoed by a tool. The same holds for the identifiers Codex records in a session's log (`creator_user_id`, `creator_account_id`, `chatgpt_user_id`, `chatgpt_account_id`), and the account usage Codex writes beside its token counts (`rate_limits`: the plan, the credit balance, how much of each limit is used) is replaced whole by `[REDACTED:account-usage]`. The opaque `signature` of thinking blocks is dropped, and the reasoning Codex records encrypted by OpenAI (any string under `encrypted_content`: reasoning items, content parts, compaction history) becomes `[REDACTED:encrypted-reasoning]`.
- **Local secrets.** The secret values in `llm-dlc/infra/langfuse/.env`, left by a [retired service](retired.md#langfuse-export), and the Basic auth header built from them, the Cloudflare token in `~/.config/llm-traces/cloudflare-token`, the access key id and secret access key in `~/.config/llm-traces/r2-credentials` (not its account id, which is in every R2 endpoint), and wrangler's OAuth tokens in `~/.config/.wrangler/config/default.toml` are removed. Plain URLs in `.env`, such as `NEXTAUTH_URL`, are left alone.
- **Everyone else's email.** Every other email address becomes `[REDACTED:email]`, except addresses that are public by design or placeholders: GitHub noreply addresses, `noreply@anthropic.com`, `git@github.com`, and the `example.com`, `langfuse.local` and `localhost` domains.
- **Credential formats.** Anthropic, OpenAI-style `sk-`, Langfuse, GitHub, GitLab, AWS, Google, Slack, npm, Hugging Face, Stripe and SendGrid keys, Slack and Discord webhooks, JWTs, private keys, bearer and Basic authorization headers, passwords in URLs (`scheme://user:password@host`) and in `curl -u`, and the value of any `KEY=VALUE` or `"key": "value"` pair whose key says it is a secret (`PASSWORD`, `SECRET`, `TOKEN`, `API_KEY`, `_AUTH` and the like). Templates such as `${VAR}` or `<placeholder>`, expressions, paths, flags, and values shorter than 8 characters are left.
- **Your own list.** Extra literals in `~/.config/llm-traces/redact.txt` are applied, one per line, as `literal` or `literal => replacement`.
- **What nobody has looked at** (since policy 10, 2026-12-04). Six kinds of value may identify someone or something and are no credential: a public IP address (`public-ip`), an IPv6 address (`ipv6`), a MAC address (`mac-address`), another user's home directory (`other-home-dir`), an authorization or cookie header (`auth-header`) and a long mixed-case token of unknown format (`long-token`). These are the *review kinds*. Where a log is made, each value of one becomes a marker, `[REDACTED:kind#id]`, unless a person has approved exactly that value (the allow list, below). Until policy 10 such a value stayed in the log as found, as a warning for a person to judge, and nothing but a person could tell a real address from the section number `13.2.5.1`. The rules name the least that makes a finding, and a person who judged one saw the words around it. Nobody sees them now, so what a value is only the start of goes with it, replaced by `[REDACTED:rest]` after the marker: a header to the end of its value (the closing quote, or the end of the line: `Cookie: a=…; b=…` is found up to the first blank), a token over the dotted parts that follow it, and what is left of a second value that overlapped the first (`Rules._reach`). That marker names no value and is never put back. An approved value keeps its surroundings as found, as it did before policy 10.

**Markers and their ids.** The `id` in a marker is the first 16 hex digits of the value's finding id. For a review kind that id is keyed: HMAC-SHA256 of the kind and the value, under a key that is made once on the machine and kept in its state folder, readable by its owner alone (`sync.finding_key`). The key is in no commit, no log and no record of the archive. It is one of the machine's own secrets, so the redactor removes it wherever it is quoted. The same value gives the same marker in every log the machine makes, so a reader can follow one value through a log, and across logs, without learning it. A marker says nothing of its value to anyone without the key. A plain hash would: every IPv4 address can be hashed in minutes, a MAC address with a known vendor prefix in less, a home directory's name from a short list. Until policy 10 every finding id was such a hash, and the allow list, which is published, held one for each proposal: a value that was proposed and never approved could be found from its id. The kinds the redactor removes keep the plain hash (the reviewed findings are named by it), and nothing of theirs is in a marker. Losing the key exposes nothing and loses no decision, since an approved value is known by the value itself. Markers made under a lost key are never put back, and proposals named under it name nothing. A listing follows the same rule: `sync.py review` and `review show` print a redacted value masked at a person's terminal, and no part of it in an agent's session, whose output is itself a log (`sync.shown_mask`). An agent judges a marker by the words around it.

**What is not detected is still published.** Marking covers what the six patterns find, and nothing else. A value that identifies someone and matches none of them (a name in prose, an internal host name that is not this machine's, a ticket number, an address written out in words) is in the log as it was typed, as it always was. The patterns themselves did not change with policy 10. Read a log before you publish it.

Every rule leaves its own output alone, so redaction is idempotent and `check` can run the same rules over a finished log: anything they would still change is reported as `unredacted`, and the upload refuses such a log. Marking keeps that: after a string's values are marked, the rules run over it once more, and so on until nothing changes, since a marker can stand where a rule reads its surroundings (the password of a URL, the value of a signed parameter). A policy change therefore also audits the logs that are already published: what the new rules find in them is reported as a warning, not an error, because the only remedy is `unpublish --reason` and whether a finding is worth that is a person's call. Once a person has decided to keep a log up, its hash goes in `ACCEPTED_LOGS` and the warning becomes a note. Acceptance is by hash, so a later policy that flags other published logs warns about them.

The rules live in `tools/redaction_rules.py`, which ends with a stamp: a hash of the file above it and the date the rules were last applied to everything. A transcript or log older than that date counts as checked, so `check`, `scan`, `review` and `sync` don't scan it again. `sync` reuses the log it stored, and any findings in that file are no longer reported, which `check` says in a note. Editing the rules voids the date, so every file is scanned until `sync.py stamp` has rescanned them and recorded a new one. It refuses while errors are open, because they would stop being reported. A value of a review kind does not hold it up, and since policy 10 nothing is proposed for it: it is a marker already, or becomes one before its log is uploaded. An edit that changes no result, such as a speed-up, keeps the old date instead: `sync.py stamp --equivalent` compares the edited rules with the stamped ones committed at `@-` on every distinct line of every transcript, stored log and published file (redaction, and findings before and after redaction), and writes the new hash with the old date only if nothing differs. The date then still says which files have been checked, because the edited rules would have found the same in them. `upload` still scans each log it sends, as the last check before a log goes public, but takes the result from the scan cache when `check` has already scanned exactly that content under the same rules. A log older than the stamp, which `check` leaves out, is scanned here all the same.

`check` reports three levels. An `ERROR` must be fixed and fails the command. A `warn` is for a person to judge and does not fail it. A `note` needs no action, and is grouped per session rather than printed per log. **A redaction nobody has reviewed is a note, never an error or a warning.** For each session `check` says how many values of review kinds stand redacted in its logs that are not uploaded yet, how many of them a person has approved since (the upload puts those back, below), and how many still stand as found in a log made before policy 10 (the upload marks those). No commit, landing, checkpoint or promotion waits on any of them, and no agent is asked to propose them.

### Reviewing a finding

Use `python3 llm-dlc/tools/sync.py review show ID` for masked context. A marker alone needs no proposal.

**Reviewed false positives.** A finding that a person has judged harmless would otherwise come back with every new log snapshot, so `llm-dlc/reviewed-findings.json` records it. An entry covers one kind and one exact value, named by a hash, with the reason, who decided and when. The same value is then left out of `check`, `scan`, `push` and the upload refusal wherever it appears, including in future logs, and a different value of the same kind is still raised. `check` notes how many findings it left out, and fails if an entry has no reason, no author or no date. This works for errors as well as warnings, except for `local-secret` and `account-id`: a match there is this machine's secret or account by construction, so no entry can waive it. `ACCEPTED_LOGS` is different: it accepts whole published logs whatever they contain, and is kept for the 13 logs reviewed that way.

```bash
python3 llm-dlc/tools/sync.py review                               # open findings, masked, with ids
python3 llm-dlc/tools/sync.py review accept <id>... --reason "why"  # a person, at a terminal; --show-values prints the real values
python3 llm-dlc/tools/sync.py review --checkpoint REV               # what a checkpoint of REV is refused for
python3 llm-dlc/tools/sync.py review accept <id>... --checkpoint REV --reason "why"  # a person, for a checkpoint
```

Listing is open to anyone. Accepting is a person's decision: the command shows the real value, asks for a typed confirmation, and refuses a shell with no terminal or one that Claude Code started. The project settings also deny agents direct edits to the list. These stop an agent acting by accident, not one set on getting round them, so the record that counts is the file's history: the list is published, and each change to it is in a commit with its session. The first four entries were authorized in chat by the maintainer on 2026-10-31, before the command existed, and say so.

**The allow list.** `llm-dlc/allowlist.json` holds the values of review kinds that a person has approved: each stays in a log as found. It settles them by value, without touching the rules, so the stamp stays valid. Proposing is optional, and is for a log's readability only: an agent that reads `[REDACTED:public-ip#3fa9c2d17b0e4a11]` where a section number stood may propose it by the id in the marker, with a reason. A proposal holds the keyed id, the kind and the reason. It never holds the value, and since policy 10 it holds no masked value either, because the first and last characters with the length narrow what an address or a name can be. A person approves proposals at a terminal: the command shows each real value with where it was marked, asks for one typed confirmation for all of them, and writes the value into the entry. The values come from the machine's private record of what it marked and found, a file in the state folder that only its owner can read and that is written under a lock (`sync.remember_findings`). A log no longer holds a marked value, so that record, the session's transcript and the restricted archive are the only places that do. A marker whose value is in none of them can be listed and cannot be approved. A person can also add a value before anything finds it.

**What an approval changes.**
- *A log made afterwards* keeps the value as found. The approved values are not part of the caches' fingerprint, so an approval makes no cache cold, and the part of a session's log that was already made keeps its markers until the log is sealed again.
- *A log that is sealed and not uploaded yet* is sealed again before its upload (`sync.Uploader.sealed_again`, in `sync.py upload`, a push and promotion). Each marker whose value is now approved is put back to the value, line by line, and a line nothing touches keeps its bytes. The result is another log with another digest. It is read under the rules like any log, stored, sealed in the private archive beside the log it replaces, and published under its own name. The log as the commit names it is never published, and stays in the private archive. The new digest is recorded beside the old one in three places: the session's manifest (`logs[OLD].resealed = NEW`), a publication fact (`resealed`, with `as`), and a release tag's receipt (`resealed`: `SESSION/sha256:OLD=sha256:NEW`). So `sync.py trace REV`, the session's summary, the release inventory, `sync.py release show REV` and a clone with nothing but Git all resolve a commit's trace line to what was published. The same step marks a value of a review kind that still stands as found in a log made before policy 10 and that nobody approved. If putting a value back would give text the rules remove (a value beside words that make it a credential), nothing is put back in that log and the upload says so; it is still sealed again for the values nobody approved that stand in it as found. A withdrawal of the log a log was sealed again as stands for the log itself: sealed again it would be that log, so no upload and no promotion publishes it a second time, and the inventory counts it withdrawn.
- *A log already published* does not change: the upload asks the CDN first and touches nothing that is served. Republishing is not built ([`verification/findings.md`](../verification/findings.md) says what it would take).

**Ids in the list.** An entry is named by its finding id under the machine's key, and the list says which key (`ids`: the scheme, and a fingerprint of the key that reveals nothing of it). An approved value counts by the value itself, whatever names its entry: an entry still named by the plain hash of before policy 10, or under another machine's key, approves its value all the same, and `check` says so in a note. So one list may hold approvals made on several machines. A name is a label: what makes an approved entry wrong is a value the rules do not find as its kind, or a decision no person is recorded as having taken, and both are errors as before. A proposal made before policy 10 is approved by the name it has, and the approved entry is then named under the key. When the machine's key cannot be read or made, a command marks under a key of its own, which ends with it: what it marks stays marked, and `allow propose`, `allow approve` and `allow rekey` refuse, since an entry named under that key would name nothing afterwards. `sync.py allow rekey` renames every entry under the machine's key. An approved entry holds its value, so it is always renamed, and is otherwise exactly the entry it was: the command refuses to write a list whose approved entries are not the ones it read. A proposal holds no value, so it is renamed only when the machine still holds the value. The command lists each proposal it could not rename, which then names nothing a marker can be matched to. It is a person's command, since it rewrites the file that holds their decisions and records each carried decision as theirs on the machine. A decision that was not in order before is not made so by it. Anyone may run it with `--dry-run`, or on a copy with `--copy PATH`.

**Names in the reviewed findings.** That file is published too, and it names a finding by the plain hash of its kind and value. For a user name or an address, hashing candidates leads back from there to the value. `allow rekey` renames those findings as well: each name becomes a keyed hash of the finding's id, and the file says which key (`ids`). A private record in the state folder (`reviewed-names.json`) leads from a name to its id, so on this machine every decision counts as before and no log is processed again. Later acceptances get such a name by themselves. A name without a record, as on another machine, waives nothing there: its finding is raised again. `ids` names the key of the machine that renamed the file. An acceptance on another machine is named under that one's key, and the header stays as it is. What was published before stays in the history.

All workspaces on the machine share the private record. A writer locks it while adding names and stops if an
existing record is unreadable. It saves the private record first and replaces the public file in one step.
A stop between those writes leaves the old file usable. A check uses the names this machine can resolve today,
so a missing or restored record changes which checks it can reuse.

```bash
python3 llm-dlc/tools/sync.py allow                                       # entries: approved values, proposals by id and kind
python3 llm-dlc/tools/sync.py allow propose <id>... --reason "why"         # anyone, an agent included; optional; commits it (--no-commit)
python3 llm-dlc/tools/sync.py allow approve [<id>...] [--show-values]      # a person, at a terminal; commits it (--no-commit)
python3 llm-dlc/tools/sync.py allow rekey [--dry-run] [--no-commit]        # a person, at a terminal: name the entries of both files under this machine's key
python3 llm-dlc/tools/sync.py allow rekey --copy PATH [--dry-run]          # anyone, on a copy of the list
python3 llm-dlc/tools/sync.py allow vouch                                   # a person, at a terminal: see below
python3 llm-dlc/tools/sync.py allow add <value> --kind <kind> --reason "why" [--no-commit]  # likewise
python3 llm-dlc/tools/sync.py allow drop <id>...                           # remove entries
```

A decision in `allowlist.json` (an approved entry) or `reviewed-findings.json` is a person's. The commands that write one refuse an agent's shell, and they record each decision they wrote on the machine (`person-decisions.json` in the state folder: the entry's digest, never its value). `check` reports as an error a decision in either file that is neither in the file as published (at the newest immutable ancestors of `@`) nor in that record, so an entry written by a patch, by an agent of any client, is found at its next commit and before a push. The published commits are asked only when the two files change: which states of the files were last found in order is kept in a file of its own (`decisions-in-order.json`), so only a person's command ever writes the record itself (until 2026-12-02 every `check`, dry run and rehearsal read the record, asked jj, and wrote the whole of it back, and a decision recorded in between was lost). A person who did take a decision the record lacks (made with an earlier version of the tool, or on another machine and not yet pushed) says so with `allow vouch`, which changes neither file. Until it is settled, such a decision waives nothing: the redactor is given only the decisions that are published or recorded, so the finding stays raised. `sync.py decisions [--at REV]` asks the same of this working copy or of a commit (status 1 when there is one), and `land` asks it of a workspace's line before merging it. The record is a file an agent could write too: it catches a decision made by mistake or by habit, not one forged on purpose.

The list is published with its values, so it takes only the review kinds, whose approved values are published in the logs anyway: `public-ip`, `ipv6`, `mac-address`, `other-home-dir`, `auth-header` and `long-token`. A finding of a kind the redactor removes would be published by the list itself, so it goes through `review accept`, which keeps only a hash. Each command commits the list it wrote, as `sync.py commit --only` does, so the decision never waits in `@` (where `push` would refuse it). It gives the repository's lock back first, because the commit takes that lock itself. If the commit fails or is stopped, the command says that the decision is written but its commit did not finish, and prints the command that makes it. A described `@` is left alone, and `--no-commit` leaves the decision uncommitted. `check` notes how many proposals ask for a value back (nothing waits for one; until policy 10 it warned). It fails if a proposal holds a value, if an approved entry's id names another kind and value than its own (under this machine's key, or as the plain hash of before policy 10), if the rules would not find the value as that kind, or if the value holds something the redactor removes.

Not everything can be a rule. **Read a log before you upload it.** `sync.py scan` previews what a push would publish for each session: the redaction markers by kind, how many values of review kinds were marked that nobody has reviewed, and anything the rules would still change. A four-part version number looks like an IP address, so one is left as it is only when its surroundings say it is a version, such as `openjdk version`, `java.base@`, or an SDK listing row; `root@<ip>` is marked. `sync.py review` lists the redacted values with the id in each marker (`redacted`), beside the findings that are errors, and `review show ID` shows the words around a marker. Output is masked, because it lands in the transcript of the session that runs it.

The agent itself is a common leak vector: while building or testing a redactor it tends to grep its own transcript, or to paste a real identifier into a test. Use made-up values in tests, and keep raw transcripts and `~/.claude.json` out of tool output.

### Delegated decisions

A person can let the watcher of one run take the routine decisions, so that a run's findings do not wait for them ([`tools/delegation.py`](tools/delegation.py)). It is off until a person turns it on, and they turn it off again whenever they choose:

```bash
python3 llm-dlc/tools/sync.py delegate status                # on or off, for which watcher, and whether the record verifies
python3 llm-dlc/tools/sync.py delegate request --run NAME    # the watcher asks; prints a code
python3 llm-dlc/tools/sync.py delegate on CODE [--fresh]     # a person, at a terminal, grants that request
python3 llm-dlc/tools/sync.py delegate off                   # anyone
```

Across checkouts, `on` and `off` serialize changes under one lock beside the machine grant.
The confirmation prompt leaves that lock free so another checkout can turn delegation off.
After confirmation, `on` checks the current grant and the requesting client again under the lock.
If either changed, the request needs a new confirmation. Only then can it initialize the signing key
and replace the grant.

- **Who the watcher is.** The client process (Claude Code's or Codex's) that made the request, by its pid, start time and the machine's boot. A command is the watcher's when the nearest client process above it is that one. A variable in the environment or a file in the checkout says nothing, a worker the watcher started is not the watcher, and a watcher that ended decides nothing more. No command of the watcher asks for a terminal or pretends to be a person.
- **What it may decide.** Since policy 10 no value of a review kind waits for anyone, so a delegation is for readability: it lets the watcher put a redacted value back where its origin can be checked. `delegate approve ID... --evidence KIND:DETAIL --reason TEXT` approves allow-list proposals whose origin the command itself checks: the value is in a file `main` already publishes (`main-file:PATH`), in a committed fixture (`tracked-file:PATH`), is a digest of a committed file (`content-digest:PATH`), the id of an object of this repository (`git-object`) or the name of a log (`trace-log`). `public:URL` records a stated origin without checking it, and is refused for a `long-token`, whose shape alone establishes nothing. The kinds the redactor removes are refused as they are for everyone, and there is no approval by category: each id is named. `delegate withhold SESSION SHA256` keeps a log that is not uploaded out of publication for good: it is sealed in the restricted archive, checked by a digest-only remote restore and marked `withdrawn` in its manifest, so a trailer that points at it resolves truthfully. `delegate mask ID...` adds an ambiguous value to this machine's own redactions (`~/.config/llm-traces/redact.txt`), so every later log omits it, and withholds the logs not yet uploaded that hold it. None of these prints a value.
- **What stays a person's.** Accepting a finding the redactor removes (`review accept`), taking a published log down (`unpublish`), anything that would broaden what is public, and a credible live credential. For those the watcher contains what it can and writes one escalation, which names each finding by its id and kind (`sync.py review escalate ID... --reason TEXT`, open to any agent): `check` warns of it until a person closes it (`review close`). A masked value that a published log already holds is escalated by the command itself.
- **The record.** One line a decision in `~/.local/state/llm-traces/watcher-decisions.jsonl`, outside every checkout: the actor, the run, the session, the finding's id, a digest of the entry as written, the action, where it applies, the redaction policy, the reason and the evidence with a digest of the bytes it rested on. Each line names the hash of the one before and is signed with a key kept beside the archive's tokens, and the file is sealed into the restricted archive as it grows. It holds ids and digests, never a value.
- **When a decision counts.** `check`, `land`, `checkpoint` and `promote` take a decision in `allowlist.json` as taken when it is in a commit a promotion put on `main`, or recorded as a person's, or recorded by the watcher with exactly the bytes the file now has, under the redaction policy in force, while the delegation is on. So an entry written into the file by hand fails, as do an entry edited after the decision, a line added to or changed in the record (nothing from that line on counts), and a decision taken under an older policy. A commit that is only on `develop` confers nothing: a checkpoint asks this question first.
- **Turning it off.** `sync.py delegate off` takes effect at once. The watcher's decisions that are on `main` stand; those that are not stop counting, `check` names them, and a person approves or vouches for them (`allow vouch`) or drops them. `delegate on CODE --fresh` for a new watcher does not carry earlier unpublished decisions over. Turn it off when the machine gains other contributors: every agent here runs as one user, so the record is evidence against a mistake or a careless edit, with the archive's copy as the one a forger would also have to change, and not a boundary between hostile processes.

## Local caches

The local caches in `~/.local/state/llm-traces/` keep `commit`, `check`, `scan`, `review`, `stamp`, a checkpoint and a promotion from repeating work, and never change what they produce or report:

- **`transcript-cache.json`**: for each transcript, how many bytes of it were redacted into which stored log. Redaction works line by line, and a cut right after a newline byte divides the transcript, its decoded text and its lines at the same place, so the log of a longer transcript is the stored log's first part followed by the redaction of what was appended. That part is reused only if the transcript's first bytes still have the recorded SHA-256 and the stored log still holds the content its name says; an unfinished last line is redacted on its own each time.
- **`scan-cache.json`**: for each stored log, by the SHA-256 of what it holds (computed by `check` as it reads it, not taken from its name), what scanning it found: per kind, finding ids, masked values and counts, the markers of review kinds with how often each occurs, and for each value of a review kind the plain hash it had before policy 10 beside its keyed id (`plain`), so that a finding a person accepted then is known again without its value. `check` scans a new snapshot only past the end of the longest earlier log of its session that is a prefix of it, and adds the counts. Reviewed false positives and the allow list are applied afterwards, as for a fresh scan, so deciding on a finding needs no rescan.
- **`detections.sqlite`**, the detection store ([`tools/detections.py`](tools/detections.py), since 2026-12-02), one for the machine: what a scan found, by exactly what its result depends on: the digest of what was scanned (the SHA-256 of a log's or a session file's content, the git id of a blob a checkpoint reads), the exposure it was scanned for (`trace-log`, `trace-file`, a checkpoint's `git-blob`), the scanner (the rules, `redactor.py` and the Python version) and the version of this machine's literals. The same bytes are therefore scanned once on a machine under one set of rules, whichever workspace, checkpoint or promotion asks, and nothing has to be told that a result is stale: under other rules or other literals it is not found. It sits behind `scan-cache.json` (a log this checkout's cache dropped, or never held, is looked up in the store before it is scanned, and a longer log of a session is scanned on from the longest earlier one the store holds; and what a checkout's cache answers from its own file is given to the store when the cache is saved, where the store does not hold it, so a result from before there was a store is there for every workspace after one `check`), and it replaced a checkpoint's verdict file. An entry holds finding ids, masked values and counts: never a value, and never a decision. Whether a finding stands is worked out from the reviewed findings and the allow list as they are when someone asks, so an approval, or one taken back, changes the answer for the content that holds that finding and makes no other scan cold (a checkpoint's verdicts were keyed by every decision until then, and each approval emptied them). The literals' version is a keyed hash under a key that stays in the state folder (`detections.key`), so it says that two scans read the same literals and nothing of what they are. An entry under rules or literals no longer in use is dropped after 30 days. `python3 llm-dlc/tools/detections.py status` counts the entries by exposure, and `forget [--scope SCOPE]` drops one exposure class, or all of them when it is not known which a change touched: each is then scanned again when it is next asked for. `--full` (`LLM_TRACES_FULL=1`) reads nothing from it and writes what it scans, in `check`, an upload, a checkpoint, a promotion and the judging of a sealed log alike. A result is kept under the rules the scanning process loaded when it began, whatever the rule files hold by the time it is kept (`detections.LOADED`; `sync.Redactor.fingerprint` is of the same bytes, for every cache keyed by it), so a rule edited under a running command cannot have that command's results filed as found by the new rule. `forget --scope` takes a class by its name (`git-blob`, kept as `git-blob/POLICY/LIMIT`) and says when it dropped nothing or could not open the store. A row that does not hold a scan's result is no result: the content is read again and the row replaced. Each row carries a check of its own content (an HMAC under the key in the state folder, over the digest, the scope, the rules, the literals, the size, the session and what was found), and a row whose check does not hold is no result either: one changed with another tool, moved to other content, read under another machine's key, or written before 2026-12-03, when a row was believed as it stood and one line of SQL made a log with findings a clean one. That is not a boundary against a process of the same user that reads the key, which every agent on the machine is; a full audit (`LLM_TRACES_FULL=1`) reads nothing kept. A masked value of four characters or fewer shows none of them (it was its own mask). A key file that holds no key is replaced; one that could not be read just now is left, and the store is off for that command.
- **`snapshot-bytes-VERSION.json`** records the exact stored and plain digests and the plain length under the loaded verifier's identity. The stat key includes the path, device, inode, size, modification time and change time. A new file identity requires hashing the compressed bytes. A new encoding requires inflation. The reader checks the descriptor and path after reading. Each version merges live records under its own lock. A still-running older verifier can finish without discarding the newer version's work. An earlier single-file store can seed the new location only when its recorded verifier identity matches exactly. Other versions must establish their own byte evidence. A full audit bypasses both stores.
- **`check-cache.json`** keeps prefix hashes by content digest and length and metrics comparisons by their inputs under the redaction fingerprint. Each metrics comparison also covers the implementation, manifest, logs, metrics file and prices. Saves merge concurrent prefix lengths under the file's lock. A normal save keeps results used by the check and prefix tables for live verified snapshots. Partial commands can retain additional entries. A full check opens both caches empty and writes its fresh observations. The performance record counts entries retained from other runs and entries pruned at save.
- **`sync-cache-WORKSPACE.json`**, one per workspace (WORKSPACE is the first 16 hex digits of the SHA-256 of the checkout's path; until 2026-11-25 all workspaces shared one file and emptied each other's entries, VF-069): for each session, its state right after it was last synced: the size, modification time and inode of its transcript and subagent transcripts (taken before they were read, so any later write shows), the SHA-256 of its manifest, summary, metrics and note, the names of its stored logs, its status, and every change that the sync stamps or lists for it: those carrying its `LLM-Trace` line and the mutable ones authored within two minutes of its span (each with its description, emptiness, whether it is `@`, and its git SHA once immutable), read for all sessions in one `jj log` (read again after a session only when its sync described a change). A sync without session names skips a session whose state is the recorded one, since syncing it again would write the same files and descriptions; anything else, including a sync during a publish, which records git SHAs, means it is synced. `sync --all` syncs every session.
- **`trailer-cursors/`**, one file per checkout: what `check` read of the checkout's immutable commits, so that each is read once: for every commit with a trace line, its change, and for each line the session, the log, whether the commit's own tree holds a manifest of that session and which log that manifest names. None of that changes while a commit is immutable. The record is dropped, and every commit read again, when one of its heads is no longer an immutable ancestor of `@`, and it is not read under `--full`. Until 2026-12-03 it was kept by the digest of the tools, so each commit that changed `sync.py` read the whole traced history again; and the trees were read into memory at once, every manifest whole, which by then was over 14 GB for this repository's 3,818 traced commits and ended a commit's check in a run with 20 GB. The trees are now read from git one file at a time and each manifest is reduced to the log it names as it is read (`tree_files`): the same reading takes 22 s and under 1 GB.

Redaction and scan entries sit under a fingerprint of everything besides the content that decides their results: the source of `redaction_rules.py` and `redactor.py`, the Python version, and this machine's redaction literals (only their hash is stored). `redactor.py` holds the redactor, these caches and the helpers they use, and imports nothing from `sync.py` or `metrics.py` (a test keeps it so), so the rest of `sync.py` cannot change a redacted log or a scan. Workspace gzip verification uses its own format version across redaction fingerprints. What depends on more adds a digest of the source of `sync.py` and `metrics.py`: `sync-cache.json`, whose fingerprint also covers the summary template, `pricing.json`, the reviewed findings and the repo's remote URL (not the allow list, since 2026-11-26: an approved entry changes what is reported and, since policy 10, what a log made afterwards holds, never what scanning given bytes finds nor a log already made); the key of each `metrics.json` entry in `check-cache.json`; and the end-of-turn hook's cursor. A different fingerprint empties the caches that depend on it, so an edit to the rules or `redactor.py`, or a new literal, requires a fresh policy pass. One literal changes by itself: wrangler's OAuth token, which any wrangler command on the machine replaces once the last one is an hour old, for this project or another. The next `sync` or `commit` in each workspace then misses those policy-dependent entries, and syncs and checks every session again (803 and 834 seconds in two workspaces on 2026-12-03, almost all of it `check` reading logs whose results were filed under the old token). It says so before it starts: beside each workspace's sync cache, `sync-cache-WORKSPACE.literals.json` keeps the fingerprint the cache was last saved under and one of the same literals without the rotating ones (`sync.rotating_literals`, `Redactor.lasting_fingerprint`; two digests, no literal), and a sync that finds only the first changed prints `note  wrangler's OAuth token was refreshed since the last sync here …`. The slow commits of 2026-12-03 describe the remaining work on policy-dependent caches. [Findings](../verification/findings.md) None of them holds a finding's value or any log content. `--full` on `sync`, `check`, `scan`, `review` or `stamp`, or `LLM_TRACES_FULL=1` for any command, trusts no cached result and records fresh ones: the full audit.

`scan`, `review` (with `review show`, `review accept` and `allow`) and `stamp` read the same caches. A transcript is redacted only from where the log `sync` last stored for it ends, by the transcript cache, which they read but never save, since the log they make is not stored; that log, each stored log not yet uploaded and each session file is then looked up in the scan cache by the SHA-256 of what it holds, and scanned only if it is not there, or only past an earlier log of the session that is a prefix of it. A stored log is named by its `.gz` bytes through the byte verifier, as in `check`. What they scan is added to the scan cache, and `check` later drops what it does not need. Reviewed and allowed findings are applied afterwards, so the results are those of reading everything, which `--full` does. Since the scan cache holds no values, a command that needs a finding's real value (`review show`, `review accept`, `allow propose` and `allow approve`) takes it from what this run scanned or from `finding-values.json`, checked against the finding's id, and reads everything again if one is not known there.

A cold pass, when these caches are empty or do not apply (an edit to the rules or `redactor.py`, `stamp`, `--full`, a new machine, a new session's first transcript), is split across processes, one per CPU (`LLM_TRACES_PROCESSES`; 1 keeps it in one process). Redaction and scanning work line by line, so each worker builds the same rules from the same literals and returns what one process would: a redacted line, or a line's findings, which go into the redactor's per-line memo as if it had scanned the line itself. A worker whose rules or `redactor.py` differ from what the command read when it started (an edit in between) takes no work, and the command does it itself. The workers start only for at least 4 M characters not yet done, so a commit's new lines never start them; once started, they also take texts of 250 k characters or more. They read and write no file.

Within a process, the rules skip what cannot match. Each rule that has one carries a gate in `GATES`: words, one of which every match of the rule holds (compared as `re.I` compares, for a case-insensitive rule), or an assertion-free pattern that matches inside every match, or both. A gate is tested once per line, on the line's JSON strings joined by `\0`, and a rule whose gate fails is skipped on every string of that line; a rule also skips any string shorter than its shortest match. Redaction applies the rules one after another, so a gate there holds for a string only until a rule changes it; after that, every later rule runs. The results are those of the rules without gates, which `stamp --equivalent` checked on every stored line when the gates went in. That comparison runs in one process per CPU too, each loading both versions of the rules from their source text; it stamps only if the rules file still holds the text it compared.
## Change records

Each optional [change record](history.md) is canonical Markdown with one fenced `itl-change/v1` JSON object.
It lives at `itl/changes/YYYY/MM/ID-REVISION.md`. The revision is the first 16 hexadecimal digits of the
file's SHA-256. The public ID and predecessor form a chain across months. Evidence digests are full SHA-256.
The date comes from UTC at authorship or the frozen input commit. The producing commit supplies the
evidence tree. Its own Git ID is resolved later. New records are append-only, including across merges.
The finding number renderer preserves them. Ordinary changes can omit a note.

A scoped producer may add only records for its pinned assessment and changed evidence. The writer checks
all new note paths in the incoming history and rejects incompatible successors. It validates the exact
review, pair and grade for automatic records. An independent review publication binds any root-relative note
digests under `changes` beside its case-relative `files`. Recovery verifies both groups. Old attestations
have no change records and keep their original identity. The collector and review subject lines confer
no permission or proof status. Job execution, review grade and checker scope remain separate.

A verified metrics-only commit can carry `ITL-Projection: metrics` and `ITL-Input: SHA` trailers.
The input must be its sole parent, the actual tree rendered, even if the request named an older revision.
The writer can label regular additions and updates to the index, session summaries and metrics, trace
overview and rollup. In the mixed README only the table between its unique markers may differ.
Manifest or run edits, other projections, missing or duplicate markers, merges and uncertain inputs stay
visible. Labels are descriptive. No permission, publication, test coverage or viewer count depends on them.

If the writer refuses a part of a session summary, the renderer writes `*This part is not shown.*` in its place.
A page that is refused all the same keeps its earlier version, and the others go out. The part comes back with the
first rendering after the writer accepts it.

The overview is due 30 minutes after the oldest request that no rendering covers yet. The operator chose that window
after a replay of 648 landings: about 53 renderings instead of 266 with the earlier quiet period of 45 seconds.

## Local commit writer

Each registered producer in a release rehearsal uses its owning checkout's rehearsal identity. A linked Git worktree must have a matching repository-side pointer back to its own working directory. A non-colocated jj workspace must appear at its actual path in the owning repository's registry. Commands require the corresponding named rehearsal and private state.

The machine-local authority has a checked bootstrap SHA and a repository identity. Its Git refs live below
`refs/itl/writer/v1/`, outside the refspecs for a checkpoint or promotion. The canonical ref is `line`.
If its control state enrolls a campaign, the writer refuses [that campaign's private work](../factory/campaign-admission.md). None is enrolled today.
`sync.py writer init --base SHA` installs the integration workspace's selected parent at a paused barrier.
After reviewing the import, `sync.py writer activate --version 1` enables admission. A private producer freezes
its candidate with jj. An operator can submit an exact candidate with `sync.py writer submit --submission KEY --expected OLD --rev CANDIDATE`.
Both revisions supplied to `submit` are full Git commit IDs. An optional `--attempt ID` identifies immutable inputs explicitly.
`--only PATH ...` declares the permitted paths. A stale response identifies both tips. Revalidate the change
against the observed tip and submit a new attempt under the same logical key.

From integration, `sync.py writer land-candidate WORKSPACE|REV [--message TEXT] [--dry-run | --prepare-on-conflict]` selects the committed producer revision.
A workspace needs one committed head, which can itself be a merge.
`--dry-run` merges and runs the admission checks like a landing, then drops the merge and submits nothing.
It checks a legacy gzip log where it is. Only a real landing archives the log and queues its transfer.
It exits 1 with the reason if the landing would be refused. Paused intake counts, and so does an owner, a selected head or a writer generation that changed during the checks.
If the canonical line moves meanwhile, it tries again on the new tip, three times at most like a landing.

Preview and admission compare [deprecations and visibility](../factory/deprecation.md) from the current line
to the complete candidate, including a merge or a commit made with `--only`. The writer runs the admitted
parent's checker before it takes the admission lock. Only the first installation, with neither checker nor
rules on the line, uses the integration writer's checker. A rule violation or incomplete strict check
blocks the change. Read `deprecations` in a preview or refusal and `evidence.deprecations` in an accepted
receipt. A private preparation still awaits these checks. An already reachable revision adds no uses.

A planned preview includes `guardAdvice` for its combined tree. The trusted reader inspects source and
[escape records](regressions/README.md#link-a-guard) in a temporary directory. It never imports candidate
modules. `state` is `clean`, `issues` or `unknown`. Each identified marker problem names the escape ID,
selector and reason in `issues`. If strategy validation fails, `strategyIssue` gives a fixed message
without exposing candidate text. The `errors` count covers validation failures. One source can
account for several missing markers. `history` is `checked` or `unknown` for comparison with the base and
the candidate's parents. An unavailable or oversized input can leave the result unknown. Check missing
markers and replacements with the owner before retrying. This advice runs only in the preview, has
no effect on admission or the exit code of `sync.py` and is discarded when the preview goes stale.
The watcher does not land a revision without a `clean` state. So `factory change preview` names any
other result first and ends with 1.

The writer prepares a private merge against the canonical line, joining cut-only bindings even when text merged cleanly.
If both sides sealed the same public bytes under two cut IDs, as happens to finished logs when the scanner changes, the line's binding stands.
The same goes for the main and subagent logs that both manifests name as current, if nothing else about them differs.
If the line knows only a legacy log's digest, its first cut is new and the writer verifies its custody.
Contradictory metadata and competing edits under one finding heading stop the request.
The admission fence rechecks the selected head, writer generation and ownership.
Review, early setup and proof owners require the queue, including when a candidate carries their work as an ancestor.

`--prepare-on-conflict` admits a clean handoff normally.
On a source conflict it returns `needs-resolution` with the pinned `before` and `incoming` revisions, a watcher workspace and folder, the conflicts with both sides, and any generated files still pending.
The initial report lists inputs settled by rule.
The workspace parents preserve the exact handoff while the producer continues.
Repeating the command with the original incoming SHA finds the same work without rerunning renderers over edits.
After the watcher commits the merge, this lookup returns `needs-admission` with the candidate SHA.
Both pending states exit 1 and leave the canonical line alone.
The watcher submits the committed resolution with `land-candidate` from integration.
Each submission allows three attempts with the same incoming commit, each replacement naming its predecessor.
Only the disposable merge for a stale attempt can be discarded.
A new source conflict can therefore be resolved on top of the last committed resolution.
On acceptance by workspace name, the writer clears the sparse patterns only for its own clean resolution checkout with the recorded parents.
The workspace stays registered for receipt replay. A changed checkout is retained.
[Watcher procedure](operating-notes.md#a-landing-that-conflicts)

`sync.py writer receipt KEY` reads the durable acceptance. `writer resume ATTEMPT` evaluates a recorded attempt
again after a custody failure. Admission checks newly exposed Git objects and decisions using checkpoint policy,
validates the changed trace bindings in the candidate tree and requires archive custody for each new digest.
The receipt records the producer when there is an attributable commit record.

A single Git ref transaction advances the line, the accepted-submission ref and the descriptor journal.
Git moves these refs one after another, so the writer first saves the step in `itl-writer-v1/step.json`.
Git inherits the writer lock while it works. If Git refuses preparation, the writer reports the refusal and leaves
other processes' locks alone. After a hard kill the next holder of the lock finishes the step under the original
ref checks, or drops it if nothing had moved. Recovery only clears an unchanged writer ref lock after ten seconds.
Recovery leaves a lock alone when its identity still matches the one saved before the step, or its contents
cannot belong to the step. If it cannot read a lock, it keeps the step and tries again with the next change.
Use the writer lock for all transactions on private writer refs, even ones that only verify values.
A later update to the same object can leave identical bytes, and a verification an empty file. Recovery can mistake
either for a leftover, and so can the next change of the same `ended/` ref. Neither clears a lock on a ref it doesn't write or check.
An invalid step stays on disk and blocks further ref changes until repaired. A retry checks for an interrupted
step before relying on the line or a receipt. A candidate already reachable from the expected tip gets a satisfied receipt.
Every attempt pins the candidate and its expected parent. `writer reconcile` reconstructs events and deliveries
after a saved cursor. `writer status` reports the current ref, cursor and each delivery.
`writer retry EVENT CONSUMER` reopens one blocked or delayed
delivery. The event index is under the common Git directory in `itl-writer-v1/`. A local archive receipt covers
workspace loss. A verified private transfer covers loss of the archive disk.

On an initialized line, ordinary commits freeze changed paths from one working-copy snapshot. A sparse private
workspace builds the candidate and its session manifest. Its producer identity comes from the actual invocation.
An additional activity trailer has its own cut. `sync.py commit --submission KEY --expected SHA --only PATH -m MESSAGE`
can also submit explicitly. Worker phases use their watcher's scoped landing. Ordinary commits retain the
per-path `in the commit` acknowledgements. A repeated submission can retrieve the same outcome after further edits.
The watcher validates the producer's phase files at their immutable revision and records the integration checkout's
refresh separately. In the integration checkout `writer submit` and `writer resume` refresh after acceptance.
An identical file change merges directly. A conflicting edit stays in place and the receipt reports
`workspaceView.state = pending`. Retry the view refresh without repeating the accepted publication.

### Isolate a kept collection before a checkpoint

After a person keeps an entire result from a mixed job collection, the operator can preview a
replacement of the unpushed line. Use the watcher's private inventory outside the checkout with
the case, job and claim names to check. Give full commit IDs for the writer tip and origin/develop.

```sh
python3 llm-dlc/tools/sync.py writer isolate "$HOLD" --inventory "$FILE" --expected "$OLD" --base "$DEVELOP"
```

The preview builds unattached objects. Compare the first rebuilt commit with the independent
rehearsal and inspect the counts. Only the kept outputs, job directory, index entry and corresponding
reports change, along with commit numbers in generated messages. Keep the
[backups](operating-notes.md#the-daily-backup-of-itls-journals) on this machine.

For an authorized swap, rehearse on copied refs and ledger. Settle the keeper, pause the writer,
save the boundary and repeat the preview. Add `--collection FIRST --apply NEW` in integration.
FIRST is the independently reconstructed collection commit, and NEW is the exact preview tip.
The command rebuilds both and leaves the writer paused. The private `retained/` ref, `LineReplaced`
journal entry, next barrier, line and landing record move together. Check a lost acknowledgement
with `writer status` and `writer reconcile`. Original receipts stay private. A mapped result input
still has to match its pinned digest. The swap schedules no repeat deliveries.

Refresh integration under the workspace lock and verify local edits before activation. Check a
clean candidate and a refused old parent. Older tools cannot write under the new barrier. Move
producer changes to the new base before requesting a landing. Check all outgoing commits again.
The writer retains the identifiers needed for this check in its private state. It refuses a
newly copied message or file even when no old parent comes with it. A sync omits descendants
of replaced commits when looking for session trailers. The jobs queue still counts a result
on a retained tip as finished, without treating it as an input on the current line.

The user can let exact places of a kept result go out as they are. `LET_GO` in `build/landing/held_line.py`
then names the hold and a digest of the private list of places together with the hold's inventory. A place is
one version of a file at one path, or the message of one commit. Everything else is still refused, including
any later version of a listed file, also when a tool writes it. If the list is missing or differs, nothing passes.
Keep the entry even once these places are on develop. The guard compares a merge with each of its parents, so without
the entry it refuses to land or push any work that began before they reached the line. Remove it when no such work is
left and the last merge of it is on develop.
From then on the listed places are refused like any other text, also in a page that a tool writes again.

Each check reads the decision anew. Once the user clears the hold, new text of it may land, be pushed and stand in
generated pages. Pages that had left it out get it back with the next rendering. Waiting and kept holds refuse, so
keeping it again stops at once what hasn't left yet. Every hold counts for itself, also for text that two of them share.
The replaced commits stay refused as parents, and nothing passes while the holds or the private inventory can't be read.
The next collect brings the result back if its staged copy is still there. Once that copy was released, as after a landing
before the case was kept, only the replaced history has the files. Then the operator restores them from there onto the
current line as a new commit.

A backup from before the swap restores the original history without the new barrier.
Keep that writer paused, stop the consumers and repeat the isolation before resuming.
Check the exact line, journal and recovery point before any restore. Do not replace a writer
that has already resumed from a newer boundary.

### The record of landing requests

For every request to land a commit, `refs/itl/writer/v1/record` says who asked, when, and how it ended. It is one
chain of records, newest first, in the same Git step as what each record describes. `build/landing/landing_record.py`
owns the kinds, their fields and the reasons for a refusal. ITL uses the same ones.

| Kind | Meaning |
|---|---|
| `LandingRecordStarted` | The chain is complete from the named landing on. It can appear again if Git was set back by hand |
| `CommitPrepared` | A private commit. Nobody has asked to land it |
| `LandingRequested` | Somebody asks. `replaces` names the attempt before this one, even if its submission had another name |
| `CommitLanded` | The line moved. There is exactly one for each move |
| `SubmissionSatisfied` | Already there, or brought in by the landing that `landing` names |
| `LandingRefused` | Refused, with one word for the reason. The same attempt can be asked again |
| `LandingRestarted` | The line had moved, so the attempt starts over |
| `LandingGivenUp` | The process that asked has ended. `evidence` says how we know |

The records hold no free text. For a refusal, `text` says where the full reason was kept. The ledger can replace
that row on the next refusal or admission. Use chain order to follow retries even if the clock moves backwards.

`accepted/` or `ended/` holds the final outcome. The writer checks for a competing outcome again when it repairs
an interrupted landing. An agent that wakes up after its attempt was given up is told so and starts over.
The maintenance service gives an attempt up only once every process
that asked for it has ended, never because of its age. A process on another host proves nothing, so its request stays
open. After a restore, whoever asked before the backup counts as gone.

Several processes can work on one attempt. Each has its own `LandingRequested`, and a refusal answers only the one that
its `inputs` name.

Older tools in other workspaces land without a record. The next writer adds those landings from the landing journal,
marked `late` and without a time. Older tools can also land an attempt that was given up. Then the `late` landing is what
counts. Requests of older tools that never landed are missing, and so are requests that a paused writer turned away.
A request that was already being checked when the writer was paused still gets its answer.

If the newest record can't be read, the chain starts again with `LandingRecordStarted`, and `lost` names the record where
the old one broke off. Tools that don't know a newer format leave its chain alone and land without a record. A damaged
ref file of the record stops landings until it is repaired, like that of any other writer ref. If a pinned request loses its ending
ref but the chain still shows that the attempt was given up, resumption and cleanup report the missing ref.
The optional cache `itl-writer-v1/landing-record.json` saves readers from starting at the beginning. A reader
that finds a damaged cache rebuilds its view from Git.

`Authority(root).record.read(after)` returns later records in chain order, oldest first, all open requests and
the private commits that no landing has brought in yet. Pass its `head` as `after` to continue.

### Private heads and captures

`sync.py writer prune-heads --dry-run` lists empty, undescribed, mutable single-parent heads outside the
canonical ancestry. It excludes working copies, conflicts, bookmarks, tags, prepared candidates and all
submitted attempts, including stale ones. Omit `--dry-run` to abandon eligible heads. During preparation
the writer can also discard the temporary output it just created when it loses a race. Blocked attempts
stay available for `writer resume`.

`sync.py writer capture SESSION` resolves the session through the provider registry and seals each completed
stream. Client hooks on an initialized line record a request and start a detached worker. Overlapping requests
for the same session share a pending marker. A later hook or `writer capture SESSION --pending` reclaims an
interrupted request. The commit still captures the producer synchronously, reporting elapsed time, progress
and redaction counts on stderr. Incomplete JSON, UTF-8 tails and
Codex items awaiting a response identity stay private. Each append rehashes the entire prior
source, including its incomplete tail. Only an unchanged prefix from the same source generation,
policy, marker namespace and decisions can reuse its parser state and verified segments. A delayed
provider record that changes a previous response requires the full reader. Cut IDs retain their
original custody even when distinct private inputs produce the same public digest. A private
`sync.py check` scans verified prepared bytes before transfer and reports pending admission.
A missing or damaged segment still fails. `check --rendered` requires the corresponding pages.
A cut binds the exact scanner, generation, offsets, per-record digest and predecessor, and the uncompressed
JSONL digest and length. For each rendering, the restricted index keeps keyed references to the decisions
consulted on every marking pass. A later pass can find a value that the first pass could not see.
Reuse checks value approvals and both forms of review ID against the current decisions. Conflicting
records stop the capture. A record from an older index or a renderer with unknown decision inputs
must be rendered from source before it can supply a new cut. Each rendition keeps its
own immutable identity. A later append or correction can reuse unchanged redacted segments.
An explicit [offline worker capture](../build/orchestration/clients/README.md#seal-and-verify-a-private-trace) uses the same
store for a verified provider prefix and does not register a session for publication.

`sync.py writer work private-transfer --limit N` claims individual admitted deliveries and assembles their
legacy gzip files from verified segments outside the writer lock. It records completion after the ordinary
archive verifies the requested occurrences off host. A public link still needs separate public readback.

An operator can run `python3 llm-dlc/tools/sync.py writer serve maintenance` in the integration checkout
independently of dispatch. It services private transfer, notification, projection scheduling, finding numbers,
review intake, review publication, test costs, script inventory, candidate pages and metrics.
The release operator runs the separate `site` consumer. The oldest uncovered metrics request becomes
due after 30 minutes. A newer request cannot extend its deadline. Use `--once` for one pass and inspect delivery states
with `writer status`. Existing individual workers use the same leases. Restart the worker after landing changes
to the writer. Launch, polling and public delivery retain their own controls.
Temporary writer workspaces and renderers use the worker's disk scratch. When `TMPDIR` is absent or points
under `/tmp`, the writer uses `in-the-loop/writer-tmp` under the user's cache directory.

#### Maintenance verification grant

The integration operator uses `python3 llm-dlc/tools/sync.py writer verification MODE`. Inspection works from another colocated checkout with `status`. Only a person at the integration terminal changes the setting. The grant lives outside the work list. A selected command records the generation. A local seal must match that command, installation, database identity and writer control generation. Pause, restore or replacement can invalidate it. Reissue the setting after inspecting the new boundary. Changing ordinary polling grants no verification actions.

| Mode | Verification work between watcher calls |
| --- | --- |
| `watcher` (default) | Neither verification proposals nor effects. Existing wait, watch, explicit flush, delivery workers and independent polling continue. |
| `shadow` | Read the current pipeline and compare scoped proposal hashes with actual watcher outcomes. Keep at most 128 observations locally. No effect, queue write, delivery or acknowledgement from these proposals. |
| `execute --action collect` | Recheck eligible finishes, freeze outputs, admit matching files and release verified stages. Report skips and withheld results to their owner. |
| `execute --action collect --action resolve` | Also admit exact, unanswered, authorized readiness operations. |
| `execute --action collect --action resolve --action runner` | Also start one runner for the selected jobs or nudge an existing runner. A scoped runner cannot widen its selection. |

Each execute selection replaces the last one. Any nonempty subset of the three actions is allowed. The operator can always choose `watcher` to wait out the lock holder, invalidate its generation and resume through the existing watchers. An absent owner, stopped run, stale generation, mixed-ownership resolution or disabled verification stays outside the grant. Attention, uncertainty and the run mailbox survive a service restart. Neither mode authorizes approval of a source, reopening blocked work, lease rescue, model dispatch or continuation.

Use `sync.py writer verification status` to compare the heartbeat, operation, last pass, backlog age, active selection, loaded code and admitted code. Its `verdict` is `ok`, `slow`, `stuck`, `new-code` or `unknown`, with the reason in words. The heartbeat comes from a thread of its own, so `stuck` is judged by how long the pass has been at one step. A dirty implementation, old schema or failed preflight needs the operator. A continuous `sync.py writer serve maintenance --handover` may try once per admitted implementation digest. Current work must settle, the clean implementation on the admitted line must load in a fresh interpreter, and the generation and digest must still agree. The service remembers failed and successful attempts across process replacements. A failed check leaves that version paused. A different version can pass its own check. To retry a previous version, refresh the integration checkout and restart the service manually. A restart never retries blocked rows.

#### Shared verification keeper

The single-run and queue watcher share the same proposals, input checks and operation journal. The pipeline owns job eligibility, staging and release. The keeper serializes work on the default checkout and defers an action outside its scope. Calls carry the exact job selection or the request keys and requester digest. A completed submission is identified by its `keeper/ACTION/DIGEST` key, canonical ancestry and file inventory. The keeper records a failing follow-up check separately. A conflicting inventory, unavailable queue, unresolved submission or unknown runner start needs inspection. A watcher can inspect current issues without consuming notices through the work list. Normal watcher observations consume new notices and the originating run receives its own completed jobs. Operator-only source decisions stay open. See [collection and recovery](../jobs/README.md#collection-and-recovery).

#### A private view of upcoming work

Use `python3 llm-dlc/tools/sync.py writer upcoming` for up to twelve rows, decisions first. Add `--attention`, `--brief NAME`, `--run NAME`, `--job ID`, `--consumer NAME`, `--limit N` (1–100), `--item KEY` or `--json`. A filtered query also finds settled rows. The JSON contract `itl-writer-upcoming/v1` includes per-group omissions, observation time, source health, job and writer boundaries and a read-only inspection command per row. Conditional eligibility cannot reserve capacity.

The integration service replaces an owner-only `upcoming.sqlite` under the local writer directory. Readers use immutable, read-only connections. Deleting this file loses no decisions, permissions or evidence. Keep it out of repository exports and backup restores. There is at most one refresh in flight. At the default interval the observer coalesces changes for 15 seconds and rechecks job history within 60 seconds even without a signal. A moving observation gets one retry. The answer is stale when one of its rows can have changed since, or after 120 seconds. It's partial when a source was incomplete, and names that source. A ledger that is behind the newest landing is only mentioned, unless the list is empty. A source that moved without touching a listed row doesn't make it stale, but `--json` names it under `moved`. A row that is new since then isn't noticed, unless the list is empty. A time in the list, as in `lease active · in 10s`, counts from the moment of reading, to the second. A stale list shows none, because it may have changed: a deadline that has passed says nothing about whether the work ran. An unknown identity, absent compulsory input or unsafe file yields no forecast. Stale, partial and unknown answers exit 1. Use `brief_queue.py intake list`, `jobs/pipeline.py status ID` or `sync.py writer status --event EVENT` for current authority. Agent queries never trigger a refresh.

For a consumed setup, the [forecast](../build/orchestration/queue/upcoming_work.py) can show a lone unapplied
`pins.json` alert as settled. It checks the producer and generation and requires the receipt, lock, retained
pins and applied snapshot to agree at the exact setup landing. Missing or inconsistent evidence
leaves the alert open. The job keeps its conflict record either way.

The metrics worker uses `release render --sessions SID ...` on the pinned tree for the union of sessions
changed since its last successful input. A later delivery already covered by that input can finish without
another render. Archive measurements supply compressed sizes for previously admitted cuts with a null size.
The ordinary `release render` remains the complete rebuild. During rollout a producer emits loose segments
and full descriptors until the canonical line carries the packed reader. Refresh older workspaces before
using them to read new cuts.

`sync.py checkpoint --rev REV --queue` and `sync.py release --rev REV --queue` acknowledge durable requests.
On an initialized line the ordinary synchronous forms execute the deliveries of their own request. A rejected
checkpoint leaves local admission available. An earlier request subsumed by a later remote tip records that
observation separately from a confirmed individual transition. A promotion request retains its old main SHA,
selected revision, full range identity and eligible trace identities. Each public delivery requires that
authorization. `writer work public-transfer`, `writer work promotion-finalize` and `writer work checkpoint`
can run independently. Remote success is confirmed from the served representation or the branch and tag.

On an initialized line the inventory binds each non-withdrawn trace's session and digest to a
`remote_verified` ordinary trace-log occurrence. The private inventory records its ID and uncompressed
size in `private.digest`, and in `private.resealed` for a replacement. The check covers manifest-only
sessions. A missing job receipt or unexplained missing input blocks the request. A failed or out-of-memory
job with an explicit empty output list may have a matching missing output record if the archive records
no loss. The result must name the exact missing output occurrence. For a later job whose source alone
belongs to the frozen range, the writer can verify its ordinary archived result locally against its
remote receipt, job, attempt, source and occurrence. The inventory records the receipt that explains
the absence. Missing or inconsistent evidence stays open. Earlier inventories retain their meanings.
Before issuing the first transfer request the writer restores the smallest, median and largest pending
objects by expanded size directly from the ordinary store, checking their lengths and digests. The command
retains the sampled digests. Preview reads only the recorded custody evidence for this check.

The synchronous command drains only its own transfers. Preparation and readback proceed one at a time.
One remote observation admits up to 16 deliveries over at most 15 seconds. Long preparations revalidate
when the observation expires. Each PUT checks withdrawals after transfer admission. The promotion takes the checkpoint lock only for its final push and remote readback. The push still
requires the frozen base, forward ancestry, a free tag name and atomic acceptance. A transient delivery
failure leaves other eligible work runnable. Short HTTP reads, transient private store failures and
interrupted TLS connections retry. Complete corrupt objects and authorization failures block immediately.
Public deliveries wait 2, 4, 8, 16, 32 and 64 seconds and stop at seven consecutive failures. Numeric
`Retry-After` can extend a wait up to 600 seconds. An explicit retry resets the consecutive count and
retains lifetime attempts. Resume the same revision with the same test selection and reason. A live lease
remains with its owner until settlement or expiry. Withdrawing a selected trace requires a new revision.

Each verified streamed readback produces one durable `TracePublished` event. Its original name, served
name and byte count allow recovery between verification and the delivery acknowledgement. The finalizer
checks the complete set against the request and verifies the publication fact batch in the private archive.
The batch covers the range's original and replacement names, including records reused from interrupted
requests. A verified original already served at its address stays the public copy.
If Git accepted the update before the ledger recorded it, the same command reconciles the exact tag
object, its target and the observed main history. The release state distinguishes requested inputs,
distinct verified objects, publication facts and retries. PUT counts and compressed bytes cover successful
delivery attempts. The transfer journal also measures attempts whose answers were lost. For initialized
releases `work.deliveryWallSeconds` runs from issue to the last verified delivery, including downtime.
The finalizer's own `timing_seconds.publish` covers its remaining publication checks.

An initialized rehearsal runs the same delivery path in an independent clone. It verifies the final
ledger acknowledgement and exact served set. The job compares the writer with its expected tools before
launch and checks the actual clone's revision afterward. It limits redactor processes to the job's CPU
allocation and streams counts and timings. The private sample is restored from a local store seeded
with the disposable spool. Its timing excludes live network latency and the default test run.

`sync.py writer status --command ID` lists the command and its deliveries. The same interface accepts
`--submission`, `--event`, `--run` or `--commit`. `writer rebuild` replays only read models from their facts.
`sync.py trace --json REV` reads that revision's committed manifests and overlays verified publication,
withdrawal and release facts. Its public link is present once the selected representation has verified readback.

### Review and run receipts

[Private result inputs](../jobs/README.md#collected-inputs-in-a-private-workspace) bind a job's
export to an admitted revision and collector digest. `brief_queue.py project-publish URL --stage`
checks a prepared comparison against those inputs and writes only to the owner's private review
cache. Same-run Lean reuse requires the original producer, source commit, kernel and model
receipts. A consumer rederives the proof from Git even if the cache is gone or has changed.

The collector identifies the result by job ID, receipt digest and admitted ancestry. A relevant landing queues
review intake. The corresponding case, registration and inputs must be present before preparation can proceed.
A missing registration parks intake until a landing supplies it. Manual publication covers
matching unclaimed intake with a verified review receipt. The review command freezes those inputs on private storage. Its renderer checks the JSON, Markdown and sidecars
as one generation. The writer validates the selection again at publication. An interrupted or superseded
delivery leaves the previous complete review readable. Retrying uses the retained original job receipts.

The admitted comparison schema and registered folder identify a project. An embedded public comparison under `public/` or `first-registration/` must match its parent, including the source and both pins. Ambiguous inputs remain visible in the projection result. Candidate page rendering is independent of case selection. The selected review must cover the exact earlier collector receipts.

A linked observation under `assessments/KEY/callers/NAME/` belongs to the assessment. Its `ReviewEvidenceAvailable` event keeps the caller directory in `caller` and the job's project entry in `callerEntry` alongside the job and receipt digest. A receipt arriving first waits on that assessment. Intake checks the named public comparison against its registered parent and rejects competing registrations or plans in the caller directory. Coverage requires the same relationship at the selected review source and the current tip.

From integration an operator can preview historical supporting triggers with `sync.py writer reconcile-backlog --non-cases --dry-run`. Inspect the original event, admitted file, current parent and preserved rows before running `sync.py writer reconcile-backlog --non-cases --approve-plan SHA256` at a terminal with the returned `planSha256`. A changed plan requires another inspection. The disposition `inapplicable-trigger` retires that delivery only. It neither publishes a review nor changes an operator command. Ordinary backlog reconciliation never selects these triggers.

Maintenance records a review intake watermark in ledger progress. Each pass takes up to 32 eligible intakes. Publication waits for the snapshot, including outstanding claims. Later arrivals have their own window. Notifications run before a transfer burst. A burst reuses one reconciliation for up to 64 claims and yields after five seconds between transfers or at the first retry or lost lease. An individual upload can exceed that budget. An explicit empty binding list needs no renewal thread. Every delivery still gets its own token, generation check and receipt. A matching transfer can wake a metrics wait as soon as assembly finishes even while upload is pending. Other backoff and the earliest uncovered metrics deadline survive. The service retains a bounded timing and outcome summary, separate from private error text.

One review work unit leases the ready
commands for the same repository brief named in the frozen plan. Commands without a recognized brief,
legacy commands and direct publication can still run individually. A case that fails preparation keeps
its own retry. For the ready cases the writer validates all selections against one parent and publishes
their disjoint files and change notes together. An overlapping output or stale parent stops that publication.
New evidence arriving later can cause a later update. No future work has to complete before publication.

A grouped submission records a map of per-command manifest digests in the admitted descriptor. The
same Git transaction installs the ordinary `review/COMMAND` receipt lookup for every member. Each
command verifies its own files, records its own view and retains its own disclosure decision. Recovery
can acknowledge a single member even after other members have completed. For `writer work review`
the limit counts groups and the response lists individual deliveries.

`sync.py writer serve CONSUMER` runs one class of deliveries across watcher turns. Use `--once` for a single
iteration. `writer work CONSUMER --limit N` drains a bounded number. Separate consumers own private transfer,
public transfer, checkpoint, promotion finalization, review intake, review publication and generated files.
Test costs precede their dependent script inventory. Only one worker at a time leases a test-cost request.
Each request takes the current line as its input. If the writer already confirmed a fresh inventory at that
exact commit, the worker returns a coverage receipt. A changed commit gets a fresh estimate even if the
request arrived late or the inventory file looks unchanged.
The ledger retains the event, lease attempt and failure
reason. A consumer renews its 300-second lease while handling a delivery. A dead worker
stops renewing. An interruption during handling or settlement releases only the worker's own token. Twenty consecutive non-transient failures block that delivery. A wait for an
upstream result resets this count. `writer retry EVENT CONSUMER` reopens one failed delivery. Add
`--include-leased` to recover a stranded claim while workers are idle. An active delivery worker prevents
the override.

`writer status --consumer NAME` reports the latest observed event, the contiguous settled position and the
first outstanding event for that consumer. A later completion cannot conceal an earlier gap. `writer reconcile
--from DESCRIPTOR` verifies the selected position is on this writer's journal and fills missing delivery rows
through the observed tip. A settled receipt retains its state, and the operation runs no consumer. Status and
receipt lookup on an uninitialized host preserve the empty destination needed for a restore.

`sync.py writer reconcile-backlog --dry-run` lists provably obsolete work, its successor and the
live or uncertain items left alone. Omit `--dry-run` to revalidate under lock, mark covered deliveries
done and cancel obsolete recorded commands with a `superseded-backlog` receipt. This dispatches no
work. A live lease, ambiguous spawn or review still due retains its place in the contiguous cursor.

On the initialized line, `single_run.py start` records a continuation command with its selected Git SHA,
generation, retained instructions and dependency. A synchronous launch leases and settles its event.
Completion settles the wake and the watcher-only poll in one transaction. `--queue-leg` returns its command ID. A change of
inputs can replace an unreserved command. Cancellation and replacement commit together and fail if
the old command acquires a reservation first. Replaying an earlier completion leaves a later leg's slot intact.
When a watcher uses `single_run.py wait` or `jobs` after a controller upgrade, a missed release can be
retried only for the selected completed launch with matching run and cause, no live controller and a free
loop lock. Resume an unfinished setup with `single_run.py start NAME` from the integration checkout.
Its private head remains pinned through ordinary collection advances. A worker rechecks
the member, hold, budget, capacity and selected SHA before launch. An ambiguous spawn consumes its reservation
and exposes `launch_unknown` until the same leg supplies its identity. A repeated named finish returns the
existing receipt. A domain case still awaiting its review reports that condition.

`brief_queue.py next --finished` selects the sole stopped active Brief Workflow phase. Supply the
run name when there is more than one. An entry name is also accepted when it identifies a single
brief. If the same name identifies its domain run, repeating that name retrieves the domain receipt
even after review starts. Name the review or final run to finish that phase. The finish is bound to the controller leg across
queue-code handovers. A failed checkpoint or cleanup resumes after landing. A pending queue journal
has its own retry. Review launch can reconcile a dead domain controller only with a matching
intent, PID, recorded identity and free loop lock. Skips and waivers are checked again before
landing. Ownership follows jj's rewrite predecessors, including squash inputs.

`sync.py writer polling status --queue brief-queue` shows the authority to poll. Its initial mode is
`watcher-only`. A person can choose `armed`, `watcher-only` or `stopped` for that queue. The armed worker
originates an ordinary dispatcher poll. A watcher-only wake records one request for attention. An older wake
cannot act under a newer arm or stop generation. `writer select-parent --run RUN --generation GEN --rev SHA`
records the checked parent selection. `writer replace-brief --entry ENTRY --source FILE --expected-digest SHA256`
lets the operator replace an unstarted entry's approved instructions. The response identifies the replacement.

`writer pause` fences admission and new leases. From the integration checkout, `writer backup --to NEW_DIR`
preserves the paused refs, command database, private run inputs and accepted cuts. `writer restore --from DIR`
verifies the bundle and files in an empty authority and leaves it paused. That takes minutes, because Git writes every
ref to disk: about three for 15,900 refs on a busy machine. `writer reconcile` recovers the
accepted Git descriptors. `writer rebuild` restores the views without executing their effects. `writer activate
--version 1` resumes compatible workers. The backup contains private material and belongs on private storage.

Before activation, check `mode.itl` in the restore result. The backup carries [assignments for uploads and finding numbers](../factory/README.md#handing-work-over).
The dark run's timer belongs to the machine. If the restored writer has assignments and the timer won't run here, the operator can
return them with `python3 llm-dlc/tools/sync.py writer hand-over --to older`. The writer stays paused. Otherwise the older worker
will wait for a worker that never starts.

### Retaining private writer refs

From the integration checkout use `sync.py writer gc --dry-run` on a reconciled writer to inspect
eligibility. Pause before applying. The default `--keep-days 7` starts aging historical pins at
their first recorded observation. An explicit zero allows immediate cleanup. A preview records
nothing. A cleanup that prunes first makes and verifies a backup in private storage. The plan
identifies the inventory before and after, including the generation, and rechecks ownership before
a conditional Git transaction. An interrupted acknowledgement can be recovered from the plan and
resulting inventory. A retired stale attempt retains its frozen request and receipt in the ledger.

Eligible pins are redundant prepared revisions on the line and abandoned preparations with stale
evidence, plus complete alias groups of obsolete stale or superseded attempts, with their `ended/` ref. The record of
landing requests itself is never shortened. Active, blocked,
unindexed and phase-owned attempts stay pinned. Workspaces, named refs, outstanding work, retained
receipts, the journal, accepted and checked revisions remain protected. Unknown aliases stop cleanup.
Git and jj own physical object expiry. The backup stays private. Restore a fresh post-cleanup backup
into an empty writer to audit recovery.

### Migration and rollback

If initialization finds only `events.sqlite-shm`, the writer requires an exclusive file lease
and checks the inode and absence of a database, WAL and journal before moving it to a new
`retired-*` directory. In-use files and ambiguous side files still require recovery.

Use `sync.py writer shadow --rev SHA --base PREVIOUS` to compare pinned Git bindings, publication evidence,
the legacy metrics reader and promotion membership. The shadow includes historical gaps, the operator's current
queue generations and entries needing a source decision. It executes zero deliveries. In the integration
workspace, `writer init --base SHA` prepares those observations, fences the former writers and rechecks the
exact parent, queue and outstanding remote intents. This is one ref transaction. The import gives the existing
alert keys and approved brief contents durable identities, preserves the held queue, and leaves past requests as
observations. `writer polling status --queue brief-queue` also reports the last handled wake.

Before any commit attempt, `writer rollback --backup DIR` can retire a paused installation at its verified
baseline. It cancels unstarted launches, preserves the ledger and returns routing to the previous writer.
To install again, use `writer init --base SHA` at the current integration parent. It checks for surviving refs,
a pending restore, commit attempts and unsettled work. Recover those first if reported. A settled ledger stays
under `itl-writer-v1/retired-*/events.sqlite` in the common Git directory. The new baseline and its queue
approvals are ready before the ref transaction selects the writer. If the import or ref transaction fails,
retry initialization at the current parent. A successful installation starts paused.

To roll back an active generation, pause it, reconcile its receipts, back it up and activate a compatible
version at that same tip. An unsupported version leaves the line paused. Restore the backup to an empty
authority to rehearse a cold recovery. The bundle carries the ref history. The private database and input
store carry launch reservations, pending destinations, retained proof manifests and source selections. A
read-model rebuild is safe before activation. Keep the restricted source archive under its existing custody.

The recovery boundary also carries the queue state and the named pending runs' continuation text and
controller records. A recovered process must match its recorded boot identity, start time and logical leg.
An unmatched previously started leg becomes `launch_unknown`. Its reservation and earlier observations stay
in the ledger. A verified public-transfer receipt retains the time of its first successful readback on replay.

A qualified correction has an immutable mapping from the named digest to the successor cut for the selected
policy. The publisher requires a frozen promotion that covers the original, verifies the successor's public
bytes, and records both identities. A withdrawal fences both addresses until deletion and purge readback.
`sync.py writer site` exports the last visible site generation. `writer site --rev SHA` reads its public test
and inventory from the annotated promotion tag and works without the proof host's database.
