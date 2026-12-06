---
queue.kind: product
queue.setup: none
---
# Start a family's proving session as a compacted fork of its parent

## Outcome

A brief that delegates rounds already sends its cases' proof (domain) runs to one proving session per family and client (`members.domain.session=family`, `llm-dlc/tools/proving.py`). After this brief, that session starts as a **fork of the parent brief's own session, compacted before its first case**, instead of a fresh session that knows nothing. The fork is disposable: it is thrown away at the end of its life, and the parent session, which is never written to by a case, is what persists. The next brief that needs proofs follows the same pattern from its own session.

The user, 2026-12-06: this pattern "has worked really well for us in the past and is much better than starting from a fresh context window". Most proof successes came from long sessions (VF-122). The library's own long session (Codex `c3caedf3`) has never been stopped by the provider's filter. Fresh case sessions took both of 2026-12-06's stops within minutes.

It builds on the round-workflow fix line (`in-the-loop-round-workflow-fixes`), which lands just before it. It runs before the concurrency library resumes, so the library's next round is the first live use. It also turns narrowed checkouts off by default (item 8), since forked cases and narrowed views touch the same code. Keep it small. Everything else waits for the hardening brief.

## What to build

1. **Fork at the start, for both clients.**
   - **The trigger:** when a family proving session has no session yet, its first turn starts as a fork of the parent brief's domain session, the session the parent's last leg ran in.
   - **Claude Code:** forking exists (`single_run.py start --fork`; the queue already forks for kinds with several agents).
   - **Codex:** the CLI supports `codex exec fork <SESSION_ID> <PROMPT>` (0.174 here), but `single_run.py` refuses a Codex fork today. Add a fork path to `agent_client.py`: fork the parent's thread and record the new thread as the proving session's binding. The parent's binding must be untouched.
   - **The cases follow the parent's client (the user, 2026-12-06).** A fork can only be made on the parent's own client. With forking on, a family's case domain runs take the parent's client, and its model and effort unless the family sets them. Refuse a member setting that names another client while forking is on, at `families set`, and say why, so a mismatch can't fall back unnoticed.
   - **Fallback:** a parent with no domain session yet starts its cases' proving session fresh, recorded as such.
2. **Compact the copy before its first case.**
   - **Today:** `--compact-first` is refused for a new session, a fork included.
   - **The change:** allow it for a fork, compacting the fork's copy before its first text. The parent is not touched.
   - **Mechanism:** for Codex, use the thread compaction the client already has (`thread/compact/start`). For Claude Code, use the compaction the loops use.
3. **The setting, and a configurable lifetime, default per round.** Turn it on with `members.domain.session=parent-fork`: the family's proving session, started as a compacted fork of the parent's session. `family` and `fresh` keep their meaning. Add `members.domain.forkLife=round|brief`.
   - **`round` (the default):** each round forks the parent afresh at its first case, so the fork carries the parent's review of the previous round. The round's cases share it in turn, and it is closed when the round seals.
   - **`brief`:** one fork serves all the brief's rounds and is closed when the parent finishes.

   The user wants both, to compare them. Record which life each case ran under, so the first live rounds can be compared.
4. **A fork case uses the full checkout.**
   - **Today:** a case under a narrowed view (`assisted-assets` and the others) never shares a session. With item 8, a view narrows only when it asks to, so this matters only for such a view.
   - **For a case in a forked family session:** the user decided the fork wins. The case works in the full checkout and is labelled a fork case (`assisted`, `forkOf` the parent session). Its receipt says the declared view was not applied, and why.
   - **The named assets still reach it.** A fork case keeps its view's named assets (hint files, the previous report), given as paths in the full checkout without narrowing. Under an ordinary view, a member with an assessment key gets neither (`brief_queue.py`, where `projectHints` and `previousReport` are set), so dropping the view must not drop them.
   - **Cases not in a forked family session:** keep their views as today.
