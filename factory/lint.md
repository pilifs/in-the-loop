# Development tools and source lint

From the repository root, start with the tools for your task. Lint is an explicit development check.
Existing commit, test and admission checks continue independently.

```sh
python3 factory tools lint
python3 factory lint --changed --dry-run
python3 factory lint factory/commands/lint.py toolchains.toml
python3 factory lint --from REV --only python --json
python3 factory lint --only toml
```

## One manifest for the checkout

[toolchains.toml](../toolchains.toml) lists direct external tools, groups them by use and identifies the
native dependency files. Run `python3 factory tools --full` for the whole inventory, or give a group such
as `engine`, `jvmcontract`, `examples`, `lean`, `clients` or `lint`. Use `--json` to see the group names,
probes, requirements and dependency files. The full inventory includes optional tasks. A missing solver
outside the requested group does not require installing it to run lint.

- `present` means the executable or shared library exists. `ok` means a version probe or Python distribution
  lookup succeeded and any version constraint passed. The client group only checks presence. No agent
  launch, login, hook or live request is part of these checks.
- `missing`, `unavailable` or `wrong-version` leave the group incomplete (exit 3).
  The Python version is the interpreter running Factory. Cargo subcommands use the active toolchain.
  The shared Rust minimum covers the engine workspace. For an independent verifier build see its
  [own minimum](../lib/Cargo.toml).
- Add a named entry to `[tools]` and list it in the groups that use it. Use one of `minimum`, `major`
  or `exact` for numeric versions. A bare entry checks PATH. New version probes need a reviewed
  command in [the reader](../lib/tools/toolchains.py). Keep commands and shell snippets out of the manifest.
  `[dependencies]` lists the files that own package versions and transitive resolution for that group.
  Keep Cargo, npm, Gradle and Lean inputs in their native formats.
- The manifest describes checkout development. A job still declares its own runner requirements.
  The [example setup guide](../examples/setup/README.md), pinned case inputs and
  [machine assessment](../llm-dlc/tools/doctor.py) cover project-specific provisioning, isolation and capacity.

## Install Ruff

Factory uses the pinned version on PATH or its own copy in the user's data directory, preferring the
latter. The Linux x86-64 wheel URL and SHA-256 come from [PyPI release metadata](https://pypi.org/pypi/ruff/0.14.10/json).
The [readiness operation](../verification/readiness/87847acf9b7015acfa2e7db6d90fb1a8453b2e0e3fda5dd8cf3b615fe5eef56d.json)
asks the queue to prepare those bytes. After the bundle is available, run

```sh
python3 factory tools install ruff
python3 factory tools lint
```

A prepared wheel elsewhere works with `python3 factory tools install ruff --wheel FILE`. The installer
checks the archive digest, extracts only the Ruff executable, checks its reported version and atomically
installs it under `$XDG_DATA_HOME/in-the-loop/toolchains/<digest>/` (default `~/.local/share`).
It leaves PATH, Python packages and system tools unchanged. Installation and lint never fetch a wheel.
For an update, use a new pin and [readiness request](../jobs/README.md#setup-a-running-case-asks-for).
Keep old operations unchanged. For Clippy the active Rust installation must supply `cargo clippy`.
TOML validation uses Python 3.11 or later with `tomllib`.

## Choose a scope

`python3 factory lint` selects tracked Python and TOML files and the two primary Cargo workspaces.
Use `--only python`, `--only toml` or `--only rust` to restrict it. `--dry-run` lists selected targets
without executing linters. Large Rust builds belong in the [job queue](../jobs/README.md).
Clippy can run Cargo build scripts. Use a trusted checkout.

Give one or more repository-relative files or folders for a focused check. Folders select tracked
descendants. An explicit regular file also works in a source export. `--changed` uses the same jj diff
as the test runner, including both sides of moves and each merge parent. `--from REV` selects the series
through the current working copy. In a plain Git checkout the diff compares tracked working files with
HEAD or the selected commit. Lint reads the current files on disk. The report does not certify a revision.

| Check | What it covers |
| --- | --- |
| Ruff | `.py` and `.pyi` files with the [repository settings](../ruff.toml). Check imports, names, local style, mutable defaults and closures over loop variables. A changed `ruff.toml` selects all tracked Python files. No rewrites or cache writes. |
| TOML | UTF-8, syntax and duplicate keys. Also validate the root toolchain manifest and referenced paths. Application-specific checks still own the other schemas. |
| Clippy | A Rust source, Cargo manifest, lock or Clippy configuration in `engine/` or `lib/` selects that workspace. Check all targets with default features, locked and offline, omitting dependency lint. Cargo can write build outputs. A deleted Rust source still selects its workspace. |

Tracked links, deleted files, standalone Rust experiments and `lib/benchmark/` Rust snapshots appear in
`skipped` where relevant. Session traces, decision logs, archived jobs and results and the private brief
inbox stay outside source discovery. These checks do not establish whole-program reachability.

The standalone Clippy invocation passes `--cap-lints=warn` to collect findings across targets even
when a lint normally stops compilation. Factory still exits 1 for findings. Ordinary Cargo builds and tests
keep their own lint levels. A compilation error or missing Cargo completion leaves this inventory incomplete.

Ruff targets Python 3.11 by default. The pipeline and case task already use Python 3.12 f-strings.
Factory uses literal parameter annotations on `@command` functions as CLI labels. For the command
modules and the command-table test, Factory omits Ruff's F821 and F722 diagnostics inside those labels
and reports their count under `commandLabels`. Undefined names in defaults and bodies still count.

## Read the result

A summary gives checked and selected counts per language. `--full` adds all diagnostic lines. `--json`
returns `factory-lint/v1` with selected targets, checked counts, findings, skipped paths and tool problems.
A working check still reports its findings when another cannot run.

| Exit | Meaning |
| --- | --- |
| 0 | Clean, empty selection or preview. Check `state` to distinguish them. |
| 1 | Completed with findings. Existing debt remains visible. |
| 2 | Invalid request, such as a nonexistent explicit file or mixed scopes. |
| 3 | Incomplete selection or tool run. Resolve missing tools, compiler errors, unavailable offline inputs or incomplete output first. |

Use [the replay cases](../replays/source-lint/) to check diagnostic interpretation without executing tools.
The [development tests](../lib/tools/test_source_lint.py) also exercise a disposable installation and a
Git checkout. A stand-in checks invocation and digest handling. Real tool results require their own runs.
