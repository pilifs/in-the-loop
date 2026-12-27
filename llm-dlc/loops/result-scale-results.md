# Rebuild private job indexes with a bounded working set

The [scale example](../../jobs/result-inventory.md#bound-the-working-set)
uses invented v1 specifications and receipts in disposable stores. The two
runs used the same [ITL selection](result-inventory-results.md), receipt
checks, layout and [collector row builder](../../jobs/records.py).

| Measurement | Small | Largest complete |
| --- | ---: | ---: |
| Distinct receipts and separate specifications | 140 | 4,860 |
| Input receipt bytes | 3,145,728 | 103,947,202 |
| Largest receipt in bytes | 1,048,576 | 4,194,303 |
| Size queries and body batches per projection | 1 each | 10 each |
| Verified receipt bodies per projection | 140 | 4,860 |
| Bytes charged to retained rows | 317,476 | 11,020,951 |
| Root and daily documents | 35 | 35 |
| Output bytes | 82,211 | 2,732,506 |
| First projection, seconds | 0.079 | 1.096 |
| Python peak RSS through first projection, KiB | 63,860 | 79,620 |
| Largest child peak RSS through first projection, KiB | 63,860 | 79,620 |
| Python peak RSS after collector and repeat checks, KiB | 63,860 | 171,160 |
| Logical bytes in disposable files before reading | 3,467,922 | 111,529,819 |
| Net scratch file growth during reading, bytes | 0 | 0 |

On Linux the following commands gave each example a fresh process with a
nine-second deadline and an address-space cap of 768 MiB per process.
The time in the table excludes creating the Git and Work fixtures and
running the comparison. Peak RSS includes setup. Child peaks are separate.
File sizes include the scratch copy for the collector, Git objects and
the disposable journal. The reader writes no scratch files. The file counts
exclude filesystem overhead and transient Git internals.

```sh
timeout -s INT -k 1s 9s prlimit --as=805306368 -- python3 -m jobs.result_scale_lab
timeout -s INT -k 1s 9s prlimit --as=805306368 -- python3 -m jobs.result_scale_lab --target
```

An earlier run reached the deadline during a repeat read. Using 512 IDs
per page and faster compression without deltas for the disposable fixture
let the whole comparison finish under the same limit.

## What was verified

For both sizes all 35 paths and their bytes matched the collector's
computation on the same inputs. A separate calculation checked flat and
34 dated groups, tied finish times, non-ASCII titles, source, status,
receipt path, memory and step time. A later snapshot added an obsolete
shard. Both that snapshot and the earlier pin gave the original file set.
The largest result puts its extra bytes in an environment field. All
sizes reflect these invented records, whose indexed fields can differ
substantially from real ones.

The [limit tests](../../jobs/test_result_scale.py) use small thresholds
to cross each boundary. They withhold a specification, change an ID, damage
the last page and interrupt Git after the final blob. No partial set is
returned. A clean retry matches an uninterrupted read.

The 128 MiB work limit covers the target with about 29 MiB to spare. The
measured row charge fits within 32 MiB and the encoded files fit within
16 MiB. The limits still reject larger retained values or expanded output
even when total input fits. In particular, the earlier observation of 23
receipts without a separate specification remains a reason to refuse the
actual repository set. No live data was read and no reader was switched.
