# factory

The one command for agents in this repository. It answers questions about briefs, runs, jobs and commits, and does the everyday work.

```sh
factory                    # every command, by what it does
factory now                # what is running, what waits, and what needs somebody
factory job show ID        # one job
factory change check       # what would stop a commit
factory change commit -m "Summary line" -m "What changed, why, and how it was verified."
factory job show --help    # one command explained
```

Where the starter isn't installed yet, `python3 factory now` does the same from the top of a checkout.

## What every command keeps to

- **An answer has at most 15 lines.** `--full` prints all of them, `--json` all the data. A guide section, a finding and what a watcher waits for are never cut.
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

The older commands keep working. `factory COMMAND --help` says which ones a command answers for. Where a command still asks an older tool, everything that tool prints is kept in `~/.cache/in-the-loop/factory/`, and the answer names the file when something went wrong.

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

- **Decide nothing here.** Load the area with `areas.load("pipeline")`, ask one function of it, and turn its data into lines with a function that tests can call. A tool that only prints is asked with `areas.tool`. Add its words to `test_older_tools.py`, which checks that the tool knows them.
- **Say what kind it is.** `ASK` changes nothing and is the default. `CHANGE`, `START` and `PERSON` are the others (`run.py`).
- **Refuse in words** with `Refused("why", next="factory job list")`.
- **Load an area only inside the function,** so that `factory --help` stays quick.
