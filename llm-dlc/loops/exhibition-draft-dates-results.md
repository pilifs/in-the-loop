# Which draft dates are worth recovering?

The [local exhibition reader](../../.itl/examples/exhibition/dates.md)
checks [ten invented drafts](../../.itl/examples/exhibition/dates.json).
Run it and both checks at the source checkout root with Python 3.11 or later.

```sh
python3 -I -S -B .itl/examples/exhibition/draft_dates.py
python3 -I -S -B .itl/tests/verify_draft_dates.py
python3 -I -S -B .itl/tests/verify_catalog_drafts.py
```

Bell 1905 qualifies for the catalog at events 3 and 7. Between them,
`b1` and `b2` disagree until `b3` replaces `b2`. The [date check](../../.itl/tests/verify_draft_dates.py)
tries all 127 nonempty subsets of the seven events. Swapping E's two
dates with F's five preserves the totals and moves the request for a date
to check the original claim. Both editors still need a date to assert
continuous support. With only 3 and 4 possible, continuity already fails.

The same check follows a shorter invented ledger to a final disagreement,
compares two records with one origin, separates an unreadable year from
a missing record and rejects invalid inputs. The [earlier check](../../.itl/tests/verify_catalog_drafts.py)
reproduces the four original decisions and verifies the saved inventories
at 5, 6 and 7 against their bytes and pins. The records show support under
the two rules. Readership, comprehension and demand remain untested.
