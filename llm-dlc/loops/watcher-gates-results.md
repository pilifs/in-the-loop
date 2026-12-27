# Checking the ordinary watcher gate

On 27 December 2026 the worker tested the [isolated gate](../../factory/watcher-gates.md)
with invented records. No case contacted an installed dispatcher or submitted a revision.
The active writer, its hold procedure and both dark runs stayed unchanged.

## Reproduction

Use a fresh scratch directory under the local cache and an empty environment for the
test process. Copy only the machine's test case timings. Keep the original archive
list cache separate from the spool, including for the dry run.

```sh
scratch=$(mktemp -d "$HOME/.cache/in-the-loop/gates.XXXXXXXX")
mkdir -p "$scratch"/{home,tmp,state,config,cache/in-the-loop,archive,archive-list,stores,remotes}
cp "$HOME/.cache/in-the-loop/python-case-seconds.json" "$scratch/cache/in-the-loop/"
isolated_watcher_trial() {
    env -i PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin" LC_ALL=C.UTF-8 \
        HOME="$scratch/home" TMPDIR="$scratch/tmp" XDG_CONFIG_HOME="$scratch/config" \
        XDG_STATE_HOME="$scratch/state" XDG_CACHE_HOME="$scratch/cache" \
        ITL_ORIGINALS_HOME="$scratch/archive" ITL_ORIGINALS_CACHE="$scratch/archive-list" \
        ITL_ORIGINALS_STORE="dir:$scratch/stores" ITL_ORIGINALS_OFF=1 \
        LLM_TRACES_CDN="dir:$scratch/remotes" ITL_TRANSFERS_HOME="$scratch/transfers" \
        GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_ALLOW_PROTOCOL=file \
        ITL_HOOKS=off PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 "$@"
}
isolated_watcher_trial python3 lib/tools/test_costs.py run --changed --dry-run
isolated_watcher_trial python3 lib/tools/test_costs.py run factory/test_watcher_gates.py --dry-run
```

Check each selection against the timing evidence before starting anything.
The broad selection included three files run whole on every change. Nine of their
tests exceeded 0.2 s on all three recorded samples, so the worker left the broad
selection unstarted. The named selection contained only quick tests.

```sh
isolated_watcher_trial python3 lib/tools/test_costs.py run factory/test_watcher_gates.py
isolated_watcher_trial python3 lib/tools/replay.py run
isolated_watcher_trial python3 lib/tools/test_costs.py lint
isolated_watcher_trial python3 llm-dlc/tools/doc_links.py --changed
```

The [test file](../../factory/test_watcher_gates.py) constructs one valid case
and changes one fact at a time. The Git check uses a newly initialized bare store
with no remote, hooks or checkout. The writer request check intercepts the real
constructor before it can compose an object or take the writer lock.

## Observations

The first complete callback and the writer comparison were checked in scoped run
`f2697fe68f794f7181e67c47916fd54b`. All 27 cases passed. The ordinary replay
command separately matched all 228 saved cases. Later changes have their own
run IDs in the handoff.

| Variation | Observed outcome |
|---|---|
| Ordinary forward change or clean two-parent join | Provisional eligibility, then a separate successful writer predicate |
| Earlier round with another current worker | The original handoff and a hidden ancestor still stopped work. An unrelated round with the displayed tip stayed eligible. |
| Missing release, incomplete inventory, wrong installed identity or failed command | No eligibility. An unbounded gap stopped the group. |
| Rename into an instruction path and back, mode change, symlink, job request, maintenance or policy edit | Watcher review even when the path disappeared from the final diff |
| Unknown guard history or unresolved guard markers | Review here. The ordinary writer's advisory behavior is unchanged. |
| Missing bindings, custody, owner or resolution proof | Refusal before the writer predicate could pass |
| Hold, cancellation, changed candidate, new generation or lost stability after examination | The final callback refused, including during a new attempt. Reusing a callback also failed. |
| Push-only stop | Local eligibility remained possible. Checkpointing was blocked. |

A separate deletion sweep initially found one missing intermediate path still
represented in the total diff. With the preview bound to the entire Git
observation, deleting each of the 202 fields in turn produced no eligible answer.
A second check compares direct-parent and combined changes when the proposed
result is a direct child of the expected line.

## Limits

No live authority was consulted. The operator inputs, affirmative review,
dispatcher command result and release proofs, merge helper inventory, preview,
custody and final synchronization guarantee are fixtures. The verdict owner
also tested the common scope and series receipt with a disposable journal.
The future runner must compare all these observations at one trustworthy
boundary and refuse when it cannot. An eligible report never starts a landing
or a checkpoint. Actual pilot volume remains unmeasured.
