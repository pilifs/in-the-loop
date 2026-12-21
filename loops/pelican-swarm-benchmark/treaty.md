# Should the writers see the verdict?

Start with **0697**. A critic challenged the book and an outside reader found the problem unresolved. Two new readings of
the unchanged manuscript confirmed the problem. In one version of the
debate the workers saw the earlier verdict and reason. In the other
they continued from the same ledger without it. Both groups rewrote the
whole story twice. Then the workers decided whether to keep arguing.

From the repository root, with Python 3.11 or later, run

```sh
study=loops/pelican-swarm-benchmark/treaty-study
python3 "$study/quick.py"
python3 "$study/review.py" --out "$HOME/pelican-treaty"
```

The first command also works with just **quick.py**, **selection.json**
and **treaty.csv** copied together. Supply a story number to look up
a different case. The full reader checks the selection against its
source and rebuilds the public ledger from the chain of tables.
Use a new output directory. Open **treaty.html** there. Both paths
work offline without model clients or private access.

## Check an explanation

1. In **0697** look at round two. Both new readings said NO on the
   edit without advice. Both said YES on the edit with advice. The
   workers in the first debate both wanted another round. The other
   pair both withdrew. Follow the earlier assessment to either
   opening challenge. Check what changed in the inputs. A prepared
   input establishes where the recorder saw the words. Actual
   delivery and what the model used remain unknown.
2. Set **Readings to use** to **Require agreement** and **Earlier
   verdict** to **NO twice confirmed**. Of seven crews, three show
   YES only with the earlier verdict. Three have a split pair. Follow
   the conflicting readings in **0451**. Clear the filters and try
   **0279**. Its earlier verdict was YES. At round two both readings
   of the shared rewrite said NO. Both readings of the other said YES.
3. Open **0160**. Compare the starting text number and both edits at
   round two. Even identical manuscripts can get conflicting readings
   on the same prepared input. Check the attempts under the selected
   turn. A retry adds an instruction. The **Four blind readings**
   filter only checks the two pairs for the selected step.
4. Choose **Both final edits**. These versions may have cost different
   numbers of rounds. The crew reader saw a shuffled menu of both
   endpoints and the starting text. The outside reader judged one
   objection. Neither is a child. The literal test checks the number
   of spreads and placement of required and retired words.

The earlier assessment reached seven prepared messages per shared
round. The outside reader tests the same objection each time and sees
only the objection and an anonymous manuscript. Neither the writer's
rationale nor other readings appear there. Open a supervisor question
to see how a verdict could reach it indirectly. The complete recorded
panel remains available even when the chosen book received a NO.

### Follow a phrase

In **Examples**, open **An earlier phrase recurs in debate**. Look for
numbered matches under the earlier verdict. Each number stands for a
distinct three-word sequence in the earlier reason absent from every
choice and reason in the opening Plain discussion inputs. The private
checker case-folds words, respects field and spread boundaries and
numbers the remaining triples in sorted order within that story.
It looks for these triples in worker replies, counting only manuscript
words for rewrites. Other turns use choice and reason. This comparison
leaves out task text, literal reports, alternatives, unprojected text
and prior activity outside the supplied contributions. It does not
establish novelty to the model or detect paraphrase. Compare both
paths. A match can arise independently. The public copy withholds
the words.

## Change three conditions

```sh
python3 "$study/review.py" --story 697 --minimum 1 --rule both --cap 4
```

Vary the number of compulsory debates, whose demand suffices
(`either`, `both`, `critic`, `defender`, or `clear` to require two DONE
votes to advance) and the limit. The browser also offers these 30
combinations under **Replay**. Each branch stops where a fresh argument
would be needed. If a branch ends early, the old final ballot no longer
describes the same slate. Even an identical earlier copy has a different
recorded source. The replay keeps all other crews fixed. It does not
fill in a new ballot, panel or department decision. The page starts
with the recorded rule. The command writes its selected replay and the
summary of all 30 alternatives in **policies.json**.

On **0530** phrases 6 and 18 first recur in both second-round votes on
the Shared side. Follow them into the third-round challenge, reply,
terms and rewrite. The blind choice still favored Plain. Earlier
worker messages can carry the same words as a direct handoff.

## Ask a second reviewer

