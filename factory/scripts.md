# Script targets

Use [toolchains.toml](../toolchains.toml) from the checkout root. The following commands list the
targets, inspect a group and run just the changed tests and replays.

```sh
python3 factory scripts
python3 factory scripts preflight --json
python3 factory scripts run quick
```

The default base for `quick` is the local `origin/develop`. Factory resolves it to a full Git
commit before previewing and running `python3 lib/tools/test_costs.py run --changed --from COMMIT`.
Use `--from BASE` on this target to name another Git commit. The output includes the run ID
and private log path. Logs use `TMPDIR` when set and `~/.cache/in-the-loop/` otherwise. The selection preview is beside it in `preview.log`. This is the ordinary
[quick selection](../lib/README.md#how-changed-tests-are-selected), including its normal
remeasurement draw. The slower suite and the promotion run remain separate.

## Interface and dependencies

Factory owns [the targets](../toolchains.toml). `python3 factory scripts run guides --dry-run` shows the plan.
Use the [script tests](test_scripts.py) to check the runner. Reading a plan starts nothing.
Running a check produces a verdict, an exit code and a log. See the [checks of files](#two-checks-of-the-files-here)
and [checks of a revision](#five-independent-checks) for the exact inputs and effects.
File checks read this checkout. Committed checks can contact origin. Only the explicit publication step can push.

## Two checks of the files here

`guides` and `retired` ask exactly what `python3 factory change check` asks about the links and the retired names,
without its tests. Use them while you edit a guide or retire a name. They take about a second.

```sh
python3 factory scripts run guides
python3 factory scripts run guides --from develop@origin
python3 factory scripts run retired
```

| Target | What it runs |
| --- | --- |
| `guides` | `python3 llm-dlc/tools/doc_links.py --changed`, which compares with each parent, or `--from BASE` with a jj revision |
| `retired` | `python3 llm-dlc/tools/retired.py check`, always for the whole checkout |

Like `change check`, the target exits 1 if its check stops. With `--json` each result has the check's own `exit` and the
`log` of all it said. `--rev` and `--workspace` are refused, also for a dry run, because these checks read the files here.

**They clear no checkpoint.** They say nothing about a committed revision, so they can't replace or join the five checks
below. A group holds either kind and never both.

## Five independent checks

These look at one committed revision. Use `python3 factory scripts run NAME` for a single row or `python3 factory scripts run preflight`
to run all five concurrently. Add `--json` for per-check results and the selected range.
**Adding `--dry-run` to any target only prints its plan.** It starts no test or network request.
To actually rehearse the checkpoint without a push, run the `rehearse` target.

| Target | What passes |
| --- | --- |
| `quick` | The saved invocation names the base and tested tree, with a clean first pass and matching replays. An empty selection must be recorded by the runner. |
| `security` | The [proof review check](../build/landing/service/claim_review.py) can read the committed verdicts, including partial job outputs. Every name needing review is in the watcher's private `sec-ok.txt`. Empty or unreadable inventories stop the check. Only counts leave the reader. |
| `answers` | The [checkpoint reader](../llm-dlc/tools/checkpoint.py) clears holds and open answers on outgoing file versions, including merge parents. This includes the checks previously made by `push_asks.py`. |
| `holds` | `python3 factory redaction impact --rev COMMIT --json` reports no hold in range. |
| `rehearse` | `python3 llm-dlc/tools/sync.py checkpoint --dry-run --rev COMMIT` returns the expected receipt for the same base and target. It contacts origin. |

Except for standalone `quick`, the default target revision is the writer line. Use `--rev REV`
for an explicit committed Git revision. In a protected rehearsal only the authorized public
selection is eligible. The checks alone grant no publication permission.

For preflight, the test tree must match the selected commit. In a shared checkout with unrelated
edits, give `--workspace PATH` pointing to a trusted, already prepared jj workspace at that commit.
Factory never moves a workspace. Run the command from the integration checkout. Refresh stale
tracking refs before retrying a stopped rehearsal. A revision already on develop has no push to rehearse.

### Rehearsal receipt

The checkpoint command prints one standalone `itl-checkpoint/v1` object. Factory ignores progress
messages and other JSON values. It checks the destination and both commit IDs. A missing, duplicate
or mismatched receipt stops the check even on exit zero.

At `aa08fbd57519`, a note containing braces or an unrelated JSON object before a valid receipt
stopped the check. Two receipts could also pass as one. The
[mixed output test](test_scripts.py) reproduced both errors in run `818d30fac4ec43e7bec89520586e245a`
using stand-ins. It covers compact and multiline output, nested objects and wrong ranges.

### Older proof summaries

**Temporary, needs a repair.** At `aa08fbd57519` the `security` target stopped with a `KeyError` on the
real tree, so no preflight or checkpoint could pass. 96 summaries of the proof-01 campaign have `rows` where the
[reader](../build/landing/service/claim_review.py) expects `checks`. The stand-ins only had the newer layout.

For now a summary of that older layout counts as reviewed if the watcher's private `sec-ok.txt` has the
line `unread:PATH` for it and develop already holds the same bytes. A new, changed or unlisted one still
stops the check. The answer gives their number. The repair is to read the verdicts in `rows` and to
remove this exception. The [open record](../llm-dlc/regressions/esc-77e6454e1f9149d4858b1a3bf48418db.json) keeps it on the list.

## Checkpoint develop

Only the authorized watcher or a person requesting a checkpoint should use the publishing form.
Here is the **plan only**.

```sh
python3 factory scripts run checkpoint --dry-run
```

For an authorized push, replace `--dry-run` with `--publish` and supply `--workspace PATH` if needed.
Factory checks the watcher's private records, runs a fresh preflight and waits for all results.
A previous invocation cannot supply passes. A changed writer selection or develop base stops this
invocation. The [runner](../build/landing/service/checkpoint_scripts.py) calls the existing recording wrapper
with `sync.py checkpoint --rev COMMIT`, then confirms the exact remote develop commit.
An interrupted or unconfirmed request needs a status check before retrying. Neither main nor a
release tag is a target. [Checkpoint rules](../llm-dlc/specification.md#checkpoints) still apply.

The watcher keeps `sec-ok.txt`, `line-read.txt`, `land-queue.txt` and the optional `NO-PUSH`
stop file in `~/.cache/in-the-loop/writer-tmp/`. Preserve those files outside Git. Missing
review records stop the corresponding check. The recording wrapper is
`~/.local/share/in-the-loop/itl-recording/rec`. The scratch scripts are not invoked.

## Add a target

Declare a summary, a reviewed action and tool IDs from `[tools]`, or group distinct checks with
`parallel`. A group inherits their tool dependencies. Inspect pins with `python3 factory tools show TOOL`.
These declarations describe dependencies. They never install packages or change the environment.
Validate edits with `python3 factory lint toolchains.toml`.

The [target reader](../build/checks/script_targets.py) keeps the five actions of `preflight` (`REQUIRED`) apart from the
checks of files (`FILES`), whose commands `change check` reads from it too. It rejects shell text, unknown actions,
repeated checks, mixed kinds and nested groups. Adding an action requires reviewed code, tests and a manifest entry.
Only `checkpoint` can publish, and it must depend on the full `preflight` group.
