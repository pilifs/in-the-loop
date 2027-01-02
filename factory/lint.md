# Development tools and source lint

From the repository root, start with the tools for your task. `python3 factory change check` runs Ruff on the changed Python files and Clippy on the workspace of a changed Rust source. A finding stops it, and so does a missing tool. With `--only python` it leaves Clippy out, like the Rust tests.
Other lint is an explicit development check. Commit and admission checks continue independently.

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

Use `python3 factory tools show rustc` to see the selected path, local version, development pin,
installer, package and groups that use it. For the full machine-readable inventory use
`python3 factory tools --json` (schema `factory-tools/v2`). A group checks only its tools.
Each row includes the manifest requirement and the observation. Non-matches appear first.

| State | Meaning |
| --- | --- |
| `ok` | The observed version or artifact matches the pin. |
| `drift` | The version differs within the stated compatibility bounds, or artifact bytes differ. |
| `wrong-version` | The installed version violates a declared minimum or major version. |
| `missing` | Factory could not locate the required command, package or artifact. |
| `unavailable` | Factory could not establish its identity, for example after a failed version probe. |

All selected tools must match for exit 0. A mismatch or incomplete observation exits 3.
An invalid manifest or request exits 2. A mismatch leaves the installation unchanged.
A one-tool lookup does not establish that the whole group works.

## How the development baseline works

