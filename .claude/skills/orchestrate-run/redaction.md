# Redaction decisions, when the user delegated them

A page of the [`orchestrate-run`](SKILL.md) skill: read it in full before you decide a finding yourself, and again
after a compaction.

By default every redaction decision is the user's, and since redaction policy 10 (2026-12-04) none of the routine
ones holds anything up. A value of a review kind (an address, another user's home directory, a header, a long
token) is a marker in the log, `[REDACTED:kind#id]`, unless a person approved it. `check` says how many stand
redacted in a note: there is no warning to relay, and nothing for the run's agent to propose. A landing, a
checkpoint and a promotion go ahead with the markers in place. Proposing one (`sync.py allow propose ID --reason
"why"`, with the id in the marker) is for a log's readability, when someone can say what the value is; an approval
keeps the value in logs made afterwards and puts it back in a log that is not uploaded yet. What still needs a
person before a push is an `ERROR`: something the redactor removes that is in a file. `python3
llm-dlc/tools/sync.py delegate status` says whether they delegated the routine decisions to you for this run. Don't set that up yourself and don't
press for it. When they want it, run `python3 llm-dlc/tools/sync.py delegate request --run NAME` and give them the
code it prints; they grant it from their own terminal (`sync.py delegate on CODE`). The grant is this session's
alone: an agent you start has none, and it ends with this session or at `sync.py delegate off`.

A review or allow-list reason may name this machine’s home directory as written. Published session logs automatically show that path as `~`.

While it is on, for what `sync.py review` lists (masked; `review show ID` shows where). A redacted value needs
nothing from you: decide one only where it helps a reader.

| What it is | What you do |
|---|---|
| A redacted value whose origin the tool can check: it is in a file `main` publishes, a committed fixture, a digest or object of this repository, a log's own name | Leave it, or put it back: propose it, then `sync.py delegate approve ID... --evidence KIND:DETAIL --reason "why"`. Name each id; the command checks the evidence, records the decision and commits it. A `long-token` with no such origin is not approved: its shape establishes nothing |
| An ambiguous value that can go without changing what the log says | `sync.py delegate mask ID... --reason "why"`: later logs omit it, and logs not yet uploaded that hold it are withheld. Or `sync.py delegate withhold SESSION SHA256 --reason "why"` for one log |
| A credible live credential, personal data, something already published, or anything that would make more public | Contain what you can (withhold what is not uploaded), then one `sync.py review escalate ID... --reason "what remains to decide" --contained "what was done"`, and tell the user. Go on with the checkpoints and work it does not touch |

Never print a value, and never work round a refusal: a refused approval is proposed and left for the user. What
the redactor removes (`ERROR` findings), a published log and `review accept` stay theirs whatever is delegated.
