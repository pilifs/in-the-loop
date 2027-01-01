# Should the writers keep their draft?

Open **0088**. Both paths took the same rewrite. The same critic
then voted DONE on Adopt and MORE on Vote. Inspect the inputs.
The outside verdicts split on the next two manuscripts even though
the crew accepted both proposals. Try **0472** for a veto that kept
a favorable reading and **0736** for the opposite case.
On 0736, select Final drafts to see all three readers reverse their
verdict on the very same text.

Use Python 3.11 or later from the repository root. Neither command makes
model calls. For a fast handoff, **quick.py**, **selection.json** and
**accord.csv** work on their own. Supply any story number from 1 to
1,000 to see its status. The full reader also checks the selection and
replays the dispatch history.

```sh
study=loops/pelican-swarm-benchmark/accord-study
python3 "$study/quick.py"
python3 "$study/review.py" --out "$HOME/pelican-accord"
```

Open **accord.html** in the new folder. Try **Who argued for each draft?**
or open **Trace the arguments** under a proposal. Follow a worker vote
to its task, ordered inputs and literal check. **Examples** includes
cases outside the comparison and cases where the same input received
different answers. **Compare blind votes on every version** includes
rejected texts. **Repeat majority** compares fresh endpoint readings.

## Read a vote in context

All 100 crews returned to their first [Petition](petition.md) Choice
proposal. Each side first had an advocate. The critic and defender saw
both arguments and voted separately, then the mediator saw both votes.
Adopt always took the proposal. Vote kept the incumbent with at least
two explicit KEEP votes. Each crew negotiated another whole book.
Two MORE votes after round two opened one more round on that path.
Only after both paths stopped could a supervisor question a worker.

Three outside seats judged the starting draft and every proposal against
the same objection. Count the readings on the draft advanced. Keeping
the same submission carries its grades forward. Taking a proposal
receives that proposal's readings, even when it is an exact copy. Both
endpoints received fresh readings from the same seats. No new grade
went back into the worker discussion, preference ballot or panel.
A favorable majority concerns one objection. A ballot compares three
anonymous manuscripts, including duplicate texts. Neither was a
publication decision. See [the plan](accord-study/plan.md).

The public table keeps the [Petition columns](petition.md) and adds
`paired`. In aligned worker calls its four bits indicate equality of
initial client bytes, client bytes on the successful attempt, parsed
choice and retained reason, in that order. A 1 means equal. A dash
means no paired comparison. Reasons in a handoff are limited to 700
characters. Two different contribution IDs can carry the same words.
The `identities` field on each ballot numbers exact manuscript strings
in order of first occurrence among the base, shared proposal, later
Adopt proposals and later Vote proposals. Compare numbers within one
story. Private verification establishes these equalities. Offline
recipients can check consistency and paths but cannot inspect withheld
bytes or establish provider delivery.

## Change the question

**Ask a reviewer** saves a question with the exact inventory, filters,
turn and replay settings for **Open question**. Check your own words
before sharing. To return a different conclusion, export an assessment
draft from that dialog. Use two such drafts to reproduce both readings
with the same inventory. Compare the recorded rule with other settings
without filling in later decisions.

```sh
cd loops/pelican-swarm-benchmark/accord-study
python3 review.py --drafts investigator.json independent.json
python3 review.py --story 88 --keep both --rule either --cap 4
python3 choices.py
python3 challenge.py
python3 check.py --binary ../../../core/engine/target/release/itl
python3 scale.py --copies 5000
```

**Keep** changes the Vote path only. The majority includes the mediator.
Either and both count just critic and defender. **Rule** changes who
can reopen debate after the second round. **Cap** limits the number
of rounds. Changing the source that advances requires new worker
responses even if the text is identical. Stopping early calls for
new endpoint readings and a new ballot. Extending the debate calls
for a new challenge. The 72 settings in **policies.json** report how
far the existing replies go under each rule.

**choices.py** uses just the small handoff and asks how often a
different second vote would select an already judged manuscript.
Change the first vote and a different handoff may block that question.
It also allows one consistent YES or NO per reader on repeated copies
of one text. A divided or unclear reader can go either way. The range
counts possible net YES outcomes relative to Adopt, with no likelihood
assigned to any of them. Third rounds and later rereads stay outside
the calculation.

**challenge.py** separates different proposals from different veto
decisions and asks a related question on the Commons Pool history.
**check.py** compares a small reconstruction to the full one, removes
and restores an observation, and adds a late duplicate. Supply a built
binary for native route checks. **scale.py** measures explicitly
synthetic copies of paired readings, sharded by complete cases.

From the study directory use Python to ask when the workers themselves
changed their minds after the *same* proposal advanced. Each arm's
numbers label equality within just that pair. In a cell, the first
list compares successful inputs, the second shows actual replies and
the third compares retained reasons. Open a case to see its source IDs.

```python
from review import load, view

h, data = load()
q = dict(view.PAIRS, where={"round": 1, "first_keep": False})
watch = h.watch_patterns(**q)
for row in watch.sensitivity(["code", "reason"])["cells"]:
    print(row["values"], row["cases"], row["example"])
    if len(set(row["values"][1])) > 1:
        print(watch.case(row["example"]))
```

For a new application replace the observations and measurements in the
[standard Python reader](../../core/engine/python/inference.md#would-another-measurement-reverse-the-comparison).
The engine follows recorded dependencies. The Pelican scheduler owns
worker selection, decision rules, request preparation and dispatch.

## Verify a private recording

Use the directories and variables in [Petition](petition.md#private-reconstruction).
Let `record` contain the earlier **petition/** folder and `experiment`
contain **accord/**. The command below checks the whole chain and
produces a private page with actual manuscripts and arguments. Keep
that page, the original attempts and the private inventory local.

```bash
prior=(--petition "$record/petition" "${sources[@]}")
python3 "$loop/accord_review.py" --root "$experiment" --pin 344d4036033de8a04ca94eaf59a6e2c3d58730a40219a3b7b71521cde5f5be81 "${prior[@]}" --out "$work/checked-accord"
```

Only the next command starts live calls. It requires authorization, the
original kit, the pinned earlier history and available clients. It
inherits the assignment, start number, credit field and one-hour
deadline. Use a fresh private folder and the SHA-256 of its new
**accord/lock.json** to verify a new run.

```bash
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=2000% -p CPUWeight=40 -- timeout 3720 python3 "$loop/accord.py" --root "$work/new-accord" --kit "$kit" --workers 176 --pin 96a7fc17bd36c3f0d70ed51838ddd328f77de2182ce1081a92563845a738d989 "${prior[@]}"
```
