# Can the crew catch a mistake before it goes upstairs?

Start at the [council](council.md) reader’s first preference between two
third edits. All ten rooms get back all 100 stories each. The same 950
workers inherit the debates that led there. Nobody gets the old election,
later reactions or the two control ballots. The old history remains intact.

## Open the live comparison

Run these from the repository root with Python 3.11 or later. No credentials
or network connection are needed. Choose a new directory.

```sh
study=loops/pelican-swarm-benchmark/clinic-study
python3 "$study/review.py" --story 690 --out "$HOME/pelican-clinic"
python3 "$study/challenge.py"
python3 "$study/appeals.py"
```

Open **clinic.html** locally. Find **0690**. Both earlier executives
recommended a version missing the word *ring*. In the new branch all three
fourth edits still missed it at the start. Select **Reader** and **Revision**
to see what happened after the reader asked for another debate. Try **0839**
for a repair that lost something else. **Compare two reviewers** opens two
readings of this same inventory. Select a scope or follow a cited record.
Selecting a citation outside the current scope can widen the filters.

Use **Ask a reviewer** to save a question and a link to the current evidence.
The recipient needs the same inventory. The link carries the filters and
rule choices. It leaves out the search box, which can contain private text.
Save an assessment draft to record a different view. The five scope controls
set the population for a comparison of Quiet, Twin and Report. A list filter
or one selected story narrows navigation only. To compare two drafts, run

```sh
python3 "$study/review.py" --drafts "$study/investigator.json" draft.json --out "$HOME/pelican-discussion"
```

