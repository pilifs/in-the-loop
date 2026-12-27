# Recover result indexes from receipts at one landing

The [offline reader](../../jobs/result-inventory.md) and its
[tests](../../jobs/test_result_inventory.py) use only disposable Git stores and
a dedicated ITL Work journal. The frozen examples use invented writer descriptors
and the existing landing relay. The code under test reads the selected revision
as data. The running renderer is identified separately.

```sh
python3 -m jobs.result_inventory_lab
python3 lib/tools/test_costs.py run jobs/test_result_inventory.py --dry-run
python3 lib/tools/test_costs.py run jobs/test_result_inventory.py
python3 lib/tools/replay.py run result-inventory
```

## A fixed local sample

One run on the [invented sample](../../jobs/result_inventory_lab.py) read 140
distinct receipts totalling 83,317 bytes. The root and 36 shard files occupied
86,056 bytes. The projection took 0.046 seconds after fixture setup. The Python
process reached 31,536 KiB peak RSS and its largest child 31,280 KiB on Linux.
The memory figures include setup and are separate high-water marks.
These numbers describe the small sample. No live journal, historical private
data or production-scale run was needed.

## What the checks distinguish

- A four-row fixture matched an independent row list and the collector's
  computed files byte for byte. This includes tied times, a null finish,
  Unicode, first and second formats, mixed layouts and an identical duplicate.
  One receipt predates the first relay event and one specification has no result.
- Withholding every index made no difference. A stale index still claimed a pass
  after the receipt changed to failed. The existing audit reported the stale row.
  At the clean pin the [script reader](../../jobs/script_inventory.py) agreed on
  job reference, last passing source and replay check. Reopening that pin after
  the change recovered the earlier answer.
- An older finish arriving late moved into its proper place. Removing the last
  receipt of a day dropped that shard from the computed set. A left-over file
  was classified separately. No index file was deleted.
- The layout ignores nested receipt names. The pinned script reader would
  request an output named `index.json` by suffix. The control recorded the
  requested paths without opening the output. The
  [saved comparison](../../replays/result-inventory/stale.json) keeps that
  disagreement separate from missing, stale and obsolete generated files.
- Wrong scope, repeated or reversed events, private revisions, withheld selections,
  missing blobs, invalid receipts and interrupted batches cannot replace a
  verified answer with a partial or empty set. An absent folder and an empty
  folder give different verified answers.

## Before removing index production

The [keeper and collector](../../jobs/pipeline.py) still need their working-copy
and staged comparisons, including interrupted collection and leftover indexes.
The [audit](../../jobs/audit.py) must still distinguish a stale or missing saved row
from an unavailable receipt and preserve its existing notes and gaps.
[Held-line recovery](../../factory/landing/held_line.py) needs an approved
replacement boundary. The [job rehearsal](../../factory/services/dark_jobs.py)
reads declared shards in revision order. The
[viewer](../../llm-dlc/tools/viewer_snapshot/job_history.py) still needs historical
paths, provenance and partial-data warnings. None of those consumers was switched.
The script comparison used the existing pinned lookup only. Its nested-path
disagreement remains open. A live selection, longer histories, operating cost
and a change to the disclosure or retention rules need separate decisions.