5. **A record of the line's past forks, handed to each new fork (the user, 2026-12-06).**
   - **Why:** a new fork should not rediscover what earlier forks did, and should still be free to choose its own approach. If it hits a major snag, it can look at how an earlier fork handled the same thing, instead of solving that complexity again from scratch or solving it differently without knowing.
   - **What it carries across:** what the parent knows reaches a fork in two ways only. One is the copied conversation, which compaction summarizes and so loses detail. The other is committed files. Don't rely on auto-memory: Claude Code keeps it per project folder, no run workspace on this machine has one, and Codex has none. This record is the committed file.
   - **One record per family, committed.** It has a section the parent maintains: what the brief is after, what is settled, conventions, and where things are. Below it is one entry per past fork session, written from a fixed template kept in the repository.
   - **Each entry's facts are filled by the tooling, from records:**
     - the fork session's id, the parent session it forked from and when, its client, model and effort, its fork life, its rounds, workspace and generation, start, end, cost and turns;
     - for each case turn: the case, its PR or assessment, the outcome (reported, blocked, set aside, held by policy), the change ids it landed, and its result paths;
     - where to look deeper: `llm-dlc/traces/SESSION/summary.md`, the redacted log snapshots in `llm-dlc/traces/SESSION/logs/`, the case run's `loop.log` and `events.jsonl`, and the round's member record and results;
     - a mark if the provider flagged the session.
   - **The story is written by the fork, at the end of each case turn:**
     - what it set out to do and the approach it took, and what worked;
     - each major snag: what it was, how it was solved or not, roughly what it cost, and where it is in the log (the snapshot, and something searchable such as a commit id or a heading);
     - what to reuse (scripts, harnesses, hint files, models), by path;
     - what it would tell the next fork, and open questions.
   - **The parent curates at the round's return.** It checks the story against the records, corrects and trims it, marks what is settled, and updates its own section. Keep an entry short, around 40 lines: the detail lives in the files it points to.
   - **The handoff.** The fork's first text, after its compaction, names the record and says three things: read it; it is guidance, not a script, so choose your own approach; and before solving a major snag, check whether an earlier fork met it.
   - **Linked across briefs.** A parent session continues across briefs; the long Astra session serves the library, Lean hardening-5 and Kafka. So the first fork of a new brief also gets links to the records of the earlier briefs the same parent session served.
   - **Digging deeper.** A fork reads a past session's published, redacted forms only: its `summary.md`, its redacted logs (`sync.py adopt-logs` brings them into the workspace when they are missing), the case run's `loop.log` and `events.jsonl`, and the records. It never reads raw transcripts or Codex rollouts, which are the restricted class. If those are not enough, it may fork the past fork session, on the same client, and ask it how it handled the snag. That question session is thrown away afterwards. It is recorded in the entry (what was asked, and the gist of the answer) and counted in the case's cost. A flagged session is never forked (VF-046). Its entry carries the summary only, so its log's content is not pulled whole into a new session.
   - **Seed the first record from history.** Build the concurrency library's record from rounds 1–3's records, read-only: the facts, and the reported summaries as the stories. Those cases ran fresh sessions, and their entries name those sessions. The library's first forked round then starts with what the earlier rounds learned.
6. **Flags and failures.**
   - A flagged parent cannot be forked (VF-046). The first case then starts a fresh session, and the receipt says why.
   - A fork that the provider flags is closed as proving sessions already are. The next round forks the parent again, which is unaffected.
   - The stopped case stays held under the user's policy.
7. **Where it runs.** The fork runs in the proving session's workspace. Its inherited context names the parent's workspace paths. The first text says which checkout is its own, and that the parent's workspace is not to be edited.

