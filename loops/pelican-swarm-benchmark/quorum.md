# Should a defender vote before hearing the critic?

In Quorum, one worker received the same two books three times. **Solo**
and **Echo** started with the same client bytes. **Reply** also received
a critic's position and reason. Compare those three answers, then find
out what the crew kept after arguing about it.

## Try one story

From the repository root with Python 3.11 or later, run

```sh
loop=loops/pelican-swarm-benchmark
study="$loop/quorum-study"
python3 "$study/quick.py"
python3 "$study/quick.py" 21
```

The quick comparison needs only [quick.py](quorum-study/quick.py),
[quorum.csv](quorum-study/quorum.csv) and
[selection.json](quorum-study/selection.json). The script checks both
file hashes, recomputes each majority and gives the line numbers of
the votes. The numbers in parentheses are lines in **quorum.csv**.
Each text number denotes one exact string within this story. The
opening order and eligibility come from the exported selection.
The full reader reconstructs both from the parent tables and seed.

In **0021** the critic chose TAKE. Solo and Echo said KEEP. Reply chose
TAKE after seeing the criticism. All three binding votes were KEEP
on Solo and TAKE on Reply. Follow the losing proposal too. Spreads 10
and 12 of the first Reply rewrite matched it. The crew vetoed that
rewrite. In **0056** the same opening split ended with both sides
unanimously choosing KEEP. In **0172**, every opening vote said TAKE
and the binding votes still diverged.

## Open the evidence together

```sh
python3 "$study/review.py" --out "$HOME/pelican-quorum"
python3 "$study/review.py" --question "$study/question.json"
python3 "$study/challenge.py"
```

Use a fresh output directory. Open **quorum.html** locally. Use **Open
question** with [question.json](quorum-study/question.json). **Compare
Solo and Reply** brings up the first changed input. **Swap views**
switches the pinned turn and current turn. Open a vote to see its
request, evidence and limits. Pick a count to change the list. The
study filters change the selection. Searching within the examples
only changes navigation.

Use **Ask a reviewer** to save both views in a question. Choose
**Interpretations** to compare readings or export your own assessment.
The page stores no model writing in the public data. Questions and
assessments include the words you enter. Read them before sharing.
To compare a returned assessment, name two draft files, for example

```sh
python3 "$study/review.py" --drafts "$study/investigator.json" "$HOME/return.json"
```

The reader recomputes the observations and checks each citation at
the named revision. A recipient can agree with the observations and
disagree about disclosure. The [independent selection](quorum-study/selection.md)
tests whether the earlier panels might offer a different reference.
The same script asks about registrations in Commons Pool. Neither
application gets to change the other one's definition of a good result.

## Rewind a decision

```sh
python3 "$study/timing.py" --step rewrite --ms 500000 --story 21
python3 "$study/timing.py" --step ballot --json
python3 "$study/scenes.py" --story 21 --exclude-earlier --minimum 2
python3 "$study/review.py" --story 21 --keep both --rule either --cap 3
```