The first `itl-toolchains/v2` pins reflect this checkout's Linux x86-64 development environment on
31 December 2026 and existing project pins. `exact` includes version suffixes. An optional
`minimum` or `major` describes compatibility separately. A compatible upgrade still shows drift.
Keep the minimum supported version of a standalone product in its own manifest, such as the
[verifier's Cargo file](../lib/Cargo.toml).

Every tool declares an `installer` and can name a different `package`. These name the intended
provisioning route. They do not attest who installed the current copy. Factory installs Ruff and Nextest
from prepared local archives on Linux x86-64. Other routes remain externally managed. The [Ubuntu setup guide](../examples/setup/README.md) covers the wider
environment. Some older installers follow moving releases. Check their results against the pins.

- Python is the running interpreter. Installed distributions use local package metadata. Rustup
  components use the active Rust toolchain. Nextest uses the release in the [root manifest](../toolchains.toml).
- Maven and Gradle use the installation's versioned JAR names. Factory checks the TLC JAR named
  by the wrapper and the Bitwuzla shared library selected by `JVMCONTRACT_BITWUZLA` or the default
  installation. Lean and Lake are checked in the named [proof toolchain](../lib/lean/toolchain.json)
  under elan, independently of the user's default.
- Claude Code uses its versioned installation path. Codex and npm use package metadata.
  Antigravity has no reliable passive version label here, so its exact pin is the executable SHA-256.
  The client group starts no agents. For digest pins, any version shown is the label of the matching
  artifact. A version-only match cannot attest to identical bytes.
- To update a pin, review the source, version and any artifact digest together. Keep related
  components together and check the affected groups and consumers. Preserve native package manifests,
  lockfiles, job requirements and pinned case inputs. New probes belong in the [reader](../build/checks/toolchains.py).
  Keep executable commands out of the manifest. Use `python3 factory lint toolchains.toml` to validate it
  without running the tools.

## Check a plugin's tools

```sh
python3 factory tools plugin
python3 factory tools plugin harness.codex --operation plan --pins-only
python3 factory tools plugin --interface loop-review/v1 --project java --operation catalog --json
```

Factory checks the direct `[[external]]` declarations of providers in the
[repository catalog](../.itl/plugins.toml). Each `name` refers to the same tool ID in
[toolchains.toml](../toolchains.toml). Use the ID even when the installer's package has a different name.
Keep compatibility bounds and the operations that need the dependency in the component manifest.
Keep exact pins in the root manifest. A name without a pin stays `unpinned` and never becomes a command.

**Engine selection**

Omit the ID for a catalog inventory, or use a provider ID or project binding. A provider with several
interfaces also needs `--interface`, as in
[`itl plugins explain`](../engine/cli/README.md#see-which-plugins-a-repository-exposes).

**Factory tool inventory**

`python3 factory tools plugin harness.codex` checks every interface declared by that provider.
Use `--interface harness-plan/v1` to inspect just the plan.
`--operation` narrows the inventory to interfaces that supply the operation and checks only
the requirements for that operation. An unknown operation fails before any local probe.
The engine still requires an explicit interface to resolve a single choice when several are possible.

For example, the [Java review adapter](../loops/java-formal-verification/runs/component.toml) uses Python for both
operations. Its optional Factory queue reader applies only to `catalog`. It has no external tool pin.
Factory leaves its presence unknown and reports the declared reduction if absent.

The [Factory check](../build/checks/plugin_tools.py) uses the catalog resolver without loading providers.
By default it runs the same local checks as `tools show` once per distinct tool. Use `--pins-only`
to avoid local probes. Neither mode installs tools, runs a provider, or determines permission to run it.
The engine's catalog answers about availability and authorization stay unchanged.

The `factory-plugin-tools/v1` JSON includes the catalog, component, interface and toolchain file
digests, the selection method, applicable operations, and one pin and observation per tool.
`pinMatches` and `localMatches` compare the declared bound independently. A null means the
comparison is unknown. All comma-separated comparisons must hold. Numeric parts compare with
trailing zeros ignored. A version suffix has no defined ordering against numeric bounds.

- `ok` requires both the component bound and the local development pin to match. `pin-only`
  checks the declared pin alone. A compatible local upgrade still reports `drift`.
- `pin-conflict` means the pin violates the bound. `incompatible` means a local version does.
  The tool observation retains the original result even if the pin also conflicts.
- Exit 3 means at least one requirement has `blocking = true`. An optional dependency with
  `on_missing = "reduced"` may be `missing` or `unpinned` without blocking. An installed tool
  may still be invoked, so version conflicts, drift and inconclusive probes block even for
  optional tools. A conflicting pin also blocks `--pins-only`.

## Preview an upgrade or rollback

For Ruff or Nextest, start with a reviewed stable release in `X.Y.Z` form and its published
lowercase SHA-256. Use the Linux x86-64 GNU archive for Nextest. For Ruff, supply the matching
manylinux x86-64 wheel URL from PyPI. The [preview](../build/checks/tool_updates.py) uses those
inputs offline. It cannot establish that the release exists or that the publisher supplied the digest.

```sh
python3 factory tools upgrade nextest VERSION --sha256 HEX
python3 factory tools upgrade ruff VERSION --sha256 HEX --url WHEEL_URL
python3 factory tools rollback ruff PREVIOUS_READINESS_KEY
```

Both commands are read-only. They inspect the current manifest and saved requests without probing
tools, submitting jobs or installing anything. Use `--json` for the `factory-tool-change/v1` report.
It gives both tool tables, affected groups, paths relative to the tool store, and the complete
`operation` for the proposed release. Keep the previous full key from `current.linux-x86_64.readiness`.
The key identifies the original request. It differs from the archive checksum.

1. Review the proposed version, URL, digest and request together. The task and source restrictions
   carry forward. A newer release needs a different archive digest. A rollback needs an older
   release with a saved request matching the same recipe. A missing or modified request stops it.
2. For `request=submit`, give the JSON **operation field alone** to the
   [consumer submission](../jobs/README.md#setup-a-running-case-asks-for) as
   `--needs-readiness FILE`. Check the resulting key against the preview. For `request=reuse`,
   retain the existing file. Reuse says nothing about availability on this machine.
3. To adopt a reviewed proposal, change only `exact` and the platform fields of that tool in
   [toolchains.toml](../toolchains.toml). Keep other fields, older requests and installations.
   Validate with `python3 factory lint toolchains.toml`, preview sync for the listed groups, then
   [sync and check those groups](#synchronize-tool-groups). Commit new requests and jobs with the pin.

For externally managed tools, review version, package, installer and related pins together
with `tools show TOOL`. Their installers and version formats vary.

## Synchronize tool groups

```sh
python3 factory tools sync lint testing --dry-run
python3 factory tools sync lint testing
python3 factory tools sync clients --json
```

Name one or more groups. Factory validates all group names first and checks shared tools once.
Preview runs the normal local probes and checks prepared archive hashes. It never installs or runs
an archive's contents. Apply works independently per tool. A successful installation stays in place
if another tool needs attention. Repeat the same command after resolving a blocker.

| Action | Meaning |
| --- | --- |
| `keep` | The selected installation already matches, including a matching system copy. |
| `install` | Preview found a prepared input matching the archive pin. |
| `installed` or `verified` | Factory published or reused a matching copy and checked the selected executable. |
| `manual` | Use the named external installer and package. Factory leaves system packages, toolchain managers and agent clients alone. |
| `wait` | A local readiness receipt is pending. Inspect the consumer with `python3 jobs/pipeline.py status JOB`. |
| `blocked` | Inspect the reason before retrying. A withheld input, failed digest or damaged installation stops that tool. |

Exit 3 means at least one tool is manual, waiting or blocked. In `factory-tools-sync/v1` JSON,
`blocked` indicates outstanding work and `ok` means every tool already matches at the end of the
command. A preview may have `ok=false` and `blocked=false` when installation can proceed.

The [Ruff consumer](../verification/jobs/2026/12/31/20261231-200755-check-factory-lint-with-the-pinned-ruff.json)
and [Nextest consumer](../verification/jobs/2026/12/31/20261231-211122-check-factory-nextest-readiness-and-isol-4760ff65b315.json)
request the operations named in the manifest. The watcher handles resolution. Sync neither submits
duplicate jobs nor fetches from upstream. It checks the operation key, version, platform, view and
pinned bytes. Inside a job it uses the supplied `RUFF_VIEW` or `NEXTEST_VIEW`. Otherwise it checks
the runner's local receipt and bundle. For a new release submit a matching consumer with
[`--needs-readiness`](../jobs/README.md#setup-a-running-case-asks-for) and update the manifest
key with the pin. Preserve earlier requests for existing checkouts.

## Install a pinned tool

```sh
python3 factory tools install nextest --dry-run
python3 factory tools install nextest
python3 factory tools install nextest --archive FILE  # explicit local alternative
python3 factory tools show nextest
python3 factory tools testing
```

Use a prepared Linux x86-64 release tarball. Preview shows the expected URL, digest and destination
without fetching, reading the archive or starting the tool. Missing inputs follow the
[readiness procedure](../jobs/README.md#setup-a-running-case-asks-for). The older
[Cargo-wide installer](../build/checks/install-nextest.sh) reads the same pin but downloads and replaces
the binary in Cargo's bin directory. Factory never calls it.

The [installer](../build/checks/toolchains.py) checks the archive SHA-256, reads only the expected
executable, verifies its identity and exact version, then publishes a directory in one rename.
Under `$XDG_DATA_HOME` (default `~/.local/share`) the path is
`in-the-loop/toolchains/<tool>/<version>/<platform>/<archive-sha256>/`. Each checkout selects
its own pin. Changing branches can select an earlier installation without moving files.
Repeating the command verifies the existing installation even without the original archive.
The local executable checksum detects damage. A broken managed copy stops selection.
Keep the data directory and checkout trusted.

Factory lint and [test measurements](../lib/tools/test_costs.py) prefer the managed executables.
Without one, Ruff still checks its original digest directory before PATH and Nextest uses
`cargo nextest`. Installation leaves PATH, shell profiles, Python environments and other pins alone.
For a new installer, add the reviewed executable and artifact validation, a reader for its format,
a version probe, consumer selection and isolation tests. The manifest cannot supply a command.

## Install Ruff

The Linux x86-64 wheel URL and SHA-256 come from [PyPI release metadata](https://pypi.org/pypi/ruff/0.14.10/json).
The [readiness operation](../verification/readiness/87847acf9b7015acfa2e7db6d90fb1a8453b2e0e3fda5dd8cf3b615fe5eef56d.json)
asks the queue to prepare those bytes. After the bundle is available, run

```sh
python3 factory tools install ruff
python3 factory tools lint
```

A prepared wheel elsewhere works with `python3 factory tools install ruff --wheel FILE`.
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
| Ruff | `.py` and `.pyi` files with the [repository settings](../ruff.toml). Check imports, names, statements and likely bugs. A changed `ruff.toml` selects all tracked Python files outside its excluded folders. No rewrites or cache writes. |
| TOML | UTF-8, syntax and duplicate keys. Also validate the root toolchain manifest and referenced paths. Application-specific checks still own the other schemas. |
| Clippy | A Rust source, Cargo manifest, lock or Clippy configuration in `engine/`, `core/engine/` or `lib/` selects its workspace. Check all targets with default features, locked and offline, omitting dependency lint. Cargo can write build outputs. A deleted Rust source still selects its workspace. |

Either side of an engine rename selects the single current engine workspace. Two manifests or a linked
manifest stop selection. The engine dependencies in [toolchains.toml](../toolchains.toml) follow that same
manifest and lock together. A leftover lock in the old folder cannot satisfy a missing one in the new folder.
Ruff's catalog exception covers both exact paths. Its stale check looks for the module in the current workspace.
Clippy pins stay path-specific. A pin left at an old path shows up as stale when checking the moved engine.

Tracked links, deleted files, standalone Rust experiments and `lib/benchmark/` Rust snapshots appear in
`skipped` where relevant. Session traces, decision logs, archived jobs and results and the private brief
inbox stay outside source discovery. These checks do not establish whole-program reachability.

Python files under the `extend-exclude` folders of [ruff.toml](../ruff.toml) are saved evidence. A folder or changed
scope passes over them without listing them as skipped. Name one to check it anyway. Entries there are folders, not patterns.
Drivers, controls and studies beside results keep their style, and the bug rules still apply to them. Files whose
SHA-256 a record names, or whose bytes are part of a cache key, have their exceptions in the same file.
For a deliberate exception in other code write `# noqa: CODE  Reason.` on the line. An unused import can be one that
others read through the module, so look for its readers before removing it.
After moving a file or folder update its paths in ruff.toml. Lint reports a path there that matches nothing as `stale-path`.

Open: `B023`, closures over loop variables, is off. On 31 December 2026 it had 465 findings in maintained code.
A syntax search found three places, all in tests, where such a closure is stored or yielded. Nested functions
were not traced. Review the findings outside tests before turning the rule on.

Both workspaces share the rules in [clippy-lint.toml](../clippy-lint.toml). Factory passes them to Clippy, so a plain
`cargo clippy` reports more. The file also lists style findings that stay in files whose SHA-256 a record names.
`kept` in the JSON answer counts them. An entry there that no longer matches is reported as `stale-entry`.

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
The [development tests](../build/checks/test_source_lint.py) also exercise a disposable installation and a
Git checkout. A stand-in checks invocation and digest handling. Real tool results require their own runs.

### Rust macro locations

Clippy may report a warning at a macro definition outside the Cargo workspace. Factory follows
the expansion chain to the outermost repository call site and uses its file, line and column
before removing duplicates. A primary location inside the workspace stays in place. Without a
repository caller, the original external location remains visible.

The [initial inventory](../verification/jobs/2026/12/31/20261231-200755-collect-clippy-diagnostics-for-both-rust.json)
at `1a377a531f71` attributed two `cloned_ref_to_slice_refs` warnings to Rust core at `45:24`.
The inventory retained only the normalized locations. Compiling the two assertions separately
with Clippy reproduced that primary span and the callers at `engine/cli/tests/agents.rs:801:13`
and `lib/src/jvm_witness.rs:1553:17`. The [macro replay](../replays/source-lint/made-up-macros.json)
failed with the original normalizer, which merged distinct invocations at one external span.
