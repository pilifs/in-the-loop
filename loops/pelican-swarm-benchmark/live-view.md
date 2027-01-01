# Review one Pelican workshop

A peer can send just an edit or send the reason too. When a writer says they adopted it,
what actually appears in their reply? Open the production locally with Python 3.11 or later.
Use a private directory outside the checkout and a new HTML filename.

```sh
# WORK holds the press directory from the live workshop.
python3 loops/pelican-swarm-benchmark/workshop.py "$WORK/press" --browse "$WORK/review.html"
```

Open `review.html` in a browser. The file contains private decision text, identifiers,
costs and fingerprints. It works offline. It makes no model calls.

## Try one disagreement

1. In **Authors’ replies**, choose an **Edit** count in the **with reason** row.
   The table covers the entire workshop. A cell opens the selection behind that count.
2. Choose **Compare pitch**. Read this worker’s original pitch beside their response.
   The peer review appears under **Earlier inputs**. A **choice + reason** link names
   both fields. A **choice** link carries only the recommendation.
3. Check whether a specific proposed edit survives. An author can label a response
   EDIT and still change the proposed solution. Follow **Later links** to see which
   other calls used fields from the response. A retry records a failed attempt.
4. Try **choice only** with the same spread and requested model. These are different
   assignments. The comparison cannot tell you how the same worker would have
   responded to the other handoff on the same pitch.
5. Open **Excluded** to find the first mismatch for a call. **Unknown** holds calls
   without the evidence to settle the filter. **Find in list** narrows the current
   group by ID, agent, role, choice, reason, alternative or error. Use **Reset** to
   clear all filters and the pinned call.

**Pin to compare** keeps a call in view when you follow links or change a filter.
The comparison counts distinct pairs of parent ID and field. The fingerprints
compare the recorded client input and returned answer. The reader cannot see the
request inside a provider or tell which input influenced an author.

## Ask someone else to check

Choose **Share question** and copy the fragment. A second reviewer with the same
private file can append the fragment beginning with `#v1.` to their file address.
They see the same filters, group, selected call and pinned comparison. A different
event digest triggers a warning. The fragment contains the digest of `events.jsonl`
and numerical positions. Keep it within the review team. Local search text stays
out of the fragment. The page never sends anything to another reviewer.

Use **Source, usage and fingerprints** to cite the event line and hashes. A book’s
displayed choice is its title. The press caps displayed choices at 800 characters
and reasons and rejected alternatives at 700. The response table uses the first
word KEEP, EDIT or OTHER, ignoring case and leading whitespace. Every other successful
response falls under **Unclear**. Failed calls stay available under **Which calls
failed?** Costs cover only the calls that reported a dollar amount.

For deeper checks, see the [production reader](../../projects/pelican-swarm-benchmark/press_history.py) and the
[Python inference guide](../../engine/python/inference.md). Return to the
[workshop instructions](README.md#run-the-live-workshop) for the assignment and limits.
