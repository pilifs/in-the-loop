# Can we print this year?

Start with [Which draft needs a correction?](drafts.md) to decide what to
tell the curator before seeing the answers. The exercise needs no installation.

For a folder of drafts with uncertain dates, try
[Which draft dates are worth recovering?](dates.md) in the ITL source checkout.
You can supply your own invented drafts and ledger offline.

From this Git project's root, use the installed ITL binary and Python 3.11 or later.
The two questions read the same fictional exhibition. Both require all legible active
originals to agree. The catalog accepts one named origin. Printing requires two.

```sh
itl questions list
itl ask global/catalog --project museum
itl ask museum/print --json
itl ask global/references --project museum --id a1
itl ask global/trace --project museum --id atlas
```

The default inventory ends at event seven. The [roster and events](labels.json) are
the source for the three snapshots pinned in [project.toml](project.toml).
JSON pointers use zero-based positions. Event numbers start at one.
The ledger entry `a1` is cited by Atlas. Follow Atlas back to its active originals
`a1` and `a3`. The copy `a2` appears only in the case description. Try looking up
`b2` with `--input five`. After the correction, only its replacement `b3` remains active.

| Work | After event five | After six | After seven |
| --- | --- | --- | --- |
| Atlas | Catalog only, 1912. The ledger supplies a1. Its copy a2 adds no source. | Both accept 1912. The maker index adds a3. | Both still accept 1912. |
| Bell | Neither. Maker index b1 says 1905 and ledger b2 says 1906. | The conflict remains. | Both accept 1905. Only b2 is replaced by b3, which agrees with b1. |
| Coda | Neither. The archive register arrived but c1's year is illegible. | Same gap | Same gap |
| Drift | Neither. The roster lists Drift without any observations. | No evidence | No evidence |

The first printable years are Atlas 1912 at event six and Bell 1905 at event seven.
No earlier prefix qualifies. No labels are sent to a printer.

## Reopen the history

A named input chooses a pinned snapshot for one invocation. Keep the printed pins
separately. Each save needs a new name. Use the same shell for the ledger exercise.

```sh
itl ask museum/print --input five --save print-five
itl ask museum/print --input six --save print-six
itl ask museum/print --save print-seven
itl questions compare print-five print-six
itl questions compare print-six print-seven
itl questions verify print-five --show
itl ask global/catalog --project museum --input five
```

The input and inventory change while the question stays fixed. To verify an
answer after its original pin in the manifest changes, supply the matching old
file with `--inventory FILE` and the saved answer digest with `--pin SHA256`.

## Does losing a record ever make a date look certain?

```sh
itl questions where b2 --project museum --input five --question global/catalog --question museum/print
itl questions where b3 --project museum
itl questions where c1 --project museum
itl ask global/catalog --project museum --input five --withdraw-each --case bell
```

Both questions normally use the latest inventory. Naming them explicitly
checks the earlier evidence. Losing `b2` would hide the disagreement from
cataloging. Losing its replacement `b3` would cost Bell its printable year.

At event five, hiding `b1` leaves 1906. Hiding `b2` leaves 1905. Each counts as a
gain in answerability because the other record is out of view. Both records really
exist and disagree. Only event seven supplies a correction. The illegible year on
`c1` is already a gap, so the command never counts it as a usable year to withdraw.

## What if the ledger is unavailable?

Only a1 and b3 are active originals from the ledger at event seven. The copy
cannot replace a1. Withholding b3 never reinstates b2. The maker index alone
supports both catalog years through a3 and b1. Neither year qualifies for print.
Withholding applies only to that call. Both dates return to print on the next
ordinary reading, and all four cases match the initial reading.

```sh
itl ask global/catalog --project museum --input five --without-origin museum-ledger --save early-away
itl ask global/catalog --project museum --without-origin museum-ledger --save late-away
itl questions compare early-away late-away
itl questions recovery early-away --case bell
itl questions recovery late-away --case bell
itl ask museum/print --without-origin museum-ledger --save away
itl questions recovery away --case bell
itl ask global/catalog --project museum
itl ask museum/print --save back
itl questions compare back away
itl questions compare print-seven back
```

The same request withholds `a1` and `b2` at event five, then `a1` and
`b3` at event seven. Bell looks settled in both restricted catalog
views because only the maker index is visible. Check the intact event
five answer before trusting that apparent stability. The ledger still
contradicted the index then. The recovery check explicitly consults
both originals. At event seven, cataloging already has enough evidence,
while printing needs `b3`. In Python use
`Study(h, CATALOG).recovery(without_origin=["museum-ledger"], case="bell")`.

## Did the catalog ever have to retract a year?

Yes. Bell's 1905 entered the catalog at event three on b1, lost support at
event four when b2 contradicted it, and returned at event seven. A curator
may need to review drafts made during that interval. These records cannot
show whether anyone saw an incorrect display, whether sources genuinely
worked independently or which year is historically true.
The Python check below finds every retraction in event order, including ones
that a comparison of the final two snapshots would miss. It requires a prior
accepted year and records the first later loss, even if the year returns.

## Check the calculation or reuse it

Review [exhibit.py](exhibit.py) before running it. It builds each prefix in memory,
compares all three saved inventories byte for byte and checks their SHA-256 pins,
the full roster, first printable dates, outages and restoration. Its
`book_collection()` shows a second project using `Projection` and `Study` directly.
It reuses the [print rule](projects/museum/questions/print.json) with new example IDs.
The publisher and reviewer both attest 1877 for Poems. This demonstration needs
no project registration. For a new collection check its source names, active versions
and roster independently before adopting a result.

```sh
mkdir -p "$HOME/.cache"
modules=$(mktemp -d "$HOME/.cache/exhibition.XXXXXXXX")
itl python --inference "$modules"
itl python --support "$modules"
python3 -I -S -B - "$modules" <<'PYTHON'
import runpy, sys
sys.path.insert(0, sys.argv[1])
runpy.run_path(".itl/exhibit.py", run_name="__main__")
PYTHON
```
