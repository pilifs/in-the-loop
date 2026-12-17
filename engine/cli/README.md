# Start with one question

Which session contributed to this commit? What changed between two attempts?
`itl` is a Linux foreground command. Try it in an existing Git worktree, including one with staged or uncommitted edits.

## Install one binary

From this checkout with Rust 1.89+ and Git supporting `--no-lazy-fetch`, run

```sh
cargo install --locked --path engine/cli
```

With the locked dependencies already cached, add `--offline`.
Cargo builds the CLI with the journal, standard observations, local storage, Git, jj, command harness and swarm example.
The build uses Cargo's usual cache and installation location. It requires no verifier, Python interpreter, provider SDK or factory.
For a smaller binary, add `--no-default-features` to omit jj and swarm support.

There is no project initialization step. No hook, service, telemetry, network request, Git or agent configuration change is needed.
The child you explicitly launch keeps its ordinary permissions, environment, repository access and network behavior.

## Compare two attempts

Start in the project you want to inspect.

```sh
itl log
itl run -- codex
itl replay
```

The first command reads up to ten recent commits and shows any linked sessions. An unobserved commit has no session evidence.
The second invokes your actual program. Substitute any foreground command. Each run prints a session, invocation and agent ID on standard error.
Use `itl run --session ID -- codex` for another invocation of that client in the same local session.
Use `--agent ID` instead to start a new session for a known participant.
These IDs label your local observations. They don't resume the provider's internal conversation.

To see whether two attempts started with the same instructions, explicitly select a file before each attempt.
For a demo without a model, use an existing file and any two local commands.

```sh
itl run --instructions AGENTS.md -- true
itl run --instructions AGENTS.md -- false
itl compare
```

The second command deliberately exits 1. Repeat after a normal edit to the file to see the fingerprint change.
`compare` checks the latest two starts in journal order, or give two invocation IDs as `itl compare FROM TO`.
It reports changes to the selected bytes, initial HEAD, recognized client and exit outcome.
Different fingerprints are a reason to inspect the instructions. A matching fingerprint leaves open which context was loaded, what the model understood and why behavior changed.
The comparison has no transcript, model configuration or other dirty file contents.

## Connect a session to work

After reviewing the changes, supply the session ID printed by the harness.

```sh
itl link SESSION HEAD
itl why HEAD
itl log
itl withdraw ASSERTION
```

Use a full commit ID, `HEAD~N`, `HEAD^N` or a saved colocated revision like `jj:@-`.
The operator assertion covers the session. The report includes later invocations in it as context.
Repeat the same link safely or add other sessions. Withdrawal by assertion ID keeps the original evidence.
A concurrent commit, the state of HEAD and a successful command alone never establish a contribution.
History retains the original full object ID after a rebase.

## Replay, privacy and removal

`itl replay` rebuilds the view from verified local frames. It runs no commands.
`itl path` prints the private directory for this worktree.
`itl replay DIRECTORY` works outside a repository, including on a private copy retaining the original directory name and permissions.
Copy the entire directory with no active writers.
The [local store](../local/README.md) describes what a head check covers and how interrupted recordings behave.

By default the journal stores IDs, commit ancestry, client category, start time, exit or signal status, gaps and explicit associations.
The harness passes arguments and standard streams through. It stores no command text, arguments, environment, paths, file contents, prompts or transcripts.
The optional file fingerprint is a plain SHA-256. Someone with candidate files can test for a match. Use it only for shareable instructions.
A missing or unreadable selected file, symlink, non-regular file or file over 1 MiB leaves a gap.
A recorder outage prints a warning and lets the child proceed. A missing completion stays unknown.
The [adapter contract](../adapters/README.md) describes supported Git versions, jj registration and signal delivery.

Remove the installed command with `cargo uninstall itl` or remove a separately copied binary.
Project state and private history remain in place. Use `itl path` before uninstalling if you want to keep a separate copy.

## Scale the same execution model

```sh
itl swarm
itl swarm 10000 32
```

This runs a [local simulation](../swarm/README.md) on a single thread without launching any agents.
It replays interleaved worker responses, including missing acknowledgements, duplicate replies and retries, and checks recovery for each logical partition.
It uses just the public execution API. The [workspace guide](../guide.md) shows how to change a rule or supply your own application.

Run the [adoption tests](tests/adoption.rs) with `cargo test --manifest-path engine/Cargo.toml -p itl --locked`.
They create their own Git project, inspect file bytes and modes, check the existing hook after removal, and use a stand-in executable.
