# Should the writers open the earlier reviews?

Start at **0680**. The three readers said NO on the first edit after the author opened the earlier readings. They all said YES on the next submission. The manuscript was identical.

Run from the repository root with Python 3.11 or later.

```sh
study=loops/pelican-swarm-benchmark/petition-study
python3 "$study/quick.py"
python3 "$study/review.py" --out "$HOME/pelican-petition"
```

Open **petition.html** in that new folder. Neither command needs a model
client. For a smaller handoff copy just **quick.py**, **petition.csv**
and **selection.json** together. Give the first command a story number
to check any of the original 1,000. The full reader verifies the selection
and reconstructs the chain of observations.

## What changed in the inputs?

Each of the ten original writing rooms produced 100 whole manuscripts.
The [plan](petition-study/plan.md) follows the same 100 crews as
[Treaty](treaty.md). It reopens their last debate without outside advice,
immediately before the final ballot. Two earlier blind readings of that
manuscript are on file. Critic and defender independently argue for
opening or skipping the pair. The author rules after reading both petitions.

* **Sealed** keeps the two opinions out of the debate.
* **Author’s choice** supplies both decisions and their reasons if the
  author requested them. A skip or unclear answer gives both branches
  identical opening requests. Follow **What changed in the opening
  requests?** to the exact ordered inputs and their sizes.

On each branch the critic and defender bargain over events, a peer
mediates their dispute, the author rewrites the entire story and both
workers test the bargain. Everyone does this twice. A third debate
requires two MORE votes. Afterward a blind preference ballot compares
both endpoints with the untouched version. Supervisors question a
worker on the record before referring candidates for higher review.
A supervisor’s recommendation and executive advice have no publishing
authority.

Three other Luna seats read the starting version and every submission
against the same objection. The verifier checks their prepared initial
inputs, including equality on identical text. Neither the debates nor
the supervisor get these fresh readings. The public record discloses
choices, equality within a story and literal checks. A text number
denotes the entire manuscript, including punctuation. Changed spread
numbers use word comparisons and require twelve nonempty spreads on
both versions. Reader judgments can vary even on the same text. The
recorder cannot establish delivery, provider state or a child's response.

## Try another reading

In **Compare blind votes on every version**, find a text that received
different verdicts. Try **Unanimous verdict** to keep splits unresolved.
Click an individual YES or NO to see the reader, turn, check and sources.
Try **Same opening, different edits** and **Identical edits, conflicting
votes**. Both shortcuts search beyond the current filters. The
**Interpretations** panel gives two reviewers’ accounts and citations.

Choose **Ask a reviewer**. Save the question and give it to a collaborator
with this inventory. **Open question** restores the view. You can instead
save an assessment draft and compare it with one already on file. Review
your own words before sharing. Only the comparison filters enter the
assessment. Search, example choice and replay controls affect navigation.

```sh
python3 "$study/review.py" --drafts "$study/investigator.json" "$HOME/assessment-story-0680.json" \
  --out "$HOME/pelican-discussion"
```

## Change three conditions

Let either worker grant access, let either demand more work and allow
a fourth debate. Keep both earlier petitions and the author's decision
on record. Inspect the first unsupported step on each branch.

```sh
python3 "$study/review.py" --story 680 --access either --rule either --cap 4
```

Changing the disclosure needs a fresh opening argument on the author's
branch. A shorter debate can need a new ballot. An extension needs new
worker replies. The simulation can reuse decisions only until the first
such change. **policies.json** contains the counts for all 60 settings.

## Did one reader change their mind?

From the study directory use the [repeat query](../../engine/python/inference.md#did-the-same-input-get-different-answers).
Keep the story in the key because text numbers restart within each story.

```python
from review import load, view
h, data = load()
q = dict(view.REPEATS, by=["story","identity","reader"])
w = h.watch_repeats(**q)
print(w.summary())
left, right = w.summary()["first_change"]
print(h.compare(left, right))
print(w.case({k:h[left]["facts"][k] for k in q["by"]}))
```

Remove `reader` to count disagreements across seats as well. **challenge.py**
checks whether the comparison survives requiring one consistent vote
per seat on each text through round two. It repeats the inquiry on the
Java factory’s Pool history. **check.py** withholds a verdict, restores
it and adds a late gap on a separate projection. Give it an installed
binary to check paths and pair counts. **scale.py** uses explicitly
synthetic copies of the first two rounds to test larger inventories.

```sh
python3 challenge.py
python3 check.py --binary /path/to/itl
python3 scale.py --copies 834
```

## Private reconstruction

With the directories and variables from [Treaty](treaty.md#private-reconstruction),
set `record` to the recording directory containing **petition/**.
The command checks all 13 stages and writes **private.html** with the
manuscripts and arguments. Keep that page and the original calls private.

```bash
sources=(--treaty "$trial/treaty" "${inputs[@]}")
python3 "$loop/petition_review.py" --root "$record" --pin 96a7fc17bd36c3f0d70ed51838ddd328f77de2182ce1081a92563845a738d989 "${sources[@]}" --out "$work/checked-petition"
```

Only the following command starts model calls. Use a new private
directory, the original kit and authorized clients. It inherits the
assignment, start number, one-hour deadline and credit field to match
the earlier blind requests. The 1,000-seat roster supplies 475 Luna
workers, 40 supervisors, four Sol heads and one Astra executive here.
The recording has a new run ID and lock. Use its lock file SHA-256 in
place of the recording pin above when checking it.

```bash
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=2000% -p CPUWeight=40 -- timeout 3720 python3 "$loop/petition.py" --root "$work/new-petition" --kit "$kit" --workers 176 --pin 4c8b657c63f665e7d9590d11110b1f2cf1138e6eb42a01e5cae9f1de0465645c "${sources[@]}"
```
