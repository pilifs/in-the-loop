# Checking the dates of four exhibition drafts

The [draft exercise](../../.itl/examples/exhibition/drafts.md) starts
from a catalog sentence shared by three invented drafts. The reader
can inspect the [seven events](../../.itl/examples/exhibition/labels.json)
before opening the answer.

Run the [check](../../.itl/tests/verify_catalog_drafts.py) from the
checkout root with Python 3.11 or later.

```sh
python3 -I -S -B .itl/tests/verify_catalog_drafts.py
```

The catalog supported Bell's 1905 after event 3. The sentence written
after 4 needs a correction because the ledger then disagreed with the
maker index. The undated copy needs its exact cutoff. The correction
at 7 makes the current date eligible without changing the earlier
decisions. Atlas already had two named origins at 6.

The check uses the original snapshot bytes and pins for events 5–7.
An in-memory exchange of events 4 and 5 leaves the decisions at all
three saved cutoffs and the single retraction intact. The loss moves
to 5, so either possible draft date now qualifies. Comparing only the
saved cutoffs would miss that difference. No reader trial was run.
