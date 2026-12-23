# factory

The one command for agents in this repository. It answers questions about briefs, runs, jobs and commits, and lists what can be done.

```sh
factory                    # every command, by what it does
factory now                # what is running, what waits, and what needs somebody
factory job show ID        # one job
factory job show --help    # one command explained
```

Where the starter isn't installed yet, `python3 factory now` does the same from the top of a checkout.

`factory now --json` includes the queue, runs, open jobs, runner, drain, source requests and latest change.
A stopped run that also appears in the queue asks for help once in the text answer.
Use `python3 llm-dlc/tools/sync.py writer upcoming` for the integration service's private forecast and its freshness.

`factory change show REVISION` reads the same Git history as the writer. For a commit on the writer line,
an unreadable or missing follow-up ledger returns 3. Only a successful lookup can report no follow-up work.

## What every command keeps to

- **An answer has at most 15 lines.** `--full` prints all of them, `--json` all the data. A guide section or a finding is never cut.
- **It names the next useful command** where there is one.
- **The exit code always means the same:**

| Code | Meaning |
|---:|---|
| 0 | Answered, or done |
| 1 | The answer is no, or it failed |
| 2 | The command doesn't know these words |
| 3 | Not now: something else has to happen first |
| 4 | Only a person may do this |

- **What only a person may do is listed, with the line to type, and never run from here.** The tools behind those lines check for a person themselves.
- **Each call leaves one line on this machine,** in `~/.local/state/in-the-loop/factory/`: the command, which client asked, how long it took, how it ended and how long the answer was. No argument and no answer is kept.

The older commands keep working. `factory COMMAND --help` says which ones a command answers for.

## Install the starter

A person does this once for each machine:

```sh
sh factory/install.sh
```

It puts a small script into `~/.local/bin`. The script runs the code of the checkout you stand in, so every workspace uses its own version. It refuses folders that belong to another repository.

## Add a command

A command is a function in `commands/`. Its name, its first line of text and its parameters are the help.

```python
@command("job show", replaces=["pipeline.py status ID"])
def show(job, *more):
    """State, reason and result of a job. With several, a line for each."""
```

- **Decide nothing here.** Load the area with `areas.load("pipeline")`, ask one function of it, and turn its data into lines with a function that tests can call.
- **Say what kind it is.** `ASK` changes nothing and is the default. `CHANGE`, `START` and `PERSON` are the others (`run.py`).
- **Refuse in words** with `Refused("why", next="factory job list")`.
- **Load an area only inside the function,** so that `factory --help` stays quick.