Open the new **clinic.html**. This rechecks the answers and cited fields
and puts both accounts on the page. Read **discussion.json** for omissions,
changed membership, gaps, sources and the two assessment pins. Drafts name
their reviewers. The command does not authenticate them. Inspect free text
before sharing. To verify independently pinned assessment files or to use
other queries, see [the inference reader](../../engine/python/inference.md#compare-two-reviewers).

## Where would changed evidence matter?

With a matching `itl` executable on PATH, try

```sh
python3 "$study/routes.py"
python3 engine/python/itl_inference.py "$HOME/pelican-clinic/history.jsonl" \
  --pin 1483b4324c2b5df8d5d83af390ff28f0d9f02ef86395287013027ebd8097f6e8 \
  --consumers test/bare-689 test/quiet-689
```

One report was on the third edit. The other was on the blind choice.
Inspect `prompt/report-689` or `prompt/appeal-689` with `--show` to see
the extra field. Look at `post/attack5-689` and its prompt separately.
The literal check helped decide who would speak next. That critic got the
reader’s response, without a separate copy of the report. The author gets
it again before the next edit. See [consumers](../../engine/python/inference.md#which-decisions-would-need-new-evidence)
for how independent changes differ from simultaneous replacements.
`scale.py` repeats this dependency graph 50 times and checks one million
source queries against known report recipients. It adds no observations.

## Follow one case

A critic challenges a compromise and says whether to check the text. The
defender answers before the author revises. Open the three edits together.

* **Quiet** and **Twin** have identical starting instructions, manuscript
  and arguments. Their difference shows how much can change on a repeat.
* **Report** adds one field, the result of checking the winning text.
  Every story gets all three edits, including stories whose critic said SKIP.
  A request is a recorded preference. The experiment supplied the result
  independently of that preference.
* **Choose** shows the reader Quiet and Report in random order without
  reasons, checks or source labels. The first position wins on an unclear
  choice. Check the recorded code before treating a selection as a vote.
  Twin stays off the ballot.
* **Appeal** shows the winning manuscript’s check. A request to FIX or
  a missed requirement reopens the debate. The author sees a check on
  the version being replaced. A pass can be lost. A miss can survive.
* **Advance** is a different worker’s decision among ten full manuscripts.
  The check can affect the inputs through the appeal rule. It stays off
  the ballot. Only the texts go to that reader.
* Winners face two to five additional objections, defenses, whole-story
  edits and votes before anyone supervises. The first vote is advisory.
  After the second, AGAIN keeps the debate going through the fifth.
  A question to a participant, the answer and the supervisor’s judgment
  precede a mandatory nomination. An unreadable role defaults to the
  author. Unreadable numbered selections default to the first option.
  A different department challenges each head’s choice. Two executives
  see all eight stories with the challenges and replies and advise
  independently. An unclear recommendation remains unresolved.

The literal test requires twelve nonempty spreads separated by bars,
the whole required word on both ends and nowhere inside, and no forbidden
old word after an edition change. Counts use case folding and word tokens.
Zero spreads means at least one empty part. A movement count compares
words position by position across spreads. Interior movement counts only
positions 2–11 when both texts have twelve nonempty parts. Exact identity
compares the original strings. A change in punctuation can leave the word
comparison unchanged. None of these tests measures enjoyment.

## Verify another session

Only the explicit live command starts clients. Use a private installation
with the prepared kit, both original private runs and an independently
recorded council lock digest. The example limits concurrent clients to
192 workers or 48 reviewers. The plan sets an overall limit of 13,712
attempts for at most 12,466 posts. Each turn has a fresh client and a
selected conversation, with up to two retries on eligible failures.

```sh
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
root=$(mktemp -d "$TMPDIR/clinic.XXXXXXXX")
loop=loops/pelican-swarm-benchmark
python3 "$loop/clinic.py" plan
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=1800% -p CPUWeight=40 -- \
  timeout 3720 python3 "$loop/clinic.py" run --parent "$council" --original "$rooms" --pin "$previous" \
  --kit "$HOME/code/scripts/analysis/pelican-swarm-offline-kit.zip" --root "$root/live"
```

Use the **Clinic** lock digest as `completion`. Verify and retain the writing
only in a private folder. The verifier recomputes the checks from full
answers, verifies the exact ordered contributions in the prepared inputs,
checks the retries, recreates the decisions under the recorded rules and
compares the two control prompts before any corrective retry.

```sh
python3 "$loop/clinic_review.py" "$root/live/clinic" --original "$rooms" --parent "$council" \
  --pin "$completion" --private --out "$root/review"
```

Keep `private.html`, `attempts.jsonl` and all client files private. Share
only the three text-free tables with a separate **Table** digest. The first
table is pinned by the second which is pinned by the third. A recipient can
reconstruct the schedule and replay the measurements from those counts.
This cannot independently check the withheld writing or provider delivery.

```sh
python3 "$loop/clinic_review.py" "$root/review/clinic.csv" --original "$root/review/posts.csv" \
  --parent "$root/review/council.csv" --pin "$table" --out "$root/recipient"
```

The public ledger preserves both earlier inventories as prefixes. For
story 0001, `prompt/report-0` lists the ordered client inputs, including
a `test/` record. The literal result is a separate calculation on one
particular earlier text. `post/report-0` records the response and dispatch
controls. `report-0` records the offline measurements. `worker-defend-0`
distinguishes the new worker from the old department head at `defend-0`.
The private ledger uses role and attempt IDs. A report is an input to a
worker only where the prompt links it. An author’s reason can also mention
a rule. No capture establishes what influenced the next choice.

## Change three rules

In the completed study open **Replay the worker rules** or try the same calculation from the
repository root. Choose a new output directory.

```sh
study=loops/pelican-swarm-benchmark/clinic-study
python3 "$study/review.py" --reopen miss --preserve --minimum 3 --out "$HOME/pelican-policy"
```

* **Reopen** selects which blind choices the crew reworks before the
  election. Choose a literal miss, a reader’s FIX, either, both or never.
  Every available choice uses a subset of the observed debates.
* **Preserve** keeps the blind choice on the election ballot if it passed
  and its appeal revision failed. It can still cost a debate. With a
  miss-only trigger the guard has nothing to protect.
* **Minimum** gives each winner one through five debates. The recorded
  rule requires two. Once the minimum is reached only AGAIN extends debate,
  through the fifth at most.

Inspect the 50 combinations and the selected story decisions in
`policies.json`. The baseline uses either trigger, no preservation and
a minimum of two. Read the number of known finals with every pass count.
A new election leaves the winner unknown. Identical choice strings preserve
the inputs to the election even when removing a debate would change the
winner’s subsequent conversation. A longer mandatory discussion can
require a new objection. A shorter one can require a fresh supervisor
question. Each entry in `unsupported` identifies the first reply that would
be needed along that path. A worker could choose differently on the very
same inputs. This calculation reuses the recorded reply in that case.
