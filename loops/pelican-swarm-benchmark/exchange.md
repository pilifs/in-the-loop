# Why did the same worker change its vote?

Open **0472** and choose **round two**. The critic and defender
both singled out spread eleven, one to change and one to protect.
The author and defender returned the standing text. A reader from
another crew judged that none of the three copies resolved the
objection. The critic voted MORE twice when MORE came first, then
DONE twice in the opposite order. The defender always voted DONE.
There were no retries on those eight votes.

From the repository root, with Python 3.11 or later, run

```sh
study=loops/pelican-swarm-benchmark/exchange-study
python3 "$study/review.py" --quick 472
python3 "$study/review.py" --story 472 --out "$HOME/pelican-exchange"
```

For a minimal copy take **quick.py**, **exchange.csv** and **selection.json**
from the study folder. Run `python3 quick.py 472` for the same short
answer. The selection index lists the choices that entered the ledger.
The full reader checks it against the reconstructed schedule.
The second command above checks the full chain of public tables and creates a new
folder. Open **exchange.html** there. Everything works offline.

1. Find the two starred votes in round two. The critic's MORE
   kept the debate going. Open the vote and follow its inputs to
   the rival drafts, reader's choice, mediator and older arguments.
   Open a draft and follow its later uses. The public page withholds
   the writing. The private page lets its owner read all three
   manuscripts side by side.
2. Under **Replay**, choose **Swap the two orders**. This pair
   would stop after round two. The final ballot would lose at
   least one slot. The reader needs to vote again. The historical
   ending remains visible.
3. Choose **Attempts → No retries in 4 votes**. This excludes
   the defender's first comparison in 0472. One repeat got an
   extra instruction after a timeout. It keeps both round-two
   comparisons. Clear filters and find **0519**, round one.
   Identical texts and identical grading requests received NO,
   YES and YES. A split can occur without changing any option.
4. Choose **Equal texts, different judgments** or **Chose NO over
   a YES** under Examples. The ballot asks which book a family
   might want to read again. The outside reader tests one earlier
   objection. Disagreement can reflect that distinction.
5. Open **Interpretations** and visit the cited turns. Use **Ask a
   reviewer** to save a question alongside a reference to the turn,
   replay and selection. Give the JSON to another reader of the
   same inventory to use with **Open question**. Review the words
   you wrote before sharing. Keep the private page private.

Try **0190**, the executive recommendation. In round three both
rewrites were identical. The outside reader approved one and rejected
the other. The assigned workers said DONE, but repeating the pair
would require a fourth round. Look for **0221** in Interpretations
to see a different pattern. There a repeat would reopen debate while
a reversal would keep it closed.

## What a crew knows

Ten [writing rooms](rooms.md) each started with 100 complete
manuscripts. From the later [appeal](appeal.md), keep the 100
stories whose crews saw one early review. The [plan](exchange-study/plan.md)
draws half from each branch of [Forum](forum.md) after its
third rewrite. Follow each of the original 1,000 stories in
the page, including those outside the latest selection.

The last [reminder comparison](recall.md) changed the mediator's
answer but kept the old answer in the workers' inputs. This time
the End answer determines which packet enters the new discussion.
It precedes eight recent entries, the End request and the current
manuscript. No subsequent workers inherit an old decision about
the new evidence. Previous panel advice stays outside.

Each round has a challenge, defense, reply, counteroffer, mediation,
two simultaneous whole manuscripts, a blind ballot, three independent
calls grading a single manuscript and eight worker votes. For each
worker the four initial requests share the same task, ordered evidence
and literal check. Only the order in the last reminder changes. Even
there, the task mentions MORE first throughout. A retry adds a format
correction. Compare **successful** inputs separately from the
initial requests. Browser arrows read from MORE listed first to DONE
listed first, regardless of dispatch order.

Only the assigned pair enters the next discussion. After two rounds
an explicit MORE on either side triggers another, up to four rounds.
The crew reader chooses from the starting manuscript and each round
winner before any supervisor questions the crew. Unclear positional
choices take the first slot. On **0680**, the crew reader returned
6 for five slots. The first slot advanced by that fallback. Repeated texts keep their own positions.
Worker identity means a seat with explicit handoffs. Calls use fresh
CLI starts. Shared provider state, delivery and actual influence are
unobserved. Reader and supervisor judgments are model responses.

## Change the stopping rule

```sh
python3 "$study/review.py" --vote echo --rule both --cap 3 --out "$HOME/pelican-variant"
python3 "$study/review.py" --vote echo --rule both --cap 3 --disclose --out "$HOME/pelican-shared"
```

**policies.json** contains 84 combinations and the selected scenario
by story. Each gate lists both source pairs, the votes counted and
whether the crew continued in each history. An unchanged setting
(`assigned`, `either`, `4`) should need no fresh calls.

* **Vote** selects which pair counts. Use the assigned pair, its
  unchanged repeat (`echo`), the other order for each speaker
  (`opposite`), or one slot for both (`first`, `repeat`, `reverse`,
  `again`).
* **Rule** continues on at least one MORE (`either`), requires both
  (`both`), or continues until both explicitly say DONE (`clear`).
* **Cap** stops at two, three, four or five. The first two rounds
  are mandatory. A fifth needs a new topic and objection.

