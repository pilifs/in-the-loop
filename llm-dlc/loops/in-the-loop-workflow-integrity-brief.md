# Close the workflow gaps found on 2026-12-02

## Outcome

The runs of 2026-12-02 (`in-the-loop-promotion-design`, `in-the-loop-pr-intake-routing`) and the work around them showed several workflow gaps outside VF-097:
- sessions losing their binding to commits;
- hand steps at every landing;
- blind spots in what a checkpoint reads;
- archive records nobody can withdraw;
- loops that keep continuing or stop for the wrong reason;
- queue settings that take four steps to change.

After this brief, each of these is either handled by the tools themselves or refused with a clear reason, with a test that fails on today's code. Update `ARCHITECTURE.md`, `llm-dlc/specification.md` and `llm-dlc/operating-notes.md` in the same commits, and update VF-101 item by item.

## Order and scope

This runs after `in-the-loop-pr-intake-routing` and before `in-the-loop-vf097-lessons`. Leave these out:
- VF-097's items, which the next brief takes up. These include the disk floor that a spool-reserve pause would belong to, and the script inventory at landing.
- VF-100's three redaction policy changes, which wait on the user's decisions.
- Reusing segments between a session's snapshots.
- Building a caller's class path from its readiness receipt.
- The monitor checker's signature support.
- VF-101 items 11(a), 11(b), 11(d) and 11(e).

## 1. Commit-to-session binding

