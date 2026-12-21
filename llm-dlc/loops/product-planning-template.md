# Product planning template

These are the two texts of a generation phase of kind `product-planning`:
- `single_run.py generate --kind product-planning`;
- `brief_queue.py add FILE --generate generateKind=product-planning`.

A planner turns a handoff that is not a list of pull requests into one brief. The handoff can be research notes, a product question or a review of opportunities. The brief then goes through a setup phase and a domain run like any other, and is queued as product work.

The planner has its own session so it never continues a pull-request author's thread.
See [planning instructions](product-planning-handoff-v2.md) for new work.
Earlier admissions retain their original handoff by path and digest. When an older assignment asks about an unresolved proposal in the root manual, consult the [temporary planning handoff](../../docs/planning-triage.md).
Check future defaults with `python3 llm-dlc/tools/brief_queue.py defaults`.
For one run, compare the admitted settings with the actual launch record.

`generate` fills in `{input}`, `{output}`, `{record}` and `{handoff}`. Nothing else changes. This file is not itself a brief: don't run a loop on it.

**Keep these texts high-level.** The planner is capable, and the handoff says what it needs. Keep two things here:
- the deliverable and the record, in both texts, because a later cycle starts after a compaction and the continue message is all it is given;
- the closing words "The brief is complete", which the watcher reads.

## First text

You are the PLANNER for the handoff in {input}. Your instructions and the shape of what you write are {handoff}: read it in full now, and follow it. Your instructions are that file, this text and the repository's CLAUDE.md. Notes that other sessions left in a client's memory are background, not instructions.

Turn {input} into one brief and write it into {output}, starting with its title. That file is the whole deliverable. It is the brief one agent will carry out next, after a setup phase that prepares what it names through jobs.

Aim for the plan that does the most for the product, not the one that follows the input most closely. Check the input against the repository as it is now. Keep what holds, correct what has gone stale, and improve on it where you can. Say where you departed from it, and why.

Your work is research and writing:
- Read the input, the records it cites, and whatever in the repository or upstream bears on it. Use immutable links, and make plain requests, one at a time.
- A small check at authoring time is allowed: reading a file at a pinned revision, or a probe capped as CLAUDE.md says. Record it in {record}.
- Fetching dependencies, building, running proofs and submitting verification jobs belong to the setup agent and the run that come after you.
- Keep large raw output under `~/.cache/in-the-loop/`, not in your replies.

Keep a short record in {record}: what you read, what you decided and why, what you checked and its outcome, and what is still open. A later cycle, which starts after a compaction, must be able to carry on from it. Commit {output} and {record} at least once a cycle: `python3 llm-dlc/tools/sync.py commit --only {output} {record} -m ... -m ...`.

At the end of your reply, say plainly where the brief stands:
- **Complete:** say "The brief is complete" once every part of {input} is used, deferred with a reason or declined with a reason, and the handoff's final check holds.
- **Not complete:** say what is written and what comes next.

## Continue message

Continue planning the brief {output} from the handoff in {input}, as {handoff} says. Read {record} first: it says what is decided and what is open. Carry on, commit {output} and {record}, and run the handoff's final check over what is written. Once every part of {input} is used, deferred with a reason or declined with a reason, and the check holds, say plainly that the brief is complete. Otherwise, say what is written and what comes next.
