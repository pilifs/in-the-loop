---
queue.kind: product
queue.setup: none
---
# Start a family's proving session as a compacted fork of its parent

## Outcome

A brief that delegates rounds already sends its cases' proof (domain) runs to one proving session per family and client (`members.domain.session=family`, `llm-dlc/tools/proving.py`). After this brief, that session starts as a **fork of the parent brief's own session, compacted before its first case**, instead of a fresh session that knows nothing. The fork is disposable: it is thrown away at the end of its life, and the parent session, which is never written to by a case, is what persists. The next brief that needs proofs follows the same pattern from its own session.

The user, 2026-12-06: this pattern "has worked really well for us in the past and is much better than starting from a fresh context window". Most proof successes came from long sessions (VF-122). The library's own long session (Codex `c3caedf3`) has never been stopped by the provider's filter. Fresh case sessions took both of 2026-12-06's stops within minutes.

It builds on the round-workflow fix line (`in-the-loop-round-workflow-fixes`), which lands just before it. It runs before the concurrency library resumes, so the library's next round is the first live use. Keep it small. Everything else waits for the hardening brief.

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
   - **Today:** a case under a narrowed view (`assisted-assets` and the others) never shares a session.
   - **For a case in a forked family session:** the user decided the fork wins. The case works in the full checkout and is labelled a fork case (`assisted`, `forkOf` the parent session). Its receipt says the declared view was not applied, and why.
   - **Cases not in a forked family session:** keep their views as today.
5. **Carry what the parent knows, and what the fork learns.**
   - **The risk:** with per-round forks, deep knowledge of how to carry out the brief must survive compaction and reach the next fork.
   - **The notes file:** give each family a committed proving-notes file. The parent updates it before it delegates a round. The fork's first text names it, so it is read whatever the compaction kept. The fork appends what it learned when its turn ends. The parent reads it at the round's return.
   - **Don't rely on auto-memory:** Claude Code's auto-memory is kept per project folder, and no run workspace on this machine has one today. Codex has none. What the parent knows reaches the fork in two ways only: the copied conversation, which compaction summarizes and so loses detail, and committed files.
6. **Flags and failures.**
   - A flagged parent cannot be forked (VF-046). The first case then starts a fresh session, and the receipt says why.
   - A fork that the provider flags is closed as proving sessions already are. The next round forks the parent again, which is unaffected.
   - The stopped case stays held under the user's policy.
7. **Where it runs.** The fork runs in the proving session's workspace. Its inherited context names the parent's workspace paths. The first text says which checkout is its own, and that the parent's workspace is not to be edited.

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
- the proving-notes file is named in the fork's first text and appended at the turn's end.

Then a read-only replay on this machine: resolve the fork source for the concurrency library (Codex `c3caedf3` and its thread binding) and for a Fable family (session `2dca147d`), without any model call. Report what each would fork.

## Ownership

- **Don't change** a case that is not in a family proving session. Don't change the default `session=fresh`.
- **Leave to the hardening brief:** messaging work into a running turn, and a session choosing among waiting cases. Leave to the user: the narrowed views' future in general. The advisor is analysing it.
- **Don't release** parked or dead-lettered entries.
- **Update** `ARCHITECTURE.md`, `llm-dlc/specification.md` (*Families and rounds*), the docstring of `proving.py` and VF-122 where this changes what a proving session is.

## No setup phase

Queue this without a setup phase: the work is in this repository's run tooling, and its tests use stand-ins and the machine's own records.
