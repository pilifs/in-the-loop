# Rehearse a develop checkpoint

The [controller](../build/landing/service/watcher_checkpoint.py) has no live caller, timer or transport.
Only the [invented exercise](../build/landing/service/watcher_checkpoint_fixture.py) and its tests call it.
It starts in shadow with unknown restrictions. The present immediate procedure,
local admission rules, publication guard, dark run and human decisions stay in force.

## Compare the policies

The same nine invented ordinary admissions arrive at seconds 0, 120, 240, 360,
480, 600, 900, 1250 and 1920. At second 600 a dependency requests the new revision.
Its checks take a simulated 15 seconds. There is a clock tick at second 1800.
Read the remaining queue at second 1980.

| Policy | Confirmed checkpoints | Still waiting | Oldest waiting | Oldest age at confirmation | Dependency delay |
|---|---:|---:|---:|---:|---:|
| Immediate | 9 | 0 | 0 s | 15 s | 15 s |
| Grouped | 3 | 1 | 60 s | 900 s | 15 s |

Grouping makes a selection due at the earlier of the first waiting admission plus
900 seconds and the fifth arrival. The first five close at 480. The dependency
closes at 615. The arrival at 1250 leaves the deadline at 1800. A trusted manual
flush works like the dependency. Neither can authorize an effect. These are counts
and simulated ages for this trace only.

## Reproduce the result

Use the reviewed series in an existing checkout with Python, Git, jj and Node.
Node serves the adjacent session release tests. In Bash, make a fresh
directory under the assigned scratch location. Copy only the timing baseline into
its cache. The following block checks the isolated archive list, runs the fixed
comparison and previews the quick selection. Use the series base below while the
new suite has no timing samples. A named-file preview against a parent that
already contains the suite can stop for missing history. On later lines with
samples, use the usual named quick preview and run for this file instead.

```bash
set -eu
umask 077
D=$(mktemp -d "${TMPDIR:-$HOME/.cache/in-the-loop}/watcher-checkpoint-XXXXXXXX")
mkdir -p "$D"/{home,bin,tmp,state,data,config,config/jj,cache/in-the-loop,archive,lists,stores,journals,remotes,tests,transfers}
cp "$HOME/.cache/in-the-loop/python-case-seconds.json" "$D/cache/in-the-loop/"
ln -s "$(command -v jj)" "$D/bin/jj"
ln -s "$(command -v node)" "$D/bin/node"
checkpoint_trial() {
  env -i PATH="$D/bin:/usr/bin:/bin" LANG=C.UTF-8 HOME="$D/home" TMPDIR="$D/tmp" \
    XDG_CONFIG_HOME="$D/config" XDG_CACHE_HOME="$D/cache" XDG_STATE_HOME="$D/state" \
    XDG_DATA_HOME="$D/data" JJ_CONFIG="$D/config/jj" GIT_CONFIG_GLOBAL=/dev/null \
    GIT_CONFIG_NOSYSTEM=1 GIT_ALLOW_PROTOCOL=file GIT_TERMINAL_PROMPT=0 GIT_NO_LAZY_FETCH=1 \
    ITL_ORIGINALS_OFF=1 ITL_ORIGINALS_HOME="$D/archive" ITL_ORIGINALS_STORE="dir:$D/stores" \
    ITL_ORIGINALS_CACHE="$D/lists" ITL_ORIGINALS_UPLOAD=manual ITL_TRANSFERS_HOME="$D/transfers" \
    ITL_JOURNAL_HOME="$D/journals" ITL_REMOTES_HOME="$D/remotes" ITL_TEST_RUNS="$D/tests" \
    ITL_HOOKS=off PYTHONNOUSERSITE=1 PYTHONPYCACHEPREFIX="$D/cache/pyc" python3 "$@"
}
test "$(checkpoint_trial llm-dlc/tools/artifacts.py list --offline --json)" = '[]'
checkpoint_trial -m factory.watcher_checkpoint_fixture
checkpoint_trial lib/tools/test_costs.py run --dry-run --changed --from 02547ec2c760f4bec5a3e565258953314609f6fc
```

Stop on any setup failure, missing timing data or selection that includes a slower
test. After checking that preview, run the quick cases and the saved replay.

```bash
checkpoint_trial lib/tools/test_costs.py run --changed --from 02547ec2c760f4bec5a3e565258953314609f6fc
checkpoint_trial lib/tools/replay.py run watcher-checkpoint
```

