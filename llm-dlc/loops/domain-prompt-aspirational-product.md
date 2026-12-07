# Domain prompt template: aspirational-product

The two texts the user gave on 2026-12-02 for a queued brief's domain run (`prompt=aspirational-product`,
[`brief_queue.py`](../tools/brief_queue.py)). They are the default `aspirational` texts without the sentence about
the last few runs having gone well, which the user wants kept for briefs that prove pull requests, not for product
briefs: there it suggests that fewer changes may be needed. On 2026-12-02 the user gave these texts to every brief
then queued after `in-the-loop-promotion-design` (which has texts of its own); the default is unchanged. `{brief}`
is the brief's path as the user gave it. A run's continue message is still the user's to change mid-run, with
`single_run.py message`. The queue appends the selected domain proof instructions to both texts. This file is not itself a brief: don't run a loop on it.

## First text

Review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.

## Continue message

Continue to review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.
