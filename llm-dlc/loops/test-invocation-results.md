# Checking the original quick selection

The [named reader](../../lib/tools/named_tests.py) reads the receipt that
the [selector](../../lib/tools/quick_tests.py) helped write. The
[exercise](../../lib/tools/test_named_tests.py) uses invented methods and
disposable attempts. It runs no proof or timing test. Two checks failed
against `bc59388245ce` in run `1347a80c1da34f929a36b5ce3f1f022e`.
Both passed after the correction in `d13a16edd7c74d24b54d8b09bd3c8e2e`.

## Tier

A method in a reached file had three short timings. The reader called it
included even when its registered tier reserved it for another run.
Vary only the registration and the simulated result. A tool method and
a proof method pending a tier change can run by default. A timing or
ordinary proof method must instead show `other tier` and its recorded
skip. An actual draw remains a selection fact even for a skipped method.

The existing selector can draw a method of another tier before the
worker applies the tier skip. Such a draw consumes part of the budget.
The selection policy and the order of those checks remain unchanged.

## Roster

An extra registration for another method omitted its file. The original
lookup raised `KeyError` when grouping file identities. With the same
malformed neighbor, the reader now returns the original method's first
pass and inclusion. A changed registration in its own file still prevents
use of a slot from a different roster.
