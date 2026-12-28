# Related review lessons

Review of 93a8585edf6f identified four gaps in the [related view](../../lib/tools/review_lessons.py).

## Broad words

Two generic words produced suggestions in 250 of 400 sampled pairs in review. A vague question about a test file recommended another record for the words something and wrong.

Two common terms alone need more context before recommending a lesson.

## Other accounts

A copy of the exact path match appeared in the structured answer but disappeared from the short view. Using the original record as a reference lost the same notice.

Related accounts belonging to a direct match or a reference must remain discoverable.

## Damaged gap

A numeric gap in an otherwise readable record raised TypeError in the short related answer.

A malformed optional display field must leave a visible incomplete answer.

## Self reference

A duplicateOf link from a record to itself left the reader reporting a complete register.

A link identifying a separate record must resolve to a different record.

## Check the corrections

In run de29ea3e576344eb89a535c9bc530ffd, the four [regression tests](../../lib/tools/test_review_lessons.py)
failed on the original implementation. A pair of frequent terms suggested all 25 candidate records,
the short answer lost the copy, a numeric gap crashed the reader and a self reference went unnoticed.
In cc20401fd47c41deb7e6a398aaa8ec62 all four passed. One distinctive term in a pair can still
help. A second exact record stays visible beside an invalid one. Linked accounts are visible in the
short view and neither a self reference nor a missing target establishes an additional account.

The expanded controls in 2fdd42e000b24b9ca2356e38cef2b896 also check shared evidence and a
correction pointing in the other direction. A shared page and revision can describe independent
symptoms. The reader flags this overlap without counting or merging the failures on that basis.
