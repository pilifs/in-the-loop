# Record work with itl

`itl` records commands in a private history on this machine. Use it when a result is worth finding again: the checks behind a change, an experiment, another agent's run. It is optional, and no build or test needs it.

| To | Run |
|---|---|
| Record a command | `itl run --label "unit tests" -- COMMAND` |
| Add a command to the same session | `itl run --session SESSION --label "types" -- COMMAND` |
| See recent sessions and how they ended | `itl sessions` |
| Open one session or command | `itl show ID`, or `itl show` for the latest session |
| Link a command to the commit it supports | `itl link --invocation INVOCATION HEAD` |
| See what supports a commit | `itl why HEAD` |
| Take back a link | `itl withdraw ASSERTION` |

Each recorded command is an *invocation*. A *session* groups the ones that belong together. `run` prints both IDs first, and an agent ID you can ignore. The command then behaves as usual and keeps its exit status. Recording adds less than a tenth of a second.

`link` and `why` print the *assertion* ID of each link. A link you take back stays listed as withdrawn.

- **Link once the commit is final.** Rewriting a commit gives it a new ID, and the link stays with the old one. With jj, `HEAD` is `@-`.
- **A check runs on the files as they are.** If the checkout also held other unfinished edits, say so in the label.
- **Look where it ran.** Each checkout has its own history.
- **Describe the result precisely.** Exit 0 says the command succeeded. Its label and starting commit cannot tell you which files it tested.

## Make the first link

Run the project's required checks. A check before committing can support the change.
If it covered something else, leave it unlinked. For a small setup check, use the
`git grep` example from `itl init` after committing. Check the file you edited at
`HEAD`. Exit 0 for that command means the committed file mentions `.itl/README.md`.
It says nothing about whether the settings work.

Link only a run that helped with the commit. Use the invocation ID printed by
`itl run` and check that `HEAD` still names the intended commit. A whole-session
link also covers later runs in that session without singling any of them out.

`Ready.` means setup is complete. Tell your teammate what you set up, what the
command checked and which commit you linked. Include any unfinished edits that
could have affected the result. Advancing `HEAD` leaves the link on its original commit.

## Record the agents that work here

After `itl agents on`, Claude Code, Codex and agy are recorded in this repository when they start as usual. This adds a hook to the user's own settings of each of them, so ask the user first. Codex then asks the user to approve it. `itl agents` shows what arrives from each, and `itl agents off` undoes it.

`itl sessions` then has one line per conversation. `itl show --tools` lists its turns and tool calls. A call `without a result` can have failed, because Codex does not say how a shell command ended.

What the agent runs with `itl run` joins its session by itself, and an event that a script appends keeps a note of it. `itl agents session` prints that session.

## Record one agent run

For a run without a conversation, `--tools` also records which tools the agent used and whether each one succeeded. The agent's output still appears as usual.

```sh
itl run --tools claude --label "review" -- claude -p "PROMPT" --output-format stream-json --verbose
itl run --tools codex --label "review" -- codex exec --json "PROMPT"
itl run --tools agy --label "review" -- agy -p "PROMPT" --output-format stream-json
itl show --tools
```

## Record a result from a script

```sh
echo '[{"source": "benchmarks/startup", "key": "run-1", "kind": "StartupMeasured", "version": 1, "inputs": ["INVOCATION"], "data": {"milliseconds": 12}}]' | itl events append
itl events --from INVOCATION
```

`inputs` lists the IDs of the commands or earlier events this result came from. Use `[]` if there are none. `events --from` finds the result again from any of them.

`source` and `key` together name one occurrence. Sending the same event again adds nothing. Other content under the same name is refused with exit status 5.

## What it keeps

It keeps the start time, the exit status, commit IDs, the label, and whether the program was Claude, Codex or something else. It doesn't keep the command line, output, environment or file contents. Of an agent's session it also keeps the times of its turns and tool calls, and the kind and result of each call, but no prompt, answer, command or file name. Labels and event data are stored word for word, so keep secrets and private details out of them.

The history is in `~/.local/state/itl`, outside the project. Never commit, upload or publish it or a copy of it.

## If it doesn't record

- **`itl: command not found`**: run your command without `itl`, or [install it](https://github.com/pilifs/in-the-loop/blob/develop/engine/install.md).
- **`capture gap (…), continuing without recording`**: your command ran but left no record. If it may not write to `~/.local/state/itl`, a sandbox is in the way. Ask the user to allow that folder. `itl agents --help` has the setting for Codex. Don't move the history.
- **`skipped launch`**: your command did not run. With `--tools`, a command only starts if it can be recorded.
- **`no readable Git worktree`**: you are outside the project.

For everything else, run `itl help`, or `itl COMMAND --help` for one command.
