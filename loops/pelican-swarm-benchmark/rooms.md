# How much of a debate should travel with the next draft?

Follow a story through the writing rooms. Ten groups write 100 complete short stories
each. Every story gets an objection, defense and new edit, twice. A reader picks one
of three second edits. Another worker chooses a story from a group of ten.
Those 100 stories continue for at least two more rounds. A worker can ask for two
more before the supervisors see anything. The [schedule](rooms.py) keeps all the posts,
even rejected manuscripts, as well as the exact order and fields of each handoff.

Reopen the [completed live trial](room-study/posts.csv) from the repository root with
Python 3.11 or later. Use a new output folder. This command checks the table and
both assessments and writes an offline page, an inference history and policy totals.

```sh
study=loops/pelican-swarm-benchmark/room-study
python3 "$study/review.py" --out "$HOME/pelican-rooms"
python3 "$study/challenge.py"
```

Start in **room.html** in that folder. Try **Only Short** to see a story whose latest exchange kept
the echo while the full discussion missed it. Switch the comparison to Full and
Repeat to see what varied with identical starting prompts. Select a manuscript,
an objection and its reply. Follow the links to see what the author got to read.
Use **Earlier wording** to change the question to recurrence. Try one room or one
author model. The example filters narrow the list while the comparison keeps the
whole chosen population.

## What an editor knows

Each worker has a seat in a room and a role on each thread. Each invocation uses a
fresh client. The shared record includes all prior drafts and messages on that path,
in sequence, except at a specified cut. In the second revision Full and Repeat
receive six messages and Short receives just the previous edit and current exchange.
All three receive the same assignment and echo requirement. Each author has three
opportunities to revise the same material. An anonymous worker ballot sees only
the stories, in a shuffled order. The next debate reads the selected revision
alongside the prior discussion. Other proposals and the selecting votes stay
available for review.

After the fourth round, AGAIN triggers another round until six. The supervisor
questions one participant in each debate, reads the response and judges readiness.
The supervisor then chooses among two or three stories with their readiness marks.
Heads read the winning manuscripts, question each other's choices and defend
their own before two separate executive recommendations. A supervisor can still
nominate a manuscript marked unready. No one is asked to publish a book.
See the [comparison](room-study/plan.md) and the [independent challenge](room-study/challenge.md).

## What did the argument change?

Choose a revision in the story ledger and follow **Compare with** to its actual
predecessor. The reader compares token sequences at corresponding spread positions
after case folding and removal of punctuation. Extra or missing positions count
as changes. It counts distinct consecutive word pairs within an edited spread
that were absent from the previous text and reason, and also appeared in the
latest challenge or defense, including their reasons. A pair in both arguments
counts once in its own column. The earlier wording check asks a separate question
about the first debate, including potential matches across a spread boundary.
Neither calculation settles who originated an idea.

## Did the worker actually have three alternatives?

Select **All three edits identical** and open the blind vote. The worker sees the
three story strings without reasons. Each different string gets a number in order
of appearance. For example, 121 means the first and last were identical even if
the authors gave different reasons. Spaces, capitalization and punctuation matter
for this check. Compare with **Three different edits** before interpreting a
choice as a preference. A tie in wording can coexist with three distinct sources.
The receipt keeps each occurrence.

## Why did the discussion end?

Try **AGAIN with extra text ended debate**. The scheduler strips outer whitespace
and uppercases the entire choice. Only an exact AGAIN triggers another round at
votes four and five. Unknown votes stay unknown. The offline check separately
extracts the first run of word characters if it starts the trimmed response.
A first word of AGAIN can be followed by qualifications or even a question mark.
On these stories the alternative rule would dispatch a new challenger. The record
cannot tell us the reply or which story a later panel would pick.

## Replay a policy

Open **Replay a policy**. Choose whether to stop at a passing first draft, what
to do if the first revision passes, and which second revision to use if it misses.
Every policy covers all stories. The worker's blind choice includes all three
edits and the vote. Single-edit policies reuse just that edit, with its observed
objection and reply. The input counts include repeated handoffs and retries.
**Next gain** and **Next loss** find both kinds of exception compared with
the recorded blind choices. Save the exact post IDs and all 40 totals as JSON.

