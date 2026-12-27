# Which draft dates are worth recovering?

An editor has two drafts of the same sentence. The catalog supports 1905 for
Bell. Draft E could have been written just after event 3 or just after 7.
Draft F could have been written after **any** event from 3 through 7.

From the ITL source checkout root, run the [reader](draft_dates.py) with
Python 3.11 or later. It uses the local Python modules and needs no installation.

```sh
python3 -I -S -B .itl/examples/exhibition/draft_dates.py
```

| Draft | Possible events | When written | Continuous | Now | Recover the date for |
| --- | --- | --- | --- | --- | --- |
| E | 3 or 7 | Yes | Unknown | Yes | Continuity only |
| F | 3, 4, 5, 6 or 7 | Unknown | Unknown | Yes | Both earlier questions |
| Border | 3 or 4 | Unknown | No | Yes | Support when written only |
| Conflict | 4 or 6 | No | No | Yes | Neither. Attach a correction. |

The maker index `b1` supported 1905 at 3. At 4 the ledger `b2` said 1906.
The disagreement lasted through 6. At 7, `b3` replaced only `b2` and agreed
with `b1`. Keep E's original sentence either way. A claim of continuous
support survives only if E was written after 7. The reader rebuilds each
prefix of [the events](labels.json). Only [5–7 have saved snapshots](project.toml).

## Check another folder

Copy [dates.json](dates.json) or start with this one draft. Keep the same shell
for both examples. The files stay in a new scratch directory.

```sh
scratch=${TMPDIR:-"$HOME/.cache/in-the-loop"}
mkdir -p "$scratch"
folder=$(mktemp -d "$scratch/exhibition.XXXXXXXX")
cat > "$folder/drafts.json" <<'JSON'
[
  {"id": "Proof", "work": "atlas", "year": 1912, "rule": "print", "cutoffs": [5, 6]}
]
JSON
python3 -I -S -B .itl/examples/exhibition/draft_dates.py "$folder/drafts.json"
```

Atlas qualifies for print at 6, when `a3` joins `a1`. The copy `a2` adds
no origin at 5. Change `print` to `catalog` and both dates qualify.

- Give each draft a distinct ID, a work from the roster, an integer year
  and the [catalog](questions/catalog.json) or [print](projects/museum/questions/print.json) rule.
  All legible active originals must agree. Catalog needs one distinct source
  name and print needs two. Names alone cannot prove independence.
- List every possible writing date once, using event numbers starting at 1.
  The reader checks continuity from **each listed start through the last
  event**, including both ends. It lists unsupported events for each start.
  An answer is **Unknown** only when the possible dates give different answers.
- **No** means the records do not support the claim. Keep any correction
  alongside the original. An illegible year (`c1` for Coda) and a missing
  record (Drift) are different reasons to withhold support. Neither proves
  a year false.

## Try a ledger that ends in conflict

```sh
cat > "$folder/reed.json" <<'JSON'
{
  "works": ["reed"],
  "events": [
    {"seq": 1, "id": "r1", "work": "reed", "source": "index", "year": 1898},
    {"seq": 2, "id": "r2", "work": "reed", "source": "register", "year": 1899}
  ]
}
JSON
cat > "$folder/review.json" <<'JSON'
[
  {"id": "R", "work": "reed", "year": 1898, "rule": "catalog", "cutoffs": [1, 2]}
]
JSON
python3 -I -S -B .itl/examples/exhibition/draft_dates.py "$folder/review.json" --ledger "$folder/reed.json"
```

Only event 1 supports the original. Both possible histories include event 2,
so continuity and current support are both **No**. Recover R's date only
to decide whether to correct the original.

Use small invented ledgers shaped like `labels.json`. Number events in order
and use distinct event IDs separate from work names. A copy names an earlier
event for that work with `copy_of` in place of `source`. A correction names
the active original it replaces with `supersedes`. Use `"year": null` with
a `gap` explaining an unreadable year. The reader rejects invalid inputs
before printing any decisions. Keep the two SHA-256 digests with a report to
identify the exact ledger and draft files.
