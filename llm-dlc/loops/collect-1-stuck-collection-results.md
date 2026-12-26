# Results come out of the checkout again

Round collect-1, 26 December 2026.

## The collector's own field

`_complete()` in [`jobs/held_back.py`](../../jobs/held_back.py) decides whether the staged copy of a result has all that the
checkout has of it. Only then may the result come out of the checkout. It compared the two receipts field by field and left out three
fields that the collector writes. It forgot the fourth, `collected`. The runner leaves that field empty in every staged receipt, and
the collector fills it in. So every staged copy counted as incomplete, and since `d7735a388c0f` no real result could come out.

No collection could go on once a held result was in the checkout, or once the line had changed a file that an uncommitted result
changes too. Nothing was lost, because the removal checks everything before it writes.

The tests didn't notice because their staged receipts were written by hand, without that field.

## What changed

- `collected` is left out of the comparison like the other three. The digest in it still has to be the one of the staged receipt.
- Every other field has to be the same in both. Before, only the checksum that a finished collect saves told of a field that was added in
  the checkout's receipt, or of an empty one that was gone.
- In the new tests, `RealReceipts` in [`test_held_back.py`](../tools/test_held_back.py), the runner's own code writes the staged receipt
  and the collector the other one. The older tests' receipts now have the empty field as well.

A result still stays in the checkout if another field differs, if the digest is of another staged receipt, or if a file is missing in
the staged copy. Each has a test. The comparison is the only place in `held_back.py` that holds a staged receipt against a collected one.

## How it was checked

- The first test fails on `cc0baf23dfb3` and on `d7735a388c0f` with “its staged copy isn't complete”, and passes with the repair.
- Twelve deliberate faults in the comparison are all noticed.
- Ten made-up jobs went through the real `submit`, `run` and `collect` in a throwaway repository: passed and failed ones, both job
  formats, an output that wasn't applied, one that Git ignores, one that two jobs wrote, long diffs, and an error of the pipeline itself.
  The two receipts differed in no field but the four. After three collections, the last of them cut off, all ten came out and the
  checkout was as before. With one result held, only that one stayed out.

The slower tests of `test_held_back.py` haven't run on this revision.
