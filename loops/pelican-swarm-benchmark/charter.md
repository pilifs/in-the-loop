# Would the crew change its vote?

Start with story **0086**. A critic voted for the rewrite, a
defender for the incumbent. On **Marks**, the mediator saw six
verdicts and broke the tie for the incumbent. On **Notes**, the
mediator also saw the six reasons and broke the tie for the rewrite.
Only the incumbent earned two favorable majorities on the same
objection. Try **0131** next. The two mediators gave the same
recommendations as on 0086. Each voted against their own memo.

## See the evidence

Run from the repository root with Python 3.11 or later. These steps
work offline. The first command needs only **quick.py**, **charter.csv**
and **selection.json** in the same folder. Numbers in parentheses are
table lines. An A points to the earlier [Accord](accord.md) table.
Try any number from 1 to 1,000, including unselected stories.

```sh
study=loops/pelican-swarm-benchmark/charter-study
python3 "$study/quick.py"
python3 "$study/review.py" --out "$HOME/pelican-charter"
```

Open **charter.html** in the new directory. Click **Which six verdicts
reached the mediator?** and then either advice button. Inspect the
six inputs that differ. Follow a critic's vote. Their only new source
is the memo. Under **Rewrite 1**, check how the crew voted after
negotiating a full rewrite. Each manuscript has two panels of three
outside readings, including those set aside. Select **Finalists** to
inspect the three-way preference ballot and the supervisor's question.

**Challenge the decision** includes cases where both panels favored
the rejected submission. Compare **0718** with **0901**. On the first
story both crews discarded the only book with two favorable majorities.
On the second, both crews kept it despite opposing recommendations.
**0848** shows how even a change of submission can leave the words
untouched. Try the identical-text filter.

## Work together

Use **Open question** to import [question.json](charter-study/question.json).
Choose **Swap views** to see both memos. To send your own comparison,
choose **Pin turn** under a contribution, then select a second turn.
For two Charter turns the page shows the first changed input,
the width of each remaining interval and the shared ending. The
interval can include unchanged entries. **Ask a reviewer** saves
both views and your question, excluding search text and manuscript
content. Review your own words before sharing. The public page and
the private page use the same references.

A recipient can recompute either comparison without the page. The
answer includes the scope, actual population counts, whether each
story is inside its scope, the input records and any selected policy
paths. The examples list is a navigation aid. Only the page checks
its membership. The question text is untrusted data. The answer
identifies the file by digest and makes no claim about its author.

```sh
python3 "$study/review.py" --question "$study/question.json"
python3 "$study/review.py" --question "$study/question.json" --binary core/engine/target/release/itl
python3 "$study/review.py" --drafts "$study/investigator.json" "$study/independent.json"
```

The optional binary compares direct links from the pinned turn to
the selected turn. For the sample, look at the first input of each
changed interval. Both name the same report. Its label changes from
choice to review. In the question dialog you can also record an
interpretation, a challenge and a proposed experiment. Export an
assessment draft to cite both turns under the current comparison,
then use two such drafts with `--drafts`. In **Interpretations** try
**Use this comparison** for each reviewer.

## Change the decisions

```sh
python3 "$study/review.py" --story 86 --keep both --rule either --cap 3
python3 "$study/challenge.py"
python3 "$study/check.py" --binary core/engine/target/release/itl
python3 "$study/scale.py" --binary core/engine/target/release/itl
```

The [plan](charter-study/plan.md) fixes a common start after the
second three votes on the Vote path in Accord. Both branches get a
memo and a new vote. The mediator writes the memo before seeing the
two peer replies and casts the third vote afterward. Two KEEP votes
retain the incumbent. Other results advance the proposal. Every crew
then negotiates a whole rewrite, debates both sides, votes again and
polls two workers. Two MORE votes open one last round. The shuffled
ballot compares the prior winner and both endpoints without reasons.
An unclear vote advances slot one. Only then do supervisors, heads
and the executive get involved. Their decisions are advice.

* **Keep** changes the vote rule at reopening and at every rewrite
  on both paths. The majority includes the mediator. Either and both
  consider the two peers alone.
* **Rule** changes which workers can require another debate.
* **Cap** limits the number of new rewrites. Raising it can expose
  calls nobody made.

A different vote can require a new challenge or two new responses
even when the words match. Stopping early calls for a fresh ballot.
An unsupported path gets no invented response, ballot or ruling.
The full run emits **policies.json** with 72 settings, **history.jsonl**
and **discussion.json**. The check withholds a reading, restores it
and adds a late duplicate. The scale command compares each new
single-story prompt with earlier prompts for that story, using both
grouped and streamed comparisons. Shared multistory turns stay out.

## Ask another question in Python

From the study directory, find every memo that shared wording with
any outside reason. Look for overlaps on Marks too. Then check
whether the same phrase appeared again after the memo.

```python
from review import load

h, data = load()
for row in h.search("charter-phrase", "matched", "eq", True).answer()["matches"]:
    f = h[row]["facts"]
    if f["action"] == "memo" or f["shared"]:
        print(f["story"], f["arm"], f["action"], f["ids"], f["shared"])
```

**charter.csv** carries the [Accord columns](accord.md#read-a-vote-in-context)
and an overlap column. The private checker assigns a story-local number
to each distinct sequence of three words in a retained reason absent
from the other ledger entries and verdicts at the memo. Words are
case-folded. Sequences stop at field and spread boundaries. It records
the vocabulary size followed by matched number/mask pairs. Bits 0–2
denote sources among the three incumbent reports, bits 3–5 among the
three proposal reports. The match uses choice and retained reason on
worker turns, manuscript only on edits. The assignment and task text
are outside the exclusion set. A match can be coincidence and a
paraphrase can escape the test.

Ballot identities number exact text within each story, starting with
incumbent and proposal followed by the Marks and Notes rewrites in
order. Matching IDs do not merge submissions. The earlier panels are
the original three judgments per submission. On new rewrites both
panels were dispatched together in shuffled order. First and repeat
name designated sets, regardless of completion order. All new grades
stay out of worker and senior prompts. Reversal always compares the
reopened vote with the earlier winner, even under a later filter.

## Private reconstruction

Follow the [Accord setup](accord.md#verify-a-private-recording) for
the earlier inputs. With the new recording under **charter/** in
`trial`, recheck the private calls and create a page with writing
and reasons. Keep this output local.

```bash
chain=(--accord "$experiment/accord" "${prior[@]}")
python3 "$loop/charter_review.py" --root "$trial" --pin 9343c3bd662179157b1d93cee9c2ee45d7834d9a6fe6915681243f1b7ff7f333 "${chain[@]}" --out "$work/checked-charter"
```

Only the following command starts live work. It needs the authorized
accounts, original kit, pinned history and a fresh private directory.
Use the resulting lock's SHA-256 for a new private reconstruction.
The 1,000-seat roster is inherited. This continuation uses the active
seats from Accord and leaves the interrupted provider trial closed.

```bash
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=2000% -p CPUWeight=40 -- timeout 3720 python3 "$loop/charter.py" --root "$work/new-charter" --kit "$kit" --workers 176 --pin 344d4036033de8a04ca94eaf59a6e2c3d58730a40219a3b7b71521cde5f5be81 "${chain[@]}"
```
