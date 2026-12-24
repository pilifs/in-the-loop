# OpenCode and Pi offline trials

Only Claude Code, Codex and Antigravity are available for queue dispatch. The
OpenCode and Pi modules check evidence for the offline trial. They have no live
billing profiles and cannot replace a missing client in an existing binding.

## What survives a restart

[continuity.py](continuity.py) keeps one private file per loop UUID, outside
the legacy thread lookup. The loop UUID also names the root trace. Creation
is explicit and holds the same exclusive lock as resume. A delivery records
its attempt, operation and exact UTF-8 prompt digest before sending anything.
The adapter syncs both the file and its directory before dispatch. A crash
during creation or delivery leaves a reason to stop. Only a verified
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

## Run the two-cycle trial

From the checkout root on Linux with `bwrap`, Git and Python 3.12 or newer, run

```sh
python3 -I factory/harness_trial.py opencode
python3 -I factory/harness_trial.py pi
```

The default commands launch [scripted clients](harness_standin.py). Each gets
a fresh home, an empty environment apart from fixture settings, two linked Git
worktrees, a private store and only loopback networking. The trial refuses to
run without isolation. A [local model](../harness_fixture.py) serves exactly
four responses. The second prompt must reach it with the summary returned by
the compaction request. A missing acknowledgement never causes another send.
Direct launches use Bubblewrap. The prepared jobs already run in the runner's
isolated filesystem and network namespaces. The trial checks the mounts and
interfaces there and starts its processes with a fresh home and environment.

1. The first prompt asks for one shell command. The adapter withholds the
   acknowledgement and verifies delivery from native evidence. The command
   waits for the adapter to write the active checkpoint and verifies its own
   native identifiers against that handoff.
2. While the tool is open, the command submits a build job to a disposable
   copy of the jobs pipeline. It passes the checked trace UUID with
   `--session` and simulates the run scope. It commits the job and a receipt
   with Git plumbing. The trial reads the committed blobs back, checks the
   job digest and submitting turn, and verifies that the final history still
   contains the captured prefix.
3. The trial stops the first client after saving terminal evidence and
   deliberately leaves the attempt pending. [Offline recovery](trial_transport.py)
   takes the lock again, checks the exact attempt, replays the evidence and
   verifies the cut before advancing the binding. An earlier crash without a
   terminal observation stays unresolved. Automatic Pi compaction or extra
   OpenCode synthetic input during this controlled prompt also stops the trial.
4. A new process opens the original session, compacts it, then resumes.
   Attempts with the wrong worktree, profile or build, a competing lock, and
   missing or conflicting native evidence must fail for the expected reason
   before a new intent or provider request. The namespace and Git history
   are disposable. The JSON report keeps the links and hashes for that trial.

| Protocol under test | Scripted result | Stock test |
|---|---|---|
| OpenCode foreground HTTP and durable SSE | [Report](../../verification/experiments/harness-continuity/opencode-standin.json) including a moved and a missing session | [OpenCode 2.6.7 job](../../verification/jobs/2026/12/24/20261224-185456-harness-continuity-opencode-214467a3.json) |
| Pi JSONL RPC and version 3 file | [Report](../../verification/experiments/harness-continuity/pi-standin.json) including a changed leaf in the original file | [Pi 1.11.0 job](../../verification/jobs/2026/12/24/20261224-185456-harness-continuity-pi-4a0728d5.json) |

The [stock batch](../../verification/experiments/harness-continuity/manifest.json)
asks readiness for the Linux x64 archives by their published
[OpenCode](https://github.com/anomalyco/opencode/releases/expanded_assets/v2.6.7)
and [Pi](https://github.com/earendil-works/pi/releases/expanded_assets/v1.11.0)
SHA-256 digests. The resolver alone may fetch missing archives. The test uses
`--archive FILE` in the same isolated trial and checks the digest and executable
version before launch. The two jobs can pass or fail independently. Check the
job result for the actual build and tested refusals. A scripted run supplies
no stock qualification.

These trials exercise explicit attribution and a disposable writer. Production
shell discovery, trace publication, live billing checks, interactive recording
and standalone stream import remain separate work. The scripted clients can
simulate an OpenCode move and a Pi leaf change. The stock trials do not
currently induce those two transitions. Keep both clients outside dispatch
until continuity and the remaining role and billing checks are qualified.
