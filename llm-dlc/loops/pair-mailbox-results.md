# Checking the Pairs mailbox contract

## Review of the first comparison

On `3e9a72b9518cc1bbaf278c7f73b2c80c4c2d6d8c`, review found two mistakes
in the offline round comparison. A worker's stop and return did not wake
the reviewer. Also, one open seat before its partner joins or after its
partner closes was reported as an incomplete observation even when the
journal was complete and there was no handoff awaiting review.

Both [comparison tests](../../factory/test_pair_mailbox.py) failed on
that implementation in `1942dd1626d840768d3b0115f887a58d`. They passed
alongside the other six quick tests in `d14360970f6949db893bf02547d1ab7b`.
The three native comparisons had already run and were now excluded by
the time filter.

The tests follow both editors across stop and start. A predecessor's
stop cannot signal a return, and a later work report clears a stop.
They also distinguish a verified solo seat with no handoff from a
handoff without a reviewer. These comparisons use invented histories
and make no changes to the desk, trusted reader or live behavior.