- **Time.** The [timeline](quorum-study/timing.py) uses the installed
  [requirements query](../../engine/python/inference.md#which-groups-have-all-their-inputs).
  At the chosen millisecond, which paths have all required replies?
  Compare the whole studio, each pair of paths and each path alone.
  Compare actual client starts and returns separately. The three
  milestones are the critic reopening the winning manuscript, voting
  after two arguments and asking for another round after the binding
  vote. The times are relative to the first request. Starts and
  durations were rounded independently. Moving the slider changes
  the observation window. The turn links still open the full history.
  These comparisons cannot predict how fast a different schedule
  would have run.
- **Writing.** The [spread check](quorum_scenes.py) compares the words
  of each spread with the same position in the two opening rewrites.
  Look for matches to the rejected one that differ from the winner.
  Inspect the first proposed rewrite even on a veto, the final submission
  and, if selected, the book sent for senior review. Case and punctuation
  differences are ignored using the [existing tokenizer](room_review.py).
  A manuscript without twelve nonempty word sequences is unavailable.
  The script separates a lack of any contrast from no later match.
  `--exclude-earlier` removes matches already seen at that position
  in either supplied incumbent. Other sources and chance remain possible.
- **Decision rules.** Require both peers to keep an incumbent, allow
  either to request more debate and raise the cap to three. Inspect
  the first unsupported request on each changed path. Even a switch
  between identical texts can change the reason in the ledger. A
  request for another round cannot supply the third round's replies.
  The replay keeps the original votes and control fixed. It never
  dispatches an agent.

## Inspect the inputs

```sh
python3 "$study/check.py" --binary itl
python3 "$study/scale.py" --binary itl
python3 "$study/review.py" --question "$study/question.json" --binary itl
```

Only these native comparisons need the release executable. For another
question use the public [Python reader](../../engine/python/inference.md).
For example, group the initial and binding comparisons by whether the
unchanged repeat switched sides.

```sh
PYTHONPATH="$study" python3 - <<'PYTHON'
from review import load, view
h, data = load()
for measure in ("agrees", "reversed"):
    w = h.watch_patterns(**dict(view.QUESTION, measure=measure))
    for row in w.strata("echo_changed")["strata"]:
        print(measure, row["value"], row.get("values"), row["cases"], row["example"])
print(h["scene/first/solo/story-0021"])
PYTHON
```

The [schedule](quorum.py) opens the ten original rooms' 100 selected
stories. Each room had written 100 complete drafts. The other 900
remain in the history. Both paths start with a fixed objection and
two groups of five entries. Each group gives an incumbent, critique,
defense, bargain and complete rewrite from [Caucus](caucus.md).
The same critic spoke first in both. Echo is held out. Both branches
then see the critic and their own defender. A challenge, an answer,
two peer votes and a worker mediator's binding vote precede a required
rewrite. A new bargain, rewrite, arguments for both versions, votes
and polls repeat once if both peers say MORE. Two explicit KEEP votes
retain a draft. Otherwise the challenger advances.

Each path advances on its own responses after the opening exchange.
Paths share the concurrency limit. A studio-wide join precedes the
blind ballots and readings. All paths must finish before senior review.
The ballots include the first opening book and both final submissions
in shuffled order. Duplicate texts retain separate slots. An unclear
choice picks the first. Both opening books and every proposal receive
three anonymous readings on a new question. These readings stay out
of the deliberations. The reader's prediction about a child's ability
to retell a story is a model judgment. No children were tested.

The [table](quorum-study/quorum.csv) uses the
[Accord columns](accord.md#read-a-vote-in-context) and a scenes column
on each final ballot. Manuscript identity numbers cover the two
opening texts followed by Solo rewrites then Reply rewrites. Scene
labels use that order with the two earlier incumbents prepended.
Each position has its own numbering, starting at one in first-seen
order. A dash leaves a book unaligned. The row order follows the
seeded schedule for reproducible reconstruction. Use the attempt
metrics for elapsed time. The public reader checks consistency,
including agreement with the changed positions. Only the private
reader checks equality against actual writing and requests.

## Private reconstruction

Use the [Caucus directories](caucus.md#verify-an-interrupted-private-recording)
and let `new` contain the **quorum/** recording. This command checks
the private history and writes a private page with words and reasons.

```bash
parents=(--caucus "$recording/caucus" --charter "$trial/charter" "${chain[@]}")
python3 "$loop/quorum_review.py" --root "$new" --pin fec8d7e2193714ad166b97fdc332eab5029adc77ee74ad21c415180837b63776 "${parents[@]}" --out "$work/checked-quorum"
```

Only the following command makes live calls. It needs authorized
accounts, the original kit and history, and a new private directory.
The scheduler checks the interruption snapshot before using the
completed rewrites. No missing votes from that study are filled in.
Use the new lock's SHA-256 to check another recording.

```bash
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=2000% -p CPUWeight=40 -- timeout 3720 python3 "$loop/quorum.py" --root "$work/new-quorum" --kit "$kit" --workers 144 --pin 6a408741cae59bd70510aa3a68cfb96d462406f6050fda788c46e10f142ae7ab "${parents[@]}"
```

See the [trial record](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md)
for the actual coverage, alternative interpretation and remaining questions.
