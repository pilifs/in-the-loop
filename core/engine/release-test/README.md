# Pre-alpha release test

> **Run it when it bears on your work:** you changed the install page, the build, `itl init` or its guide, or a pre-alpha release is next. It isn't a general smoke test, so skip it for anything else.
>
> **Only the project owner authorizes changes to it**, small ones included. What it covers follows the release strategy. If you think something is missing, tell the owner and leave the test as it is.

It answers one question before friends try a new version: can an agent that has never seen `itl` set it up on a clean machine?

```sh
python3 engine/release-test/release_test.py            # what GitHub's develop serves now
python3 engine/release-test/release_test.py REVISION   # a local commit, before it is published
```

It needs Docker, the network and a signed-in `claude`. It takes two to three minutes, so allow five, and starts three short Sonnet sessions, about $0.30 together. Run it directly, not as a queued job. It mostly waits.

## What it does

1. It starts clean Ubuntu 24.04 machines with Git, curl and a C compiler, but no Rust or Python.
2. It runs the commands of [the install page](../install.md) word for word. If that fails, it stops there.
3. It gives three fresh agents a request, each on its own machine, in a [project with unfinished work](projects.sh).

   | Project | The agent starts with |
   |---|---|
   | One project on `main` | Only the link to the install page. It has to ask before it installs Rust. Sam says yes, and it does the rest |
   | A monorepo on a feature branch | `itl` installed |
   | A project worked on with jj | `itl` installed |

4. It looks at each project itself. `itl` must call it ready. The setup, all of it and nothing else, must be committed. The branch, the unfinished work and `project.toml` must be as they were.

An agent has one command, which leads to its machine. It doesn't see your settings, your instructions or this repository.

## Read the result

The last line names the report, in `~/.cache/in-the-loop/release-test/`. A failed check shows what was found instead. Agents don't always do the same, so repeat the test if only one of them fails.

The report also has what each agent found unclear, in its own words. These remarks never fail the test. The ones that several agents share are worth fixing.

## Not covered

Other CPU architectures, Linux versions and Git versions, macOS, and agents other than Claude.

[`test_release_test.py`](test_release_test.py) checks the logic of this test without Docker, a network or an agent.