## Read the handback

Inside `rehearsal()` the owner controls the simulated clock, admissions, trigger
provenance, restrictions, holds and grants. A fresh controller reads the private
SQLite ledger each time. `handback()` gives the last intended selection, pending
revisions and ages, open holds, request states, grant history, receipts and coverage.
Match a request's `grant` or the receipt's `checked` digest to `approvalHistory`.
Historical evidence alone grants no permission.

1. The owner supplies one invented receipt per forward local admission with its exact
   forward public mapping. The previous confirmed local and public revisions supply
   the two baselines. A different mapping can require different quick checks even when
   the final trees agree. Selection reads the disposable develop boundary and binds
   the actual store identity, both ancestry differences including merge parents,
   all in-range session manifests, trailers and jobs. Later admissions wait for their
   own coverage.
2. The owner supplies complete first-attempt quick results for those inputs, including
   verified start and end trees and matching replays. Each lint, claims, open questions,
   redaction impact, custody, guard and preview decision covers the same selection and
   authority generation. A check must be as recent as the last admission it covers.
   Extending a grant requires newer checks. An observed first failure stays with that selection. Only a
   separate, unexpired fixture grant allows enqueue. A changed decision invalidates old
   checks. A global stop leaves local admissions available. Revision holds check the
   entire ancestry on both sides, including a parent whose contents disappeared.
3. The [writer ledger](../build/landing/writer_ledger.py) records the ordinary
   `RequestCheckpoint` identity over repository, expected develop and exact target.
   The exercise queues only in that ledger. It rechecks the pins, decisions and holds
   while excluding concurrent authority changes. The [disposable Git adapter](../build/publication/sessions/session_release_git.py)
   verifies forward ancestry and uses an expected-old-value ref update. Its ref log
   records the intent digest in the same local operation. Main, tags and the two
   disconnected [release stores](session-release.md) have no checkpoint action.
4. An interrupted intent is uncertain. Reconcile before any retry. Exact ref readback,
   the matching witness and a consistent receipt allow confirmation once. Only then
   does each mapped admission get coverage. A matching tip without that witness is
   already present. A later descendant without proof of this transition has overtaken
   it. Neither counts as this request's checkpoint. An unchanged ref after a lost
   answer permits an explicit retry after rechecking. A different boundary requires
   fresh selection or reconciliation. Inconsistent evidence leaves the attempt open.
5. The fixture owner can return to shadow with `mode(False)`. Queued effects stop and
   the ledger, holds and refs remain. Reopening the controller, time passing and local
   success clear no hold. Only an explicit fixture release followed by fresh checks
   and a fresh grant can resume affected work.

## Limits before integration

The [tests](test_watcher_checkpoint.py) compare the existing
[writer request](../build/landing/writer_publication.py) in queue-only mode with the fixture,
substituting both selection and remote observation. They restart the controller over
the same disposable destination and reopen the database. They do not restart a host
or invoke a real worker. The ref log is a local stand-in for independent transition
evidence. A live destination may offer no such evidence. Keep any ambiguous
transition open.

The exercise accepts only the owner's invented, one-to-one forward mappings.
It cannot establish the provenance of real runner receipts, test selections,
approvals, session inventories or public projections. Integration still needs the
runner and gate receipts, the real publication fence and current hold reader,
the writer's delivery lease and the [checkpoint](../llm-dlc/tools/checkpoint.py)
intent and receipt under lost replies. Verify these together against an authorized
destination before considering activation. Any cadence change or unattended push
requires Filip's separate decision.

## Review controls

Review of `e6fb65b05b45` found the following differences on disposable inputs.
The [regression tests](test_watcher_checkpoint.py) preserve the corrected controls.

| Input | First handoff | Corrected result |
|---|---|---|
| A first result of `failed/incomplete` or `incomplete`, a skipped test or a replay mismatch | Clean retry accepted on the same selection | The adverse result survives a controller restart and a new grant request. A different selection can still qualify. |
| Checks dated second 0 on a prefix that grew at second 100 | Grant issued | The early observation fails. A check at second 100 qualifies. |
| At second 29, extend a grant ending at 30 to 1000 using the original checks | Extension accepted | A repeat with the same deadline is harmless. Extension requires newer checks. |
| New isolated timing cache after commit, without samples for this suite | Named preview stopped before launch | The changed-series preview recognizes the new file against its original base and excludes slower tests. |
