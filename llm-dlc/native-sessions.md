# Record an interactive terminal session

Use this from a trusted checkout that contains the launcher and project hook files.
Choose an absolute path to a trusted ITL executable. The launcher opens the
client's usual terminal interface. Resume arguments belong to the client.

```bash
itl="$PWD/core/engine/target/release/itl"
python3 -IB llm-dlc/tools/native_session.py run --itl "$itl" codex
```

To run the clients by their ordinary names, opt in from an interactive Bash
prompt in this repository. Pick one client after sourcing the file.

```bash
source llm-dlc/tools/native-session.sh "$itl"
claude
```

The [shell functions](tools/native-session.sh) wrap `claude`, `codex` and `agy`
in this worktree. They preserve the arguments, including `claude --resume ID`,
`codex resume ID` and `agy --conversation ID`. In other repositories they
invoke the programs directly. Run `itl_native_off` to remove the functions.
No shell profile, tmux setting, provider history, trust record or sandbox
setting changes. The script refuses to replace an existing function or alias.

Each launch starts a new ITL session by default. To group related launches,
give the Python launcher `--session ITL_SESSION` before the client name.
This is independent of which conversation the provider resumes. Every launch
receives its own invocation ID. The launcher uses a guarded start. A refused
start prevents dispatch. After dispatch, a missing receipt never triggers a
second launch. The client keeps its standard terminal descriptors and exit code.

## What each provider can report

The three project configurations add separate, conditional commands. They
leave the existing safety and trace commands in place. A shell checks the
opt-in, launch ID and worktree before running the Python reader. Inactive
hooks may still incur the client's shell startup cost. Review new hooks
through normal project trust controls. For Codex, use `/hooks` to review the
specific definitions. Never bypass trust to recover missing observations.

| Provider | Observations if delivered |
|---|---|
| [Codex](https://developers.openai.com/codex/hooks/) | Session lifecycle, prompt, tool start and finish, model requests and reported status, compaction, subagent boundaries, stop and interruption |
| [Claude Code](https://code.claude.com/docs/en/hooks) | Session lifecycle, prompt, tool start, finish and failure, compaction, subagent boundaries, stop, stop failure and interruption |
| [Antigravity](https://antigravity.google/docs/hooks/) | Session start, tool start and finish, model invocations and stop |

A process can span multiple turns. A model request, prompt and tool call
each have different lifetimes. The [adapter](tools/native_events.py) scopes
opaque handles to the invocation, provider and observed session. A tool finish
can lack an outcome. An open start can still complete later. Two conflicting
finishes remain visible and cannot establish a result. A missing turn ID
leaves the tool at session scope. A requested resume alone proves no binding.
A model request can be retried during a turn. When no stable request ID is
available, report individual hook deliveries without pairing them.

**These events cannot establish whether a command passed.** Most finished Claude Code
calls read `unknown` (632 of 639 on 2026-12-22) and name no turn. For agy, the
launcher records `completed` when the error field is an empty string, even if the
result reports a nonzero exit. A nonempty error gives `failed`.
[`itl agents`](../core/engine/cli/README.md#record-the-agents-in-a-project) reads
Claude Code's prompt ID and checks agy's reported exit status. Keep the launcher
hooks in place until the migration is complete.

The [hook](tools/native_session.py) accepts up to 2 MiB of input per delivery.
It keeps only allowlisted fields. Prompts, response text, terminal output,
raw IDs, commands, arguments, paths, compact summaries and exception text
stay out of its event data. The recorder never reads provider transcripts.
Hooks return no permission decision, command replacement or additional model
context. A missing hook, malformed payload, refused write or timeout can leave
a gap. A complete pair of observations describes the client's report, with
no guarantee of coverage for tools that never emitted hooks.

## Inspect the result

```sh
python3 -IB llm-dlc/tools/native_session.py show --itl "$itl"
python3 -IB llm-dlc/tools/native_session.py show --itl "$itl" --invocation "$invocation"
```

The launcher prints session and invocation IDs at exit. Use `--invocation` to
scope the read to one launch, including when an unrelated hook observation
in the same journal is malformed. `show` accepts
`--offline DIRECTORY`, `--at HEAD` and `--json`. Redirect private JSON to an
owner-only file outside the checkout. If the launcher reports process coverage
only, check hook trust, installation and availability. The standard ITL process
outcome still describes the client process. Native metadata has its own
projection. It cannot manufacture a managed context selection or a brief leg.

[Follow tags](evidence-coverage.md#follow-live-activity) from a second terminal
for continuous triage. An unscoped [coverage report](evidence-coverage.md) also
shows native sessions. A brief-scoped report keeps unrelated interactive
sessions out of its totals. Keep whole-worktree snapshots and tags private.

## Use an explicit command context when needed

Ordinary plan and job commands can inherit the launch reference. A prompt hook
cannot modify the environment of the already-running terminal client. When a
specific action needs a tool or turn link, have the client run the following
literal prefix at the worktree root. Choose a fresh label per command, using
8 to 64 letters, digits, underscores or dashes.

```sh
python3 -IB llm-dlc/tools/native_session.py command trial-0001 -- python3 llm-dlc/tools/project_plan.py check URL
```

Replace `URL` with the pull request URL. The pre-tool hook recognizes
the literal prefix at the start of a command. It stores an opaque token with
the observed tool start. The command wrapper checks for one matching open
tool and claims the token once under the exact ITL launch before passing the
tool reference to the child. The reader requires the marker, claim, invocation
and tool reference to agree. A second marker for the same label before
the claim, or a claim after tool completion, prevents attribution. Later
label reuse cannot invalidate an earlier claim. An observed prompt ID permits
turn attribution. There is no fallback based on timestamps or the latest
active turn. When those checks fail, the primary command still runs once
without the disputed reference. A command unable to write the journal may
leave no application observations.

The launcher opts cooperating commands into [submission attempts](evidence-coverage.md#observe-submission-attempts-before-publication)
and [plan and test observations](evidence-coverage.md#count-plan-operations-and-test-runs).
These events can cite a claimed command in the same way as a job submission.
Use `--roster DIRECTORY` before the client name to request a separate,
private pre-publication receipt. Use an existing dedicated 0700 directory.
Both mechanisms use the client's existing access. Neither grants the client
new permissions.