The calculation changes one crew at a time. It keeps recorded
shuffles and holds the written discussion fixed. Stopping earlier
needs a fresh ballot even when the dropped slot repeated the same
book. Extending a debate needs a new objection. Use `--disclose` to
also replace the pair in the ledger wherever the replay consults votes.
Even if the codes agree, the next critic would get different posts.
If the crew stops on the same round, its blind ballot remains usable
but the supervisor needs to question the changed account afresh.
Each story stops at its first missing response. `passed` counts
literal checks of known final selections and `yes` counts recorded
recommendations among reusable hearings.

## Challenge the selection

```sh
python3 "$study/challenge.py"
python3 "$study/check.py" --binary core/engine/target/release/itl --scale
```

Try the [independent comparison](exchange-study/challenge.py) across
all three ways to group four responses into two pairs. It checks
whether changing one speaker could change dispatch and asks about
recommendations and findings in the [Commons Pool trial](../java-formal-verification/pool-status.md).
The optional native check follows dependencies with and without
routing votes. `--scale` compares every distinct pair of worker voting
requests on this recording, in batches of 4,096. It generates no calls.
Omit both options for the incremental and cold comparison alone.

Copy [one assessment](exchange-study/investigator.json), change the
filter, citations and interpretation, and use `--drafts LEFT RIGHT`
with a new `--out`. Both assessments are replayed against the same
observations. Inspect **discussion.json** for the observations added
to or removed from the selection. From the study folder, try the
[Python reader](../../core/engine/python/inference.md#did-the-two-fields-change-together)
directly.

```python
from review import load, QUESTION, GRADES
h, data = load()
w = h.watch_patterns(**QUESTION, where={"clean": True})
print(w.case(dict(story="story-0472", round=2, speaker="critic")))
print(w.joint_agreements("order"))
g = h.watch_patterns(**GRADES)
print(g.joint_agreements("prepared"))
print(h.trace("grade/xgradeauthor1-518")["path"][-1])
```

The public ledger keeps the [earlier comparison](recall-study/placement.csv)
as a prefix. Each new vote and grade records a local identity for the
successful input within its comparison. It uses reminder order or
manuscript identity together with the number of attempts. The private
verifier checks initial requests, all corrections and input digests.
It compares the joint counts with the results computed directly from
the successful input digests. The public reader can reproduce dispatch
and check measurements for consistency. The original bytes are private.

`clean` means all four votes for that speaker, or all three grades,
succeeded on their first attempt. A reply can still be unclear. Filter
on `clean` to keep entire comparisons together. Filtering on
`attempts=1` in your own watch keeps individual slots instead.
A missing slot and an explicit gap give different answers. Inspect
`exchange/xagaindefender1-471/1` and `exchange/xagaindefender1-471/2`
to see the failed and corrected requests separately.

## When identical requests have different counts

On **0519** in round one, open each grade and expand **Time and
reported tokens**. The standing text and author copy received opposite
answers even with matching reported input and cache counts. The
defender copy got the same answer as the author copy but a different
reported input count. The prepared bytes match on all three. The
monitor can verify the local boundary. It has no evidence for how
the client or provider assembled the final request.

Run `review.py` without arguments to count these differences on
repeated worker votes. Each pair uses one option order. Exclude both
slots if either needed a retry. The v2 table's last column contains
one entry per attempt separated by `+`. Slash-separated fields are
milliseconds from the first dispatch, elapsed milliseconds, input,
cached and output token counts. A dash means unavailable. The adapter
subtracts cached input for Codex seats. Only for those seats does the
study add it back to compare reported totals. No cost is inferred from
time or call count.

## Private recordings

Use the directories and variables from [Recall](recall.md#check-or-run-the-private-sessions).
Set `recording` to the run root containing **exchange/** and
`work` to separate private scratch outside the checkout. The verifier
requires the matching public predecessor tables. Run with Python 3.11+
on a host with the verified private history. It writes **private.html**
with the writing and arguments. Keep those files private.

```bash
earlier=(--placement "$comparison/placement" --recall "$recall" "${prior[@]}")
python3 "$loop/exchange_review.py" --root "$recording" --pin b73fdfea998612a0ce361fef2cffb6428d49343377edbb66c782db07b8e1b778 "${earlier[@]}" --out "$work/checked-exchange"
```

Only the following **exchange.py** command spends model capacity.
Use the original pilot kit, a fresh path and an authorized roster.
It rechecks the earlier recording, uses the Luna workers, all supervisors,
Sol and Astra, and has a one-hour deadline. Save the new SHA-256 of
**exchange/lock.json** at completion for the verifier.

```bash
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=2000% -p CPUWeight=40 -- timeout 3720 python3 "$loop/exchange.py" --root "$work/new" --kit "$kit" --workers 224 --pin c81fac59978fab896ecdbc2ebd7601c4d066a62d5a928809688af7e51665da34 "${earlier[@]}"
```

During that run, supply the observed SHA-256 of **contract.json**
from the run directory to the following monitor. It reads complete
lines only. It reports successful replies and unresolved failures
by event count and prefix digest. It cannot verify completeness,
private payloads or actual provider delivery.

```bash
python3 "$loop/exchange_watch.py" "$work/new/exchange" --pin "$contract_pin" --follow
```
