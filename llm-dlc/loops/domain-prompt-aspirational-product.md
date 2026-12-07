# Domain prompt template: aspirational-product

The two texts the user gave on 2026-12-02 for a queued brief's domain run (`prompt=aspirational-product`,
[`brief_queue.py`](../tools/brief_queue.py)). They are the default `aspirational` texts without the sentence about
the last few runs having gone well, which the user wants kept for briefs that prove pull requests, not for product
briefs: there it suggests that fewer changes may be needed. On 2026-12-02 the user gave these texts to every brief
then queued after `in-the-loop-promotion-design` (which has texts of its own); the default is unchanged. `{brief}`
is the brief's path as the user gave it. A run's continue message is still the user's to change mid-run, with
`single_run.py message`. This file is not itself a brief: don't run a loop on it.

## First text

Review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.

Own the product domain work in this session, including the proofs used to develop and evaluate the product. If the brief describes a parent and workers, take on their domain tasks yourself. Complete every requested step and choose the order. For example, register a claim and its control, submit the proof job, and use the wait to improve the checker or prepare another case. Use the returned evidence to revise the product and finish the review. Keep the current claim, job IDs and next decision in the case or brief notes so you can continue after compaction. Use the established brief-writing and setup handoffs when those phases are called for. If an acceptance criterion specifically requires a separate evaluator or a sealed round, surface that requirement before treating it as satisfied.

## Continue message

Continue to review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.

Keep ownership of the product implementation, proofs and evaluation in this domain session. Resume from the committed notes and job receipts. For example, while a control runs, work on another ready obligation, then bring both results into the review. Use your judgment about sequencing and finish every requested step. Preserve the brief-writing and setup handoffs. Surface any requirement for a separate evaluator or sealed round.
