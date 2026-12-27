# Rebuild the result indexes at a landing

The [private reader](result_inventory.py) takes a frozen ITL Work answer and
checks it against local Git objects. It returns the complete set of index files
as bytes in memory. The collector, keeper and audit continue to use their usual
files.

## Try the example

From the checkout root with the existing Git and ITL clients, run the
[disposable example](result_inventory_lab.py). It prints aggregate measurements.
It requires no running writer, installed service, job or archive.

```sh
python3 -m jobs.result_inventory_lab
```

For a smaller example, start a second snapshot without any jobs and reopen the first
one. The two calls below use different frozen answers from the same throwaway
journal. The example supplies synthetic admission descriptors, a real landing
relay and an ITL Work journal reserved for that relay.

```sh
python3 - <<'PY'
from jobs import result_inventory as reader, result_inventory_lab as lab

with lab.history() as history:
    original = history.advance(lab.example())
    later = history.advance({"verification/results/.keep": b""})
    for frozen in (later, original):
        view = reader.project(history.root, *frozen)
        print(view["state"], view["receipts"], sorted(view["documents"]))
PY
```

The second snapshot has an empty results folder, so the first line reports
zero receipts and one root index. The earlier snapshot still gives four rows
in three files. See the [measurements and controls](../llm-dlc/loops/result-inventory-results.md).

## What the reader trusts

The caller supplies a private, isolated repository, the bytes of **one**
Work answer and a separately trusted `Pin`. The answer combines a complete
ordered event list and the value of `feed/landing-record/v1` at the same
journal head. The pin binds the repository ID, answer SHA-256, final landing
record ID and the caller's existing clearance decision. The invented example
has clearance only for its own disposable inputs. A digest cannot grant
permission or identify a hold. Never infer clearance from the presence of a
file or a commit. There is no live selection or hold lookup in this exercise.

The reader checks event sequence, recorder, input links, facts and scope against
the [landing relay](../factory/landing/landing_relay.py) and the Git record.
The history must begin at the writer baseline and end on `CommitLanded`.
A preparation or a receipt observation cannot select a tree. The landing must
follow the recorded request and checked admission for this repository.
The answer identifies the journal head, prefix, record, landing descriptor,
commit, tree, running renderer and the SHA-256 of each emitted file.

At that tree the reader discovers job names and receipts with the current
[layout](../verification/layout.py). It reads receipt bodies by object ID.
It never executes code from the selected tree or reads archive contents,
logs, kept outputs or saved indexes. Receipt observations alone lack fields
such as usage and the embedded job specification. Scanning the whole selected
tree recovers older unchanged rows and accounts for removals. The current
[row builder](records.py) orders rows by finish time, then by ID for ties.
The root lists the nonempty shards. Equal copies resolve to the flat one.

## Read the answer

| State | Meaning |
| --- | --- |
| `complete` | All derived files are available. An empty results folder produces an empty root index. |
| `absent` | The verified tree has no results folder. The file map is empty. |
| `discrepancy` | Competing copies, a malformed receipt, a mismatched ID or a receipt without its job prevented a complete answer. |
| `incomplete` | The prefix, scope or objects could not be verified, a limit was reached or a read was interrupted. |
| `held` | The selection was withheld or the writer has a control barrier outside this exercise. |

Only the first two states supply a file map. Mixed layouts and identical
duplicate copies are notes. A job can have no result. The reader checks the
receipt structure used for indexing. It does not validate all job fields,
prove execution, check kept files or replace the audit.

`compare(view, saved)` compares a separately supplied map of index bytes.
It lists missing, changed and obsolete files without removing anything.
A nested `index.json` under a result is an output. The pinned script reader
can select that name too, so a separate `nested` list flags the disagreement.
Do not use a clean comparison to decide how such files should be classified.

This version accepts one dedicated prefix of at most 64 events, with the
selected record and landing each within 64 first-parent entries of the
corresponding ref. Histories with an earlier break, an unsupported transition
or a writer control barrier need separate verification. The answer and the
writer descriptor batch each have a 4 MiB limit.

## Bound the working set

The [scale example](result_scale_lab.py) builds a disposable repository and
a separate collector fixture. The first command uses 140 receipts. The second
uses 4,860 receipts of 103,947,202 bytes in total. Run from the checkout root.
The example never starts a job.

```sh
python3 -m jobs.result_scale_lab
python3 -m jobs.result_scale_lab --target
```

Both check every output path and byte against the collector and independently
check the root, shard membership, tie order and selected fields. The examples
rebuild without saved indexes, repeat with an obsolete shard present, then
reopen the old pin. The [measurements](../llm-dlc/loops/result-scale-results.md)
explain the byte and memory counts.

| Stage | Limit |
| --- | --- |
| Tree scan | 32 MiB total, 64 KiB per entry, 32,768 specification and nested index names combined |
| Receipt census | 6,000 distinct results, 4 MiB per blob, 128 MiB total |
| Reads | Up to 512 IDs per Git request, individual receipt bodies streamed in ID order |
| Rows kept by the builder | 32 MiB of Python values, counting repeated references each time |
| Returned documents | 16 MiB in total, including UTF-8 encoding, indentation and newlines |

The census checks every size before the first receipt body. A single pass
feeds the existing builder. It keeps the index rows while fields such as
the recorded environment fall out of scope. The row charge includes keys,
values and their containers. It can vary by Python implementation. It is
one part of process memory. The reader also needs directory metadata,
the current decode, the interpreter and the output buffers.

The last Git process must finish successfully even after it supplies the
last row. Failed reads and exceeded limits return no documents. A new call
starts from the frozen selection again. Every job still needs its separate
specification. The example does not qualify the current production data.