Use **Ask a reviewer** to save a question at any turn. Share the question
file with someone who has the same inventory. **Open question** restores
the story, turn, filters and any open replay settings. Search text and
the writing stay local. Review what you type before sharing it.

Under **Ask a reviewer**, expand **Return an assessment for the Python
reader**. Name a reviewer, give an account, identify contrary evidence
and propose an experiment. Save the draft. From the study directory
compare two such files or use one of the existing accounts.

```sh
python3 review.py --drafts investigator.json "$HOME/assessment-story-0697.json" \
  --out "$HOME/pelican-discussion"
```

Open **Interpretations** in the new copy. Follow the citations.
Each draft pins the inventory and records the comparison filters above
the story list. The examples dropdown, search, replay and selected turn
guide navigation. Only the selected turn becomes a citation. Add other
pairs of observation ID and fact name to `cites` as needed. The reader
recomputes the selection, traces the citations and pins the resulting
assessments. Their digests establish content identity. Decide separately
whose judgment to trust. Neither account changes the observed run.

## Ask another question in Python

From the study directory, run

```python
from review import load, QUESTION
h, data = load()
watch = h.watch_patterns(**dict(QUESTION, measure="agreed"))
for row in watch.strata("baseline")["strata"]:
    print(row, watch.case(row["example"]))
```

The steps `first`, `second` and `terminal` select the first, second or
last edit in each branch. A second edit can also be terminal. Count
one step at a time. The measures `first`, `repeat` and `agreed` keep
the scheduled readings separate. A split or unclear response makes
`agreed` unavailable. The earlier code is `prior`. The field `baseline`
says YES or NO only when both fresh readings on the unchanged text
confirmed that code. Otherwise it says `mixed`. These labels and the
final preference are retrospective. Look at `prompt/` records to see
the actual earlier context. Only the earlier assessment went back
into the shared debate.

```sh
python3 challenge.py
python3 check.py
python3 check.py --binary /path/to/itl
```

The independent challenge allows either grade for conflicting readings
of one text. The second calculation also considers first-round readings
of the same texts before comparing round two. The script transfers
that question to [Commons Pool](../java-formal-verification/pool-status.md).
The check delays an observation, restores it, introduces a duplicate
and compares incremental and fresh answers. With a matching build of
`itl` it also checks the routes into the panel and compares all pairs
of worker requests across branches. It also compares every earlier prepared request with every new one and checks exact dependency matches by a separate count. The [reader guide](../../engine/python/inference.md)
explains how to try this on an ordinary journal.

The [plan](treaty-study/plan.md) defines this comparison. The public
table records observations from a private verification. The column
`identities` labels the starting text, then all Plain edits and all
Shared edits. The `metrics` column uses the [Exchange](exchange.md)
relative clock and token counts. The `phrases` column lists the size
of the eligible set followed by the matching numbers, or a dash on
other turns. Counts and equality remain producer attestations for
readers without the originals. A public revision and the private
recording lock identify different evidence.

## Private reconstruction

With the private directories and variables from
[Exchange](exchange.md#private-recordings), set `trial` to the directory
containing **treaty/**. The earlier recording must match the Exchange
lock. The next command checks the recording chain, every ordered
handoff and reply projection, all initial blind inputs and the public
projection. The output includes **private.html**, with manuscripts and
arguments. Keep it private.

```bash
inputs=(--exchange "$recording/exchange" "${earlier[@]}")
python3 "$loop/treaty_review.py" --root "$trial" --pin 4c8b657c63f665e7d9590d11110b1f2cf1138e6eb42a01e5cae9f1de0465645c "${inputs[@]}" --out "$work/checked-treaty"
```

Only the next command makes model calls. Use authorized clients, the
original kit and a new private run directory. The scheduler uses
176 concurrent calls at most, with 48 at most for supervisor and
leadership work. It reuses the start number, assignment credit field
and one-hour deadline of the parent to preserve the blind control.
The new recording has its own run ID, lock and inventory. Save the
SHA-256 of **treaty/lock.json** for checking a fresh recording.

```bash
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=2000% -p CPUWeight=40 -- timeout 3720 python3 "$loop/treaty.py" --root "$work/new-treaty" --kit "$kit" --workers 176 --pin b73fdfea998612a0ce361fef2cffb6428d49343377edbb66c782db07b8e1b778 "${inputs[@]}"
```