8. **Narrowed checkouts off by default; named files kept (the user, 2026-12-06).**
   - **Why:** the advisor's analysis (2026-12-06) is summarized here.
     - Only the concurrency library has used views: 6 `assisted-assets` cases, 0 `blind`, and `fork` never built.
     - They caused four kinds of failure: a reused setup's record could not be written from the narrowed checkout; files landed after the sparse checkout was made were missing from disk, and `pipeline.py status` misreported their jobs; a case was refused by its view's pinned digest; and asset lists grew to 69 files, most of them setup records.
     - No result depended on independence: no blind arm ran and no pair formed. The user's direction since VF-050 puts advancing the product ahead of blinding.
     - The part that worked is naming the parent's hint files and earlier report for a case.
   - **The change:**
     - Any view, the ordinary one included, may carry named assets with their roles. The case's comparison names its hints and previous report from them.
     - A view hides nothing unless it asks to narrow (for example `narrow: true`). The narrowing code stays, for an assembly line later.
     - A member under a view that does not narrow may share a proving session: drop the refusal in `rounds.py` and `round_handoff.py` for such views.
     - Remove the never-built `fork` view mode from new declarations, so it isn't confused with forked proving sessions. Records that name it stay readable (none does).
   - **Records stay readable:** the sealed receipts of the library's rounds 1–3 (`exposures`, `pairs`, `effective.checkout`) read as before.
   - **Update** the specification's views table, `ARCHITECTURE.md` and the operating notes about narrowed workspaces.

## Settings to apply after landing

The watcher sets `members.domain.session=parent-fork` with `forkLife=round` for each family that delegates. The cases then follow each parent's client:
- **Astra parents, Astra forks:** the concurrency library, Lean hardening-5 and Kafka 30-PR.
- **Fable parents, Fable forks:** proof-follow-ups, pr-first-attempt-evidence and continuous.
- **Transfer-10:** the user moved its parent to Fable 5.2 xhigh, continuing session `2dca147d`, so its cases are Fable xhigh forks. Its Opus setup stays as it is.

Report what each resolves to: the parent's client, model, effort and session, and what the first case would fork.

## Acceptance

Cheapest tests first, with stand-in `claude` and `codex` executables. Show:
- the first turn forks the parent and compacts the copy before the first text, in that order, for each client;
- the parent's transcript or thread and its binding are byte-identical afterwards;
- a second case of the round continues the fork;
- the next round forks afresh under `round` and continues under `brief`;
- with forking on, a case runs on the parent's client, and a member setting naming another client is refused at `families set`;
- a parent with no session yet, or a flagged parent, falls back to a fresh session with a recorded reason;
- a fork case under a declared narrowed view runs in the full checkout and its receipt says so;
- for a stand-in fork with two case turns: the record's facts are filled from the records, the fork's story is appended at each turn's end, and the parent's curation step runs at the round's return;
- the next fork's first text names the record, and for a new brief the earlier briefs' records of the same parent session;
- a question fork of a past fork session runs on the same client, leaves the past session byte-identical, is refused for a flagged session, and is recorded in the entry;
- the seeded record of the concurrency library's rounds 1–3, built read-only, names each case's session and outcome;
- a case under an `assisted-assets` view that doesn't ask to narrow runs in the whole checkout, with its hints and previous report recorded; a view that asks to narrow still narrows (the existing tests); a member under a view that doesn't narrow may join a proving session; a new declaration with the `fork` mode is refused; the sealed receipts of rounds 1–3 still read.

Then a read-only replay on this machine: resolve the fork source for the concurrency library (Codex `c3caedf3` and its thread binding) and for a Fable family (session `2dca147d`), without any model call. Report what each would fork.

## Ownership

- **Don't change** a case that is not in a family proving session. Don't change the default `session=fresh`.
- **Leave to the hardening brief:** messaging work into a running turn, and a session choosing among waiting cases. Don't change the Kafka 30-PR brief. Its rounds 4–5 pair blind arms against assisted ones, and the user will decide before it starts what they become, now that views don't narrow by default.
- **Don't release** parked or dead-lettered entries.
- **Update** `ARCHITECTURE.md`, `llm-dlc/specification.md` (*Families and rounds*), the docstring of `proving.py` and VF-122 where this changes what a proving session is.

## No setup phase

Queue this without a setup phase: the work is in this repository's run tooling, and its tests use stand-ins and the machine's own records.