- **A commit from a second workspace carries no trace line for the session making it.** In a workspace other than the one whose project folder holds the session's transcript, `sync.py commit` never syncs that session: `session_transcripts()` reads only the workspace's own `claude_project_dir()`. So the commit lands with no `LLM-Trace` line for it, and `check` still reports 0 errors. Seen with the advisor session `e61d882b` committing from `~/code/in-the-loop-advisor-notes`: `qwqwnvsp` landed without its line. The workaround was `sync.py sync SID` by name, which also re-renders about 580 other sessions' summary and metrics files that then had to be restored. Make `commit` always include the running session (`running_session()`), wherever its transcript is, without re-rendering other sessions. Have `check` warn about a commit made during a session that carries no line of it.
- **One session's manifest written from two workspaces conflicts at every landing.** The watcher's commits in the default checkout sync the advisor session too, so both sides add logs to its manifest (seen at the landing of `vqovqnpt` as `sruurtps`: logs `db6e66d3` against `2974d46b`). `regenerate` reconciles URL-only changes only, and the watcher had to re-render the manifest by name. A manifest's logs and commits only ever grow: merge them as a union, and refuse only a real disagreement about one log.
- **A log missing locally is still an error until someone runs `adopt-logs`.** Since logs are sealed at commit, `adopt-logs` finds them in the private archive, but nothing runs it by itself. The commit checks of `ntuxynon` (entry 44's setup) and `vqovqnpt` each listed 5 logs as missing until `adopt-logs` took them "from the private archive on this machine". Have `check`, and the check after a commit, resolve a missing log from the archive by its digest before calling it an error, or have `commit` and landing run the adoption they now trust.
- **A redaction-policy bump rewrites every manifest inside the next feature commit.** `tlryqlqv` carried 455 `manifest.json` files whose only change was `redaction_policy` 8 → 9 (the bump of `138558f870`). Record the policy version once rather than in every manifest, or have the bump's own commit carry the rewrite.

## 2. What a checkpoint does not see (VF-101)

- **Item 11(c).** A checkpoint applies the redaction decisions of the checkout it is asked from. Apply the decisions of the commit it pushes, as a promotion now does.
- **Item 8.** Open zip, xz, zstd and bzip2 containers and UTF-16 text, or refuse what cannot be opened. Refuse a push when a replace ref or graft is in effect. Stop decompressing whole logs in memory in `stored_digest`, `_from_workspace` and `judge_sealed`.
- **Item 10.** A log that is withdrawn, or that the rules later refuse, should not stay readable in the ordinary class.
- **Item 6.** The wrangler fallback must not write over an existing object. Mend the test that relies on it another way.
- **Item 9.** Give the detection store's rows an integrity check. Stop `CheckCache.snapshot`'s shortcut by size, time and inode from giving `check` a stale digest for bytes rewritten in place.

## 3. Archive and uploader hygiene

- **A person's command to withdraw named archive records.** Agents delete nothing in the archive, so records nobody needs stay there:
  - the made-up records a hand-run test sealed on 2026-12-02 (`artifacts.py list --kind release-facts`, `--session s1`);
  - a backlog like the 2,178 already-public logs that an over-wide sealing rule queued for private upload.

  Give the user one command that withdraws or tombstones named records, and refuse it from an agent's session, as `sources allow` is refused.
- **Archiving off under any test harness.** Confirm that a test run by hand, outside the runner, can no longer seal into the real archive. The promotion run says the cause is closed: prove it with a test.
- **The uploader runs whichever checkout's code started it.** `artifacts.py upload --drain --stay` ran from `in-the-loop-foundation-domain-streams`' unlanded code as a long-lived host process. Have it record its code digest, show up in `transfers.py attention` when that differs from the default checkout's, and hand over after a landing.
- **VF-101 items 4 and 5 (second half).** Route `artifacts.py canary` and `tool_time.py --fetch` through the transfer budget. Stop the uploader from keeping the environment of whoever started it.

## 4. Loop and queue behaviour

- **A client error after a finished turn.** At 00:59Z on 2026-12-03, entry 44's fourth cycle had committed (`tnpsrsps`) and written its closing summary when Codex reported "Selected model is at capacity". The loop stopped as if the turn had failed, and the watcher restarted the session, which re-read the brief. When a turn's last event is a complete assistant message and its commit stands, record the client error and end the cycle normally, for the watcher's verdict.
- **A stopping point.** Both runs of 2026-12-02 were continued for 4 cycles because the agent said "the cycle is done", not "the work is done", and its *Not built* list was never empty. Each round of reviews found more: 11, 8, 40, then 17 defects. Let a brief, or its results page, state its stopping point. Give the watcher's verdict a way to weigh new findings against the briefs waiting behind it.
- **Briefs that commission themselves.** Briefs 46 and 47 began by telling the agent to run `brief_queue.py add` on themselves; that was fixed by hand in `vqovqnpt`. Have `add` warn when a brief's body tells its agent to queue it, and say so in the brief-writing guidance.
- **Job ids from a reused request carry the old request's date.** The pin job `20261201-170000-java-pr-intake-2026-pin-c331d241` was submitted at 19:33Z on 2026-12-02. Keep the stable id, and show the submission time beside it in `pipeline.py view` and the reports.
- **Prompt texts per entry, and by kind.** Changing a queued brief's texts on 2026-12-02 took four steps: a template file, a commit, a landing, then `brief_queue.py set NAME prompt=X`. `set` doesn't check that the template exists, and setup texts can't be set per entry at all.
  - Add `set NAME first=... continue=...`, kept with the entry and checked when it is set.
  - Make the default depend on the kind of brief. Briefs that prove pull requests (lists of PR links and the briefs generated from them, and campaigns over PR lists) keep the current `aspirational` texts, with "The last few runs have gone quite well…". Product briefs get `aspirational-product`, without that sentence, because for product work it implies fewer changes may be needed.
  - Entries that already name their texts keep them.

## Acceptance

Each item gets the cheapest test that fails on today's code (unit before tool; stand-ins for stores and remotes). Tag it in `lib/tests/costs.json`. Then replay these on this machine:
- A commit from a second workspace carries the running session's trace line and re-renders no other session.
- A landing from that workspace needs no hand `adopt-logs`, and has no manifest conflict when the default checkout has committed for the same session meanwhile.
- A checkpoint refuses a zip holding a credential built at run time from pieces, never a literal.
- The withdraw command removes the `s1` records when the user runs it, and refuses an agent.
- A stale uploader hands over after a landing.
- `brief_queue.py set` stores and checks texts given inline, and a new PR-list entry and a new product brief get their kind's default.

Never run a real promotion, push or upload a real log in a test.

## No setup phase

Queue this without a setup phase. The work is in this repository's own tooling. Its tests are unit and tool tier, and its replays use what is already on this machine.
