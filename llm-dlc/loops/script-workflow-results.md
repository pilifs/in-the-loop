# A script change between inventory snapshots

This trial separates two questions. Can a worker still find the current scripts and their callers?
Does a saved pair agree with the revision it claims to describe? The first question belongs to the
source checks. The second requires the input of the snapshot. Production still enforces both of
today's checks in [TheInventoryAsCommitted](../../jobs/test_script_inventory.py).

## Repeat the trial

Use a disposable home, scratch directory, state, data, configuration, archive and archive list cache
(`ITL_ORIGINALS_HOME` and `ITL_ORIGINALS_CACHE`). Supply only an already permitted timing baseline
in the [selected cache](../../lib/README.md#how-changed-tests-are-selected). From the checkout root,
preview with `python3 lib/tools/test_costs.py run jobs/test_script_inventory.py --dry-run`.
Check the exclusions before running `python3 factory test run jobs/test_script_inventory.py`.
The three `ScriptWorkflow` cases are the trial. A time-filtered case or a skip for an unavailable
local ITL client leaves that part unverified.

The fixture writes small job specifications as data and never executes their commands. The worker
and reviewer have separate disposable checkouts. The integrated checkout has a private Git writer
and a new ITL journal with the [landing declarations](../../.itl/events/landings.toml).
Only the fixture's [landing records](../../factory/landing/landing_relay.py) enter that journal.
The trial selects `CommitLanded` by submission, checks its recorder and takes its exact line revision.
An absent admission cannot default to the checkout head.

## What the contributor sees

First, a reference render of six scripts in a disposable repository had an exact path match.
Adding only `verification/added.py` left the old JSON one row short. With no private exception,
the old set comparison failed and its diagnostic asked for `jobs/script_inventory.py --write` and
both generated files in the commit. This reproduced the assertion on a small input. The
repository-sized test stayed outside the permitted quick selection.

The larger fixture starts with nine discovered scripts, including five triage tools and two imported
campaign scripts. It takes the same route with an older valid pair and with neither file present.
The last column uses the existing [landing rule](../../factory/rules/landings.py) as a read-only
comparison. Worker commits are private. Only an admission would ask for those projections.

| Step | Changed paths | Current scripts | Today's script request if admitted |
| --- | --- | ---: | --- |
| Add | `verification/added.py` | 10 | One |
| Make an extensionless file executable | `verification/tool` | 11 | One |
| Rename | `verification/move.py` to `verification/renamed.py` | 11 | One |
| Add a caller outside verification | `client.py` | 11 | None |
| Review the two-parent merge | The same five paths from the first parent | 11 | One for the combined change |

The other parent contributes `parallel.txt` to the merged tree. In the old pair, `move.py` remains
listed and `added.py`, `renamed.py` and `tool` are absent. Neither generated path changes in the worker
series. The source check lists tracked paths and modes, asks the existing job lookup about the five
tools and reads one qualification test for both imports. The job lookup still visits job specifications
and result indexes. No ordinary step scans the repository for all callers, renders a pair, checks the
writer line or asks which parents the worker shares. There are zero script projection deliveries,
refresh commands and generated merge repairs. The fixture never starts a scheduler.

The negative controls remove a triage tool or an imported script, redirect one job to a different tool,
leave a job untracked on disk and remove just the `qualify` import. Each breaks the corresponding check.
An independent bounded check at `366dec4bdbcbec7433720ce580255a7ecc03ef8a` used the five committed job
specifications and eight source files as data. The matches were `stub-reachability.sh` (20261107-233000),
`vf018.sh` (20261107-224523), `vf023-choice.sh` (20261108-091002), `vf023-dispatch.sh` (20261108-093809)
and `vf023.sh` (20261108-082244). The qualification test was a caller of both `audit.py` and `qualify.py`.

## Checks at the declared input

The isolated reference uses [the current writer](../tools/writer_projections.py) once to produce the older
pair. Verification uses the [pinned reader](../../jobs/README.md#recover-both-script-inventory-files-at-one-commit)
at each selected admission.
The old pair must agree byte for byte at its source while the integrated view must contain the new
caller, all current scripts, the five job identities and both imports. The integrity controls change
copies in memory only. They remove a row, change the total, mix the current page with the older JSON
and omit the page. None may agree with the complete pair at its declared input. An unavailable
commit must fail without a pair.

These inputs contain regular files and valid job documents. The reader's own comparison reported
that `7a10b226cdd6` and `366dec4bdbcb` were incomplete. Fifteen result output files named
`index.json` lacked a results list. The strict reader also rejects nonregular script paths
that the writer would list. This trial leaves both input rules unchanged.

## Boundary for a future cutover

After parity and approval, the comparison of current paths to old JSON, its `pending_scripts` writer
and parent exception and its manual two-file repair instruction could go together. The last lookup of
the JSON in the triage test could go too. Keep the caller controls and move totals, classifications and
complete pair integrity to the declared input. The prospective path cannot detect an arbitrary deletion
with no independent expectation. Static callers also miss dynamic or external uses. Keep the
[full historical caller lookup](../../jobs/README.md#find-a-scripts-callers-at-one-commit).

The normal [writer](../tools/writer_projections.py) still waits for test costs and renders after admission.
Removing per-change inventory delivery would also remove the need to merge a freshly generated pair
on every script edit. Preserve [manual conflict handling](../../factory/landing/merge_resolution.py),
the [historical replay labels](../../replays/conflicts/component.py), [watcher exceptions](../../factory/watcher_exception_fixture.py)
and the [topology cases](../../verification/experiments/watcher-topology/README.md).
Both [jobs](../../jobs/README.md) and [verification](../../verification/README.md) link to the page.
It links to the JSON. A checkout without the pair needs a link decision before a production change.

The [staged release rehearsal](03-event-driven-commits-hardening-results.md) needed an inventory-only
repair after a covering run found missing scripts. Its [settlement check](../../verification/experiments/event-driven-commits-hardening/settlement.py)
still verifies that exact historical pair. I found no separate requirement for a fresh pair at every
intermediate commit. This fixture does not establish release readiness, public visibility or dark-run
qualification. The real writer, its outstanding work, approval rules and production guides remain unchanged.
