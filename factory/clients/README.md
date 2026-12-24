# OpenCode and Pi offline trials

Only Claude Code, Codex and Antigravity are available for queue dispatch. The
OpenCode and Pi modules check evidence for the offline trial. They have no live
billing profiles and cannot replace a missing client in an existing binding.

## What survives a restart

[continuity.py](continuity.py) keeps one private file per loop UUID, outside
the legacy thread lookup. The loop UUID also names the root trace. Creation
is explicit and holds the same exclusive lock as resume. A delivery records
its attempt, operation and exact UTF-8 prompt digest before sending anything.
A crash during creation or delivery leaves a reason to stop. Only a verified
completion advances the checkpoint. Replaying evidence never sends a prompt.

- [OpenCode](opencode_client.py) checks the project, creation time, location
  and replayed log prefix. The execution boundary alone names a whole session.
  Match the inbox ID, prompt, delivery, steps, tools and final reply to one
  execution. A second delivery in the interval makes attribution ambiguous.
  The tool event reports success even for a shell that failed or went to the
  background, so read its status and exit code. A step that hit the output
  limit goes on in the next step. Refuse it, because the last step has only
  the tail of the reply.
- [Pi](pi_client.py) checks a complete version 3 session file before launch.
  It checks the file against RPC entries and walks the active leaf back to
  the root. An unchanged append cursor can hide a branch change. Refuse a
  changed path, unexplained append or changed ancestor. Only new entries
  can answer an attempt. The first of them is Pi's own system message, ahead
  of the prompt. A retry can follow `agent_end`, so wait for settlement.

Run `python3 llm-dlc/tools/test_client_continuity.py` to replay synthetic
records without either executable. The checks deliberately cover one prompt
at a time with at most one shell call. They assume a private store and an
exclusive worker. Interactive sessions, children and concurrent writers need
separate attribution before dispatch can open.