This calculation assumes an unchanged author reply to an unchanged prompt with
the other branches removed. It cannot predict new votes, provider state or the
effect of changing the load. It stops before the election among stories.

On the command line, add `--early --passing keep --missing blind` to the review
command and give it another output directory. Inspect `policies.json`. Omit
`--early` to revise every first draft. The other choices are `full`, `short`
and `repeat`. The browser starts with its own defaults.

## Inspect the source of a decision

With the matching `itl` on PATH, verify the input lists across all stories and
compare them with the [Commons Pool readings](../java-formal-verification/pool-status.md).
The second command compares the short prompt on story 0055 with the later
calculation that measured it. The first objection feeds only the calculation
through a path that avoids intervening worker judgments.

```sh
python3 "$study/frontier.py"
python3 engine/python/itl_inference.py "$HOME/pelican-rooms/history.jsonl" \
  --pin e382f67e32970f39dee6d0a5d925df92d64f44eea5e852598fee33195d053494 \
  --frontier prompt/short-54 short-54
```

## Open a checked copy

With Python 3.11 or later, run the following from the repository root. A recipient
needs only the text-free table, its digest and the source checkout.

```sh
loop=loops/pelican-swarm-benchmark
counts=dcedf76220d8867d20afbb283d949da578264b355c04950169f4a16a23533f5a
python3 "$loop/room_review.py" "$loop/room-study/posts.csv" --pin "$counts" --out "$HOME/pelican-copy"
```

[The reader](room_review.py) regenerates assignments and the conditional schedule
from the seed, checks votes, coverage, count bounds and the exact order of the
table, and writes a portable inventory with one group of three records per post.
For example, on story 0001 inspect the following IDs.

* `prompt/short-0` names just the prepared message fields. A choice projection
  is the choice alone. A review projection includes the recorded reason.
* `post/short-0` is the response boundary. Dispatch links record dependencies
  such as a ballot that determined the reviewer. Only the prompt shows its inputs.
* `short-0` adds an offline check. The earlier objection is needed to measure
  recurrence even when absent from the prompt. The count of pairs within one
  spread excludes pairs formed only by crossing a spread break.

The public table supplies the observed counts and ballot codes. Only the private
copy can check them against the text. Prepared inputs stop at the client. The
ordering within a stage is canonical for review, independent of concurrent return
order. A check cannot prove a worker's intent, reader appeal or provider receipt.
Use **Ask a reviewer** to share a link fragment or export a draft. For a draft use

```sh
python3 engine/python/itl_inference.py "$HOME/pelican-copy/history.jsonl" \
  --pin "$inventory" --review draft.json assessment.json
```

Here `inventory` is the hash printed after **inventory**. See the [reviewer
workflow](../../engine/python/inference.md#compare-two-reviewers) to compare returns.

## Run another authorized trial

Only `rooms.py run` spends model calls. The driver stops on provider limits, tool
use or loss of authorization. The ceiling is 12,066 successful posts and 13,272
attempts including retries. Concurrency is capped at 192 workers and 48 for the
higher tiers. A smaller concurrency changes elapsed time and may need a longer deadline.

```sh
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
root=$(mktemp -d "$TMPDIR/writing.XXXXXXXX")/live
loop=loops/pelican-swarm-benchmark
python3 "$loop/rooms.py" plan
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=1800% -p CPUWeight=40 -- \
  timeout 3720 python3 "$loop/rooms.py" run --kit "$HOME/code/scripts/analysis/pelican-swarm-offline-kit.zip" \
    --root "$root" --workers 192 --seed 315879
```

While work continues, follow complete event lines with the digest of the issued
`contract.json`. The running view treats possibly clipped event text as unresolved.
At completion use the driver's **Rooms** digest of `lock.json` to reopen the full
attempts with [the verifier](room_check.py). Supply a new private output folder.
`private.html` contains the writing. Keep it and `attempts.jsonl` private.

```sh
python3 "$loop/room_watch.py" "$root/rooms" --pin "$contract" --follow
python3 "$loop/room_review.py" "$root/rooms" --pin "$completion" --private --out "$root/review"
```
