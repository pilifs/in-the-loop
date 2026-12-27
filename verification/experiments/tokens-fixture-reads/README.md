# Which fixture changes deserve another look?

Use [find_reads.py](find_reads.py) to compare two single-file changes
against three Python readers. It calls the existing `changed_selection`
for each path alone. It parses the readers as data. It never runs a test,
provider, broker or contract checker.

From a clean trusted checkout with Git HEAD at the revision under review,
use a fresh private directory and record the revision in the output.

```bash
umask 077
mkdir -p "$HOME/.cache/in-the-loop"
d=$(mktemp -d "$HOME/.cache/in-the-loop/fixture-reads.XXXXXXXX")
mkdir -p "$d"/{tmp,state,cache,data,config,store,archive,lists}
env -i HOME="$d" TMPDIR="$d/tmp" PATH=/usr/bin:/bin LANG=C.UTF-8 \
  XDG_STATE_HOME="$d/state" XDG_CACHE_HOME="$d/cache" XDG_DATA_HOME="$d/data" \
  XDG_CONFIG_HOME="$d/config" ITL_ORIGINALS_HOME="$d/archive" \
  ITL_ORIGINALS_STORE="dir:$d/store" ITL_ORIGINALS_CACHE="$d/lists" \
  ITL_ORIGINALS_UPLOAD=manual GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null \
  python3 -IBS verification/experiments/tokens-fixture-reads/find_reads.py > "$d/report.json"
```

For each input, `selected` gives all selected Python files and their reasons.
`reads` names likely consumers and the source lines of each read and helper call.
`review` lists differences to check by hand. An absent file has a null digest.
An empty list cannot establish coverage. File selection says nothing about
which test methods ran.

## Check the two relationships

At `b76e348064293bf50b98a3449b5f40fb48d71003`, changing only
[`01-briefing.json`](../../../factory/contracts/pairs_briefing_v1/examples/01-briefing.json)
selects the three whole-repository suites and
[the offline contract test](../../../factory/test_pairs_briefing.py).
Its `sample` helper reads this example. The selector has a specific
[briefing directory rule](../../../lib/tools/test_costs.py) for that file.

[The provider test](../../../factory/test_pair_briefing_provider.py) also
reads the example but is absent from the selection. Follow `example` at
line 28 to the GET response at line 82 and the expected reply at line 93.
The expression joins `wire.HERE`, `examples`, the name and `.json`. The
selector's string search cannot see the assembled filename.

To check the consequence without running a provider, compare the example's
clock with [the window rule](../../../factory/contracts/pairs_briefing_v1/check.py).
The test fixes the clock at 1900000050000. This falls inside the example's
half-open window. In a disposable copy, setting `expiresAtMs` equal to that
clock makes the window invalid. The expected 200 reply still requires a
valid body. This is a reason to recheck the file, without predicting that
any particular method ran or failed.

For the [literal case list](../../../briefs/artifacts/getintheloop-discovery-north-star/cases.json),
[the inference test](../../../engine/python/test_inference.py) both names the
path in `CASES` and reads its bytes. The selector already reaches it.
Other selected files are outside this three-reader audit.

## What this can miss

The check recognizes a small subset of Python. It follows file-relative
roots, two verified import bindings, module assignments, path joins,
string concatenation and direct calls to single-argument return helpers.
It looks for `read_bytes` and `read_text`. Unresolved expressions at these
sites go to `unknown`. Other APIs, callbacks, shadowed names and control
flow require inspection. A syntactic call can be unreachable.

For a new name, compare an explicit list beside the reader with the inferred
calls. If a helper call changes from `swatch("fern")` to `swatch("azure")`
and both files still exist, checking that every listed file exists can
leave a stale list green. The inferred path follows the new argument.
A current full-path literal beside the reader already gives the selector
the right answer. Prefer a single list that drives the reads where feasible.
Use this check to find a missing or stale entry, then verify the original
source before proposing a selector change.
