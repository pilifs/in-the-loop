# One current inventory per comparison

The [record comparison](../../lib/tools/guard_evidence.py) asks about each
record separately. Its [guard checks](../../lib/tools/guard_links.py) share
the first read and decode of the working inventory. A failed read produces
the same diagnostic for each affected selector. Even a JSON null is read
only once. The comparison releases this input before checking the pinned
revision. Nothing persists between requests.

## Measurement

The original reader at `cec03964b677` and its replacement saw invented
records, sources, revision bytes and attempts. The synthetic inventory held
the requested registrations and 6,750 unrelated rows with padding to
2,906,430 bytes. One test file supplied the guards. The six records had
1, 3, 1, 2, 2 and 2 links, with a selector shared by the first two. The
last row repeated that shape four times with distinct records.

| Records | Current decodes before → after | Current bytes before → after | Pinned decodes | Median ms before → after | Peak Python bytes before → after |
|---|---|---|---|---|---|
| 1 | 1 → 1 | 2,906,430 → 2,906,430 | 1 → 1 | 22.27 → 22.21 | 10,324,602 → 10,324,602 |
| 6 | 6 → 1 | 17,438,580 → 2,906,430 | 1 → 1 | 65.23 → 29.43 | 10,354,517 → 10,361,250 |
| 24 | 24 → 1 | 69,754,320 → 2,906,430 | 1 → 1 | 236.45 → 62.37 | 10,453,795 → 10,489,944 |

The probe counted reads by path and decodes by byte object identity. It
timed three separate calls per shape and measured Python allocations with
`tracemalloc` on a fourth. These are local measurements on synthetic data.
The stable saving is the removal of repeated reads and decodes.

## Checks

All 16 pairs agreed on short and full text, structured results and exit
status. They include repeated IDs, shared selectors, a missing neighbor,
an unrelated bad marker, a stale tree and an unavailable receipt. A tier
edit and its reversal were visible on the next calls. The tier conflict
still triggered the independent per-link checks of the historical inventory.

Requests for only missing, guardless or replay records did no inventory
work. With a damaged or missing working file the six records kept all
eleven diagnostics. A replay beside them remained independent. The
[inventory test](../../lib/tools/test_guard_evidence.py) also checks
that the first working read is shared and the next comparison starts fresh.
