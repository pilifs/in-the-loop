# How agents find their way · 18 December 2026

[Commission](../../briefs/accepted/getintheloop-discovery-north-star.md) ·
[Portable investigation](../../loops/discovery/README.md) · [Python reader](../../engine/python/inference.md)

## Would they still stop after hearing the other side?

On **0680** all three voters chose the incumbent. Both peers
said DONE. When the workers reopened the decision, the critic
and mediator revived the rejected manuscript. Giving a challenge
only to someone who lost the original vote would miss this crew.

[Open Recess](../../loops/pelican-swarm-benchmark/recess.md) ·
[Plan](../../loops/pelican-swarm-benchmark/recess-study/plan.md) ·
[Independent forecast](../../loops/pelican-swarm-benchmark/recess-study/forecast.md) ·
[Second reading](../../loops/pelican-swarm-benchmark/recess-study/reading.md)

```sh
study=loops/pelican-swarm-benchmark/recess-study
python3 "$study/quick.py" 680
python3 "$study/quick.py" 503
python3 "$study/quick.py" --summary --minimum 3
out="$HOME/pelican-recess"
python3 "$study/rebuild.py" "$out"
python3 "$study/ballots.py" "$out/ballots.jsonl" --group new
python3 "$study/receive.py" "$out" "$study/question.json" "$study/replay.json"
python3 "$study/challenge.py" "$out/compact.json"
bash "$study/trace.sh"
```

Ten rooms originally wrote 100 manuscripts each. We retained all
1,000 in the earlier inventory. Of the 54 Reserve crews,
17 had a first joint DONE in rounds one to three. The other 37
had no such early agreement. The new ledger identifies the polls
that decided inclusion and exclusion. The 946 stories outside
Reserve had no opportunity to enter this comparison.

### What changed in the request?

Each critic and defender reconsidered the incumbent and rewrite
from that first agreement. Both versions contained each entire
book and the writing notes attached to it. Marks supplied three
votes and two stop decisions as choices. Notes supplied their
reasons too. KEEP now meant back the earlier winner, even when
that winner was a rewrite. Each worker answered twice per version.

| Votes to keep the earlier winner | Marks | Notes | Difference |
|---|---:|---:|---:|
| First copy | 24 | 25 | +1 |
| Second copy | 19 | 23 | +4 |

The [prediction](../../loops/pelican-swarm-benchmark/recess-study/plan.md)
concerned only the first copy. It held by **one vote out of 34**.
Thirteen decisions changed. Seven moved to KEEP and six moved
away. On the 16 decisions between distinct manuscripts the count
was five to three. On the 18 between identical manuscripts it was
two to three. Only five of the thirteen switches held up on
both repeats. Eleven workers switched on a repeat of Marks and
eight on a repeat of Notes. These are observations on a small selected group.

* **0503** accounts for two switches away from KEEP. Both peers
  chose KEEP twice on Marks and TAKE twice on Notes. These two
  submissions had identical text. Open **question.json** in
  **recess.html** to inspect the critic's prepared requests.
* **0189** contributes two switches to KEEP between different
  books. The defender's repeat with Notes said TAKE.
* 0503 received the first Marks responses and 0189 the first Notes responses.
  Both juries voted unanimously to keep the earlier winner.
  The other responses stayed outside the recorded debate.

### Does a later book win more often?

Each crew's reader compared the Reserve opening winner with the
winner at the early stop and separately against the terminal
Reserve book. Each order was tested twice. We mapped each vote
back to the slot it chose. These fresh readings of old texts stayed
outside the new debate. Both comparisons use the opening slot
as a reference. When all three texts differ we have no direct
comparison of early and late.

| Votes for the alternative to the opening | Early slot | Late slot | Late minus early |
|---|---:|---:|---:|
| At least one | 16 | 14 | −2 |
| At least two | 16 | 11 | −5 |
| At least three | 5 | 4 | −1 |
| All four | 2 | 3 | +1 |

**The choice of rule reverses the direction.** Eleven early
alternatives and four late ones were identical to the opening.
Count those as slot selections only. In seven crews a new option
became available by continuing. **Three** of those later books
won at least three times. The independent reviewer predicted
at least four. The forecast failed. On **0530** four votes chose
the second position. On **0989** both pairs of identical requests
produced different positions. Both cases ended two to two.

I would preserve the reasons and leave the close in place by
default. The second reviewer would give either peer an optional
challenge when the rejected text differs. Compare the
[first assessment](../../loops/pelican-swarm-benchmark/recess-study/investigator.json)
with the [independent assessment](../../loops/pelican-swarm-benchmark/recess-study/independent.json)
using `review.py --drafts`. The next useful test would compare a
challenge and reply with an unchanged close, including direct
blind readings of the retained, rejected and revised books.

### What did continuing buy?

Each crew’s eight opening turns included two simultaneous
challenges, a pair of answers, the author's proposed bargain,
two peer votes and the worker mediator's response. The workers
then negotiated a change request, a protection request and
conditions under which they might withdraw them. Each full
rewrite received opposing arguments, a challenge and reply,
three votes and two continuation polls.

| Round | Rewrites | Vetoes | Accepted same text | Accepted new text | Both asked for more |
|---|---:|---:|---:|---:|---:|
| 1 | 17 | 8 | 0 | 9 | 12 |
| 2 | 17 | 9 | 3 | 5 | 11 |
| 3 | 17 | 7 | 3 | 7 | 10 |
| 4 | 17 | 7 | 6 | 4 | 10 |
| 5 | 14 | 3 | 5 | 6 | 10 |
| 6 | 10 | 3 | 5 | 2 | 8 |
| 7 | 8 | 2 | 3 | 3 | 4 |
| Total | 100 | 39 | 25 | 36 | 65 |

On **0503**, the workers vetoed a rewrite in round four.
The author offered identical text in round five. This time
the critic switched sides. The mediator had supported it
both times. The manuscript advanced and the supervisor
questioned the critic before recommending it.

On **0680**, after seven revisions the blind reader chose the
book revived in the opening debate. The supervisor questioned
the author and recommended against it. Neither recommendation
authorized publication.

The [round counter](../../loops/pelican-swarm-benchmark/recess-study/rounds.py)
finds 32 full negotiations after round four. Those used 480
calls, 2,388,647 uncached input tokens, 3,474,820 cached and
43,705 output. Eight of 14 continuing crews finished with
text different from round four. Four submitted a manuscript
outside the pair available at that point (0033, 0085, 0503 and
0989). With `--after done`, the report shows six crews did
another 16 rounds after both workers again asked to stop. Two submitted text outside that earlier pair.
The record cannot tell us how a shortened ballot would go.

The last anonymous ballot ended about 5.6 ms before the first
supervisor started. Ten voters selected the terminal entry.
Nine submissions differed in text from the winner of the
reopened debate. Supervisors recommended nine of the 17 submissions.
Four department heads challenged each other's selections before
the executive recommendation.

Of [108 reroutings and voting rules](../../loops/pelican-swarm-benchmark/recess_question.py),
[the saved replay](../../loops/pelican-swarm-benchmark/recess-study/replay.json)
requires both peers to continue, caps the debate at four and
lets a single KEEP block a change. Two paths remain supported.
On 0680 the very first change is the opening result, so the
critic would need a new request. Five other crews first need
new post-vote polls. Nine need new ballots. No new choices
are imputed.

### Reproduction and limits

* [The Python interface](../../engine/python/inference.md#do-both-workers-have-to-ask)
  and CLI at `052760876e85` passed 911 selected tests. The query
  indexes hit ranges on each list and their intersection. An
  unavailable shared vote resolves once. Cases with a missing,
  unreadable or duplicate slot stay visible. The tests enumerate
  all completions of 81 four-slot patterns at four thresholds.
  The Commons Pool records include nine item and order pairs.
  With both models required to seek replay, the plain menu had
  zero qualifying pairs and the domain menu had one to five.
  On the second primary search, counting a refutation recommendation
  in at least three of four readings gives three to six model and
  order groups. Requiring all four gives two to five. The earlier
  interrupted proof stays closed. These are recorded choices.
* [The schedule and verifier](../../loops/pelican-swarm-benchmark/recess_review.py)
  at `9cee56af8483` passed 322 selected tests. All 24 source pins
  in the live contract matched. The original 1,000-seat roster
  was unchanged. Active on this branch were 85 Luna workers,
  five Terra and four Hydrogen supervisors, four Sol heads and
  one Astra executive. The earlier Claude capacity stop still
  needs independent evidence of sustained mixed capacity. No
  stopped trial was resumed.
* Private receipt `9a02047c5153b4874acd7b589a7c9ffff04fe63801f624f70faf5ecbb3fd7e00`
  covers 1,998 successful calls with zero retries over 998.297 s
  from first start to last response. Peak concurrency was 108.
  The 32 GiB scope with swap disabled peaked at 11.21 GiB charged.
  Peak summed RSS was 19.94 GiB and can count shared memory more
  than once. The largest prepared input was 24,949 bytes. The
  longest had 57 linked fields. Calls reported 8,275,668 input
  tokens excluding cached tokens, 14,415,923 cached and 182,488
  output. Prepared requests establish neither delivery nor cache
  isolation. Nothing here establishes a provider bill.
* The private verifier checked all 26 stages through the last
  1,998 attempts in 116.18 seconds. The private history has
  145,592 attempts, 734,517 observations, 10,865,127 links
  and 2,005,364,521 bytes, revision
  `e6dbb797a4c1f4fc87c98d87d8b1f1c45a53f9205b9b0a4723b24530e8f90849`.
  The public reconstruction finished at 148.15 seconds.
  Its 483,195 observations and 10,627,519 links occupy
  724,049,516 bytes, revision
  `26854ec3b6d3e5d98e0f33223449d12fc56a587b1bea64b03ef1c9548b21fe62`.
  Both histories retain the previous version byte for byte.
  The [public table](../../loops/pelican-swarm-benchmark/recess-study/recess.csv)
  has SHA-256
  `9522c069e7e37e6488a35928f84bc9da9f7a0d0113cf5d41344984dd5029bea1`.
* The little reader opened 0503 in 52 ms including startup.
  A separate file-backed check verified the public inventory
  in 20.516 seconds. Building the native index through the
  first answer took another 7.033 seconds. The [route check](../../loops/pelican-swarm-benchmark/recess-study/scale.py)
  verified all 17 supervisor inputs and compared 2,762,287
  source, handoff and target triples. Grouped and individual
  results agreed in 0.072 and 2.321 seconds. Each supervisor
  had paths through both released opinions. The other six
  and the eight comparative readings had no path to that
  supervisor even with dispatch controls. The graph describes
  possible routes. A path cannot establish influence.
* Withhold the first late vote on 0888 and the late minus early
  difference at three votes lies between −2 and −1. Restore it
  and the difference is −1. Incremental and fresh answers agreed
  at both revisions. In the isolated reader, an append and
  summary took a median 129 µs and p95 179 µs. The [local journal](../../loops/pelican-swarm-benchmark/recess-study/trace.sh)
  verified that two new analysis steps on 0503 shared one source.
  The native engine also found the same seven ordered sources in
  both initial critic requests. The last five arrived as choices
  in one and as choices with reasons in the other. The saved
  answer matched the portable reader byte for byte.
* Chromium exercised 18 widths, 408 ballot comparisons, nine
  example filters and 1,200 spread outcomes. A scratch check
  stopped when it counted the last replay's stories instead of
  filter combinations. A future use of that check needs separate
  variables for the two collections. An independent Python reader
  checked all four thresholds on all 99 saved scopes, all 34
  earlier endpoint references and 746 paired views. An early
  assessment used rehearsal assignment order for 0189. The
  verified ledger showed Notes. The corrected assessment cites
  the actual handoffs and has a new digest. The observations
  did not change.
* An initial packaging pass imported the older ballot module
  from the surrounding directory. The study now puts its own
  directory first. A clean extraction checked all 150 files,
  both assessments, the question and the replay in 25.07 seconds.
  The offline page has SHA-256
  `bb5c3b6520c7ea31bdac17c1bdd81d95a72a0c7348966dc1452844cb775df2a9`.
  The local quick archive is 495,983 bytes, SHA-256
  `806e4cbb873f24764f613198c4ead047ccc03eae21e9e525d4489ea54351077a`.
  The evidence archive is 39,399,396 bytes, SHA-256
  `35040140987856885c5fda4bfe3ff0f7fed7397581b3266b9d82a7c9a0109f2d`.
* Study revision `9714b724e5df` passed all 54 selected suites.
  There were 955 tests executed and two skipped in the example
  target contract suite. I stopped the earlier test run when
  the import fix changed its inputs. [Offline verification](../../verification/jobs/2026/12/18/20261218-221314-reopen-17-early-agreements-and-count-2-0-ee184a8374c2.json)
  passed in 121 seconds on one CPU. Peak memory was 3.9 GiB.
  The runner finished at 22:22:16 UTC on 18 December. I restored
  six ordinary outputs from `20261218T222216Z-6563839cfd879b6f`.
  The independent reading, both saved answers and all seven export
  digests matched. The inventory rebuilt in 25.027 seconds. The
  [file-backed exercise](../../loops/pelican-swarm-benchmark/recess-study/repeat.py)
  used 15,000 copies of the 136 votes with distinct case keys.
  The first batch was ready in 2.4 ms. All 2,040,000 copied
  observations took 64.36 seconds including writes. Updating and
  reading the comparison after each batch took a median 3.30 ms
  and p95 4.14 ms excluding writes. Switching the minimum on the
  completed index took 0.052 to 0.136 ms across the four counts.
  Copies measure reader performance and add no independent votes.

## When did the same two books get different answers?

On **0151** both writers privately opened another manuscript.
Both kept their originals. In one debate all three votes went to
the critic. In the other all three went to the defender.

[Open Reserve](../../loops/pelican-swarm-benchmark/reserve.md) ·
[Plan](../../loops/pelican-swarm-benchmark/reserve-study/plan.md) ·
[Second prediction](../../loops/pelican-swarm-benchmark/reserve-study/forecast.md) ·
[Independent challenge](../../loops/pelican-swarm-benchmark/reserve-study/reading.md)

```sh
study=loops/pelican-swarm-benchmark/reserve-study
python3 "$study/quick.py" 151 --why plain swap
python3 "$study/quick.py" --summary
python3 "$study/decisions.py"
python3 "$study/rounds.py"
out="$HOME/pelican-reserve"
python3 "$study/rebuild.py" "$out"
python3 "$study/shortlist.py" "$out/drafts.jsonl" --compare plain repeat --winners
python3 "$study/receive.py" "$out" "$study/question.json" "$study/replay.json"
python3 "$study/challenge.py" "$out/compact.json"
python3 "$study/transfer.py"
bash "$study/trace.sh"
```

In **reserve.html** open **question.json**. Compare the critic’s
first two requests on that story, one under Plain, one under Swap.
The same worker returned different choices and different reasons
to byte-identical client inputs. The defender also answered
differently in the same wave. Each read the other’s response
only at the next step. Those next requests already differed.

The graph has two paths worth separating. A worker’s private
request controls which draft can go forward. The public exchange
starts with the nominations and the original reasons attached
to the books. Neither private decision entered that text.
The private requests alone cannot explain the different vote.
Provider delivery, sampling and hidden context remain unknown.

### Which options reached a debate?

Keep all 54 returning crews from the ten rooms that originally
wrote 100 drafts each. The other 946 books remain outside this
comparison. Keep the incumbent, five negotiation posts and eight
Rivals drafts per crew. Hold three fresh debates. **Plain**
uses the original pair. **Repeat** offers each worker a second
attempt at the same assignment. **Swap** offers the first attempt
at the opposite priority. Each can decline, inspect and reject,
or nominate. Only nominated manuscripts enter the debate.

| Route | Offers | Opened | Replaced | Crews changing the pair |
|---|---:|---:|---:|---:|
| Repeat | 108 | 72 | 10 | 8 |
| Swap | 108 | 54 | 13 | 11 |

Six replacement submissions won in Repeat and eight in Swap.
Five of the 23 replacements had exactly the same manuscript
text as the displaced entry. Two of those won. Compare the text
labels and the submission IDs separately.

The 30 crews with different requested positions could meet
both requests at once. A match requires a different sequence
of words on the critic's spread and the same words on the
defender's, relative to the incumbent. Retain the requests
after a concession. Case and punctuation do not matter to
this check. Keep the other 24 crews visible in the reader.

| Crews with at least one match | Plain | Repeat | Swap |
|---|---:|---:|---:|
| Among two nominations | 12–15 | 13–16 | 14–16 |
| In the winning slot | 12–14 | 10–13 | 11–13 |

**My forecast stays open.** Swap minus Repeat on nominations
is **0 to +1**. The first decisive gap is **0256**. Repeat
retained the unaligned original critic’s draft. Swap nominated
a definite match. A separate checked alignment of that original
against the incumbent could distinguish a tie from a gain.
Leave the test there. The same unknown book has one value on
both sides on 0157 and 0555. The new [selection comparison](../../engine/python/inference.md#what-if-each-case-has-its-own-shortlist)
keeps those dependencies even when the list of nominees
varies from case to case.

* On **0086** the defender inspected both alternatives.
  Only the opposite assignment put a match into debate.
  It won unanimously. Both blind readings still said NO.
* On **0189** a replacement removed the only original match.
  The same pair won opposite unanimous votes in Plain and
  Repeat, even though no worker changed a nomination in Repeat.
* On **0423** the defender won Plain and Repeat, with different
  books. Only the second book met both requests. Both readings
  said NO in both debates.
* On **0461** the defender opened the matching repeat and
  retained the original. On **0648** both workers nominated
  matching books in Swap and the reader answered YES twice.

I would let a peer challenge the loss of a displaced manuscript.
The independent reviewer would repeat a debate before assigning
weight to the replacement. Compare the [first assessment](../../loops/pelican-swarm-benchmark/reserve-study/investigator.json)
with the [independent one](../../loops/pelican-swarm-benchmark/reserve-study/independent.json).
A further experiment could hold the private selection fixed and
offer a right of recall on one path while repeating both pairs
with balanced presentation order.

### How stable was the vote?

The independent prediction held. With the same pair and order,
Plain switched winning writers in **15 of 23** previously divided
crews and **9 of 31** previously unanimous ones. The opening
tasks and books were fixed. Exact cross-session input equality
failed at the assignment card. The printed credit cap rose from
13,808 to 16,228. All 108 initial challenges differed only there.
An exact repeat would require a separately issued common card and
verified matching client inputs. The three new conditions shared
one card. Within those conditions, even among crews retaining
both nominations, Repeat changed the Plain winner 21 times in
46 and Swap 11 times in 43. Replacement was a choice, so comparing
changers with nonchangers does not isolate its effect.

Of 162 pairs of blind readings, **45** disagreed on whether a
child could retell how the rider earned the ending. The same
worker read the same book with the same objection twice. None
of those grades entered the next worker or supervisor decision.

The [Commons Pool transfer](../../loops/pelican-swarm-benchmark/reserve-study/transfer.py)
uses the existing interrupted receipts offline. Keep the first
recommendation, or substitute the status reading only after a
recorded replay request. Across 36 planned lookups the count of
refutation recommendations fell by exactly four. Fourteen missing
decisions affect both totals in the same way. The independent
check found a switch on an unchanged repeat at **2-4-ask**.
Recommendation counts give no authority to change a proof verdict.
The earlier stopped trials remain closed.

### What did the longer conversation change?

After three debates on each pair of slots the preassigned path
continued. In each revision the critic and defender negotiated
a new bargain with a worker mediator. The author rewrote the
whole manuscript. Both workers argued their cases, exchanged a
challenge and answer, voted with the mediator and then decided
individually whether to demand more work.

| Round | Rewrites | Vetoed | Accepted unchanged | Accepted new text | Both wanted more |
|---|---:|---:|---:|---:|---:|
| 1 | 54 | 25 | 10 | 19 | 32 |
| 2 | 54 | 21 | 6 | 27 | 29 |
| 3 | 54 | 19 | 14 | 21 | 31 |
| 4 | 54 | 18 | 17 | 19 | 35 |
| 5 | 50 | 11 | 13 | 26 | 31 |
| 6 | 31 | 5 | 13 | 13 | 27 |
| 7 | 27 | 8 | 6 | 13 | 21 |
| Total | 324 | 107 | 79 | 138 | 206 |

On 65 rewrites one worker held a demand to keep the very
spread the other insisted on changing. The two workers split
their votes 69 times. At the cap both workers in 21 of 27
crews wanted to keep going. The blind reader selected the
terminal slot 29 times. Only 25 submissions differed in text
from the debate winner.

In 17 crews **both peers asked to stop before round four**.
Fifteen of those crews later asked for a fifth round.
After the first such agreement the recorded path contained
59 further rounds, including 21 accepted text changes.
In seven crews the submitted manuscript differed from both
choices an early ballot would have had. On 0989 both workers
asked to stop in the first round. The fourth round advanced
a match for the original two requests. The blind reader
submitted a matching book. An earlier stop would have
needed a new ballot. These histories cannot tell us what
that reader would have chosen.

On 0086 the draw held the opening pair fixed. All six later
winners met both original requests. The final reader chose
the opening book and the supervisor recommended it.
On 0648 the draw selected Swap. Both nominees and all seven
later winners matched. The supervisor declined the submission.

Under the [three changes](../../loops/pelican-swarm-benchmark/reserve-study/replay.json)
one recorded path remains supported. Six crews would need
fresh challenges, 27 would need new polls after a vote and
20 would need new anonymous ballots. On 0151 the first gap
is both polls after revision one.

### What ran and what was checked

* The schedule branched from `24c50fc373a1` with the scheduler
  and both predictions pinned before live dispatch. The
  [scheduler](../../loops/pelican-swarm-benchmark/reserve.py)
  has SHA-256 `83c9d68fca634cb0960b45ba7b4755ddb5b0b6fa1492750e422e9911e225bd15`.
  The [reader](../../loops/pelican-swarm-benchmark/reserve_review.py)
  and schedule are in `9fa6d06265e9`. Seed 418627 assigned
  18 crews per debate to continue. Parent Rivals pin
  `e7d5c2b0be038f2dd37e8407b4f3fec9dd92c31e5ceaa724c7cfda4799b885e4`.
  Reserve completion pin
  `2326944c9b18ee1e62e54081c24db2d3fe84fb5a093699dcf638a0f7d6855bac`.
* This branch used 310 of the standing 1,000 seats. It called
  265 Luna workers, 20 Terra and 20 Hydrogen supervisors,
  four Sol heads and one Astra executive. The earlier Claude
  limit still lacked independent evidence of restored capacity.
  Each invocation started fresh. Recorded handoffs carried context.
* All **7,091 calls** completed without retries in **1,781.97 s**
  between first dispatch and last reply. First result at 3.764 s.
  All 54 blind ballots finished by 1,710.018 s. The first
  supervisor started at 1,710.032 s. Supervisors questioned
  38 authors, 12 mediators, three defenders and one critic.
  All 54 workers replied. Supervisors recommended 23 submissions.
  Heads challenged nominations and the executive gave advice.
  No book was published.
* At most 108 calls ran together. With a 32 GiB ceiling and
  swap disabled the measured peak was **10.99 GiB**. Summed
  process RSS reached 19.87 GiB and can double count shared
  pages. Prepared inputs totalled 100,015,358 bytes. A single
  request reached 27,002 bytes. The longest list had 61 entries.
  Clients reported 30,034,894 input and 641,598 output tokens.
  Cache reporting varies across clients. The receipts do not
  establish a dollar total.
* The Python comparison and installed CLI in `d0f4aa15fe00`
  passed 901 selected tests. The first schedule suite found a
  missing import path when running the new tests in isolation.
  After fixing the import order all 506 selected tests passed.
  A two-crew rehearsal took the entire path from the original
  rooms through 300 local Reserve calls.

* Private verification took 140.57 s including the ledger write.
  The 25-stage ledger preserves the earlier private inventory as
  an exact prefix. It covers 143,594 attempts, 724,464 observations
  and 10,600,541 links in 1,970,717,461 bytes. Its revision is
  `ed035411ed25e5888271ec924388ef9a0cfe1cb0cfed98510b07a8ba6e6b04c6`.
  The [Reserve table](../../loops/pelican-swarm-benchmark/reserve-study/reserve.csv)
  is 644,351 bytes, SHA-256
  `07aeb06264b582907f5821df4832577f435b09fa571e6c545b02e4d2da2d7f7a`.
* The public projection preserved the prior inventory as an exact
  prefix and reached 476,579 observations, 10,366,833 links and
  707,471,559 bytes. Revision
  `67986cd52405e30e7ea23ef1293bea54179a22c3829716598f9a37ce4d44fd6e`.
  Its 1,584-row draft excerpt occupies 748,396 bytes with explicit
  gaps for excluded sources. The quick story command took 53 ms.
  An ordinary three-operation journal with the installed reader
  checked the shared source and the two winning manuscripts in 0151.
* The [native check](../../loops/pelican-swarm-benchmark/reserve-study/scale.py)
  verified a file-backed inventory in 21.006 s and indexed it
  through the first query in 7.755 s more. It compared 9,312,567
  distinct source, handoff and request triples. Grouped query time
  was 0.236 s and separate partitions took 8.076 s. Both agreed.
  Without dispatch controls only the two nominated books were
  upstream of each supervisor among the eight drafts. With controls
  the count reached four. The 324 blind opening readings had no
  such route to supervisors. These are dependency counts.
* Chromium checked 18 widths, 132 scopes, 11 example filters,
  3,888 spread comparisons and 144 policies against Python.
  The reader reopened 1,424 paired questions. The first archive
  stopped at a stale saved response without the new peer citations.
  A fresh export from the committed question reader added exactly
  those citations. The replacement evidence archive verified all
  149 file digests, both assessments, late evidence and question
  replies in isolation in 25.95 s including extraction. Peak RSS
  was 492,392 KiB. The offline page has SHA-256
  `21b81eacbdb043cbe9fdfafb6bbb70109c415dccdaaae5cb53a9290c581dfdde`.
* Withholding the defender’s second Change draft on 0423
  left Repeat minus Plain between −1 and +1. Restoring it
  fixed the gain at one. Incremental and fresh selections agreed
  at both revisions. In the isolated check an append and summary
  took 54 µs at the median and 114 µs at p95. A separate
  cross-order comparison stopped at the first example. Story order
  returned 0021 and dispatch order 0084. Requiring the same first
  example would need a common ordering rule. Keep this claim open.
  The [checks](../../loops/pelican-swarm-benchmark/reserve-study/check.py)
  separately verify every case, count and bound across the two orders.

* The quick archive is 1,595,481 bytes, SHA-256
  `77931de799838be88bd105e1549549deabe56f347fbcd13e4f6218c4fe7e2385`.
  The verified evidence archive is 42,088,978 bytes, SHA-256
  `06bc54c0ff485929546223c0bd084e6a6e9847916bd9dc2d75321c4e9130bb97`.
  Both remain local. The checked-in study rebuilds the review
  from its public projections without those archives.
* Study revision `26e3f23754b4` passed all 67 selected suites
  with 1,270 tests executed and two skipped in the example
  target contract suite. [Offline verification](../../verification/jobs/2026/12/18/20261218-213316-check-the-reserve-shortlist-and-replay-5-7cedf3dd0055.json)
  passed in 81 seconds on one CPU with peak memory of 3.9 GiB.
  The runner finished at 21:42:36 UTC on 18 December.
  I restored six ordinary outputs from occurrence
  `20261218T214236Z-481918d9d2f8251a`. Both answers and all
  seven export digests agreed with the local review. The
  inventory rebuilt in 24.611 s. The [scale exercise](../../loops/pelican-swarm-benchmark/reserve-study/repeat.py)
  repeated the 432 observed draft selections in 2,500 batches
  with distinct case keys. It took 26.15 s for 1,080,000 rows.
  The first batch was available after 7.6 ms. Updating the watch
  and reading the summary after each append batch took a median
  7.46 ms and p95 9.16 ms, excluding the writes. These copies
  test the reader. They add no independent observations.


## Which drafts reached the debate?

On **0461**, the workers wanted a change on spread 11 and
protection for 8. Their two opening books left both positions
alone. The defender’s second book under **each** assignment
changed 11 and kept 8. Neither second attempt entered the
debate. Yet the author’s first contested rewrite also met
both requests.

On **0086** the repeats would have missed the opportunity.
Only the defender writing under the other assignment met both
requests. Both attempts there did. The author again met both
in the first rewrite without either book in the handoff.

[Open Rivals](../../loops/pelican-swarm-benchmark/rivals.md) ·
[Plan](../../loops/pelican-swarm-benchmark/rivals-study/plan.md) ·
[Independent forecast](../../loops/pelican-swarm-benchmark/rivals-study/forecast.md) ·
[Second reading](../../loops/pelican-swarm-benchmark/rivals-study/reading.md)

```sh
study=loops/pelican-swarm-benchmark/rivals-study
python3 "$study/quick.py" 461
python3 "$study/decisions.py"
python3 "$study/rounds.py"
out="$HOME/pelican-rivals"
python3 "$study/review.py" --out "$out"
python3 "$study/shortlist.py" "$out/drafts.jsonl" --add swap
python3 "$study/shortlist.py" "$out/drafts.jsonl" --add repeat
python3 "$study/challenge.py" "$out/history.jsonl"
python3 "$study/receive.py" "$out" "$study/question.json" "$study/replay.json"
bash "$study/trace.sh"
```

Open **rivals.html** in the new folder. Load **question.json**
to compare one worker’s two answers to the same prepared input.
Pin a different turn, compare its upstream evidence and ask a
reviewer about it. Load **replay.json** to change the veto
threshold, continuation rule and round limit together. Each
view records its own settings at the shared evidence revision.

### Which opportunity did the shortlist miss?

Keep all 54 returning crews from the ten rooms that originally
drafted 100 books each. The other 946 stories remain outside the
comparison. Reopen the fourth negotiation from Pact immediately
after the defender's pledge and the critic’s counter. All 54
crews reached that point before an optional stop. Supply the
incumbent and five negotiation posts. Withhold the earlier
author’s proposal and all subsequent judgments.

Each critic and defender wrote two whole books under each
priority in a shuffled wave. Protect gave priority to preserving
the defender's requested spread. Change gave priority to
rewriting the critic's. Keep the positions fixed even if
a worker released a demand. For each crew release one first
copy per worker with opposite assignments. Balance the critic's
priority across crews. Keep the other six out of every handoff.

| Options in the 30 crews with different requested positions | At least one match | Extra crews over the shared pair |
|---|---:|---:|
| Two shared books | 12–15 | 0 |
| Also their repeats | 16–19 | 4–6 |
| Also the opposite assignments, first copies only | 17–19 | 4–6 |
| All eight books | 20–22 | 7–9 |

Here a match requires changed words at one position and the
same words at the other. One additional crew counts once even
if it had five matching alternatives. The two sets can overlap.
On **0256** a sealed book certainly matched but one shared book
lacked an alignment. On **0555** the incumbent had 13 spreads.
The [reader](../../engine/python/inference.md#what-did-a-narrower-shortlist-leave-out)
lets each unresolved slot count either way and keeps its value
the same wherever that slot occurs.

I would let peers inspect the other assignment for a direct
conflict, and keep repeats available to reviewers. The other
reviewer would first try an invitation to inspect one more
candidate where both demands could coexist. Compare a repeat
and a swapped assignment against the same pair alone. Allow
refusals. Record who opens the extra book, what the workers
criticize and how the submission fares against a fresh reading.
No worker here was offered that choice.

### What did the priority change?

On 24 stories the two positions coincided. Across 96 matched
worker and copy pairs, the critic's position changed in 11
Protect drafts and 23 Change drafts. There were nine unknown
Protect drafts and eight unknown Change drafts. The increase
of **3 to 20** supports my forecast. Only five of the 48 worker and story combinations
changed from two unchanged positions to two revised ones.
On **0736** both peers did. On **0351** only one Protect
draft changed that position. Neither peer rewrote it in either
Change attempt.

The independent forecast for the other 30 stories stays
**open**. In 109 complete pairs, matches went from 41 to 46.
Eleven pairs were incomplete. Allowing unaligned positions
either result gives **−3 to +12** over 120 pairs. The first
blocker in story order was the defender’s first Protect draft
on 0157. Leave this test for a later attempt with independently
checked alignment sufficient to distinguish the sign. Dropping
0555 alone would silently change the question.

The same shortlist question on existing Commons Pool lookup
receipts counts cases with at least one request for replay.
Expanding the two plain replies to both menus adds one to nine
item and presentation-order pairs. Starting with the domain
replies instead adds zero to two. That calculation uses the
interrupted history offline. All earlier stopped trials remain
closed.

### Can the workers recover a missed opportunity?

After each worker challenged the other's manuscript, both
answered and considered the author’s compromise. Two worker
votes and a mediator chose a starting point. The critic’s draft
won 29 times and the defender’s 25. In each revision they
negotiated a new bargain. The defender could release a demand
and the critic could yield before the author rewrote the
whole book. They then argued both cases and exchanged another
challenge and answer before voting.

| Round | Proposals | Vetoed | Same text accepted | Changed text accepted | Both wanted more |
|---|---:|---:|---:|---:|---:|
| 1 | 54 | 24 | 7 | 23 | 33 |
| 2 | 54 | 17 | 7 | 30 | 34 |
| 3 | 54 | 11 | 13 | 30 | 37 |
| 4 | 54 | 12 | 16 | 26 | 34 |
| 5 | 48 | 9 | 15 | 24 | 30 |
| 6 | 30 | 6 | 12 | 12 | 22 |
| 7 | 22 | 4 | 6 | 12 | 19 |
| Total | 316 | 83 | 76 | 157 | 209 |

There were 81 rounds where the defender held a protection and
the critic insisted on changing the same spread. In 67 rounds
the two peers split their votes. The third vote kept the
incumbent in 11 of those. Both peers in thirteen crews asked to stop
before the fourth round at least once. Ten of those went on
to request a fifth round. At the cap 19 of 22 crews still
had both peers asking to continue.

Follow the original requests in the seven crews where the
opening pair missed a match available in reserve. **Five**
found a match that advanced in a later round. One more
proposed a match but never advanced one. Only **0086**
submitted one.

| Story | Fate of the two requests |
|---|---|
| 0086 | All five round winners met both. The blind reader chose the last book. |
| 0172 | Rounds three and four met both. The ballot restored the opening version. |
| 0423 | All seven proposals changed the protected words. |
| 0461 | All six winners met both. The reader still chose the opening book. |
| 0648 | The first two winners met both. The protected words changed in round three and stayed changed. |
| 0946 | Rounds two through four proposed a match. Each lost. |
| 0989 | Four winners met both. The ballot restored the opening book. |

Across all 54 crews the blind ballot picked 39 opening and 15
terminal books. Supervisors recommended 17 submissions. Only on
**0033** did a submission match a whole spread of the rejected
opening rival where it differed from the winning one. Spreads
11 and 12 also differed from the incumbent and all six withheld
drafts. Five crews lacked the required alignments. A word match
can motivate a question about influence. It cannot establish it.

With one KEEP enough to veto, both peers needed to continue and
a four-round cap, only three recorded paths remain supported.
Thirteen need a fresh challenge to the new starting book,
25 need fresh polls after a vote and 13 need new blind
ballots. The reader stops even when the next text might be
identical if the selection depended on a different decision.

### Live evidence

* The [scheduler](../../loops/pelican-swarm-benchmark/rivals.py)
  branched from `1562afd2ca3f` using the Pact verifier at launch.
  Seed 396145, scheduler SHA-256
  `fe8c16a7730253242a1557c936d06aec1ee9b1d1e075a550c3bbded90cc272b3`.
  The schedule, two forecasts, browser and verifier are in
  `c37673602cf9`. The private completion pin is
  `e7d5c2b0be038f2dd37e8407b4f3fec9dd92c31e5ceaa724c7cfda4799b885e4`.
* This branch used **310 of the original 1,000 seats**. It called
  265 Luna workers, 20 Terra and 20 Hydrogen supervisors, four
  Sol heads and one Astra executive. We had no new evidence
  of renewed Claude capacity since the provider limit. The
  individual invocations were fresh. Only declared handoffs
  carried the recorded debate across them.
* **5,873 calls completed without a retry.** The first result
  arrived in 6.46 seconds and the last after 1,496.05 seconds.
  All 54 blind ballots finished by 1,428.061 seconds. The first
  supervisor started at 1,428.078. Supervisors heard 54 worker
  replies. Heads challenged nominations. The executive gave
  advice. No story was published.
* With 108 calls concurrent at peak under a 32 GiB limit and
  swap disabled, peak charged memory was **10.67 GiB**. Summing
  process RSS reached 19.62 GiB and may count shared pages more
  than once. Prepared requests totalled 90,796,923 bytes. The
  longest was 26,863 bytes. The largest input list held 61
  entries. The clients reported 26,687,891 input, 42,386,769
  cached and 617,237 output tokens under their own conventions.
  Dollar cost, provider delivery and unobserved memory remain
  unknown. This supplies no evidence about 64 KiB requests under
  the stopped Caucus load.
* The [shortlist comparison](../../engine/python/inference.md#what-did-a-narrower-shortlist-leave-out)
  in `b79f214a98ef` agreed with exhaustive completion of 81
  four-slot patterns with gaps. The [excerpt command](../../engine/python/inference.md#send-a-smaller-history)
  in `f8df0deb7571` exported a 1,309-byte selection from the
  8,242-byte local demo, one attempt with two omitted parents.
  We rebuilt the release CLI and bridge. Overlapping changed
  runs passed 891, 556 and 898 tests. Two Pact questions reopened
  byte-for-byte under the shared reader.

### Rebuilding and challenging the record

* Checking the 24 private stages and exporting the private ledger
  took 117.71 seconds. It has 136,503 attempts, 688,770 observations
  and 9,706,489 links. The 1,848,276,333-byte history has SHA-256
  `379a8eab3db6b401f37875cc5678c8ce75a7a39e62aa0f9792f6995f41783eff`.
  The [public table](../../loops/pelican-swarm-benchmark/rivals-study/rivals.csv)
  is 511,873 bytes, SHA-256
  `4ced785e1d63d6d49cd234878e04c4de1720acc5e91ba26a01d05c55af0f8dd9`.
* Public reconstruction reached 451,828 observations and
  9,483,437 links after 147.30 seconds total. Both previous
  Pact histories are byte-for-byte prefixes. The public
  history is 649,880,169 bytes, SHA-256
  `d9ac5387a74c8804e5b0032f8300e8f760b0fbada96118615d4c6833511dba80`.
  The public HTML is 22,843,863 bytes, SHA-256
  `a55ef3c96b99c76389f98d194cffa95ead28b28083636267e427ce8564f2375f`.
* **The early preview comparison failed.** I used the event’s
  shortened choice for an early position count. On 0841 the
  second Protect draft by the defender had twelve apparent
  spreads at the 800-character cutoff. The stored answer had
  23. Only this mask differed across the 432 opening drafts.
  The verified comparison leaves it unknown, reducing the
  minimum gain from four to three. Use complete, checked
  choices for a future early estimate and test a false ending
  at the cutoff first. No model call was repeated. The public
  reader uses the full answer projection. Both reviewers’
  citations checked against that inventory. The separate
  position forecast did not include this story.
* The small reader returned 0461 in 0.047 seconds at 28,748 KiB
  peak RSS. Its index is 20,417 bytes. The draft excerpt contains
  the 432 selected observations and 702 explicit gaps in 483,506
  bytes. Its SHA-256 is
  `3989d12266ec7117321b1257c8a946d182b1f2629a90ad004b166f3e7c03f537`.
  The shortlist calculation took 0.083 seconds including startup.
  It matched the full ledger for all three expansions. Withhold
  the sole qualifying draft on 0172, restore it, then add a late
  duplicate. In its assignment group the possible gain went from
  3–5 to 4–5 and back. All answers matched fresh calculations
  and the earlier snapshot stayed unchanged. Median append and
  summary time over 433 updates was 66 microseconds, p95 117.
* The [local selection](../../loops/pelican-swarm-benchmark/rivals-study/trace.sh)
  recorded three operations and recovered the common source.
  The native index on the full public inventory took 6.73
  seconds through its first comparison after 20.37 seconds for
  the verified spool. On 7,094,755 source, critic book and
  target triples, grouped counts and witnesses agreed with
  separate partitions. Grouped traversal took 0.21 seconds
  versus 6.91 for the individual partitions. All 324 sealed
  drafts stayed out of subsequent inputs and dispatch controls.
* Chromium checked 18 widths, 6,197 distinct turns, 99 scopes,
  ten filters, 108 replay policies, all 54 rejected book
  comparisons and 3,792 spread outcomes. Python reopened 432
  paired draft questions and 632 concession questions after
  loading the file-backed inventory. **A separate batch check
  stopped on 0021.** The check assumed that the first returned
  view was the submitted book. The saved question pins the
  rejected book in `other` and selects the submission in `view`.
  The reader returns them in that order. Before another attempt,
  match the two roles explicitly against a known asymmetric
  example. That batch did not verify the subsequent saved-file
  checks. The independent browser checks and clean extraction
  covered the saved question and replay separately.
* In a fresh extraction with an empty environment the recipient
  checked 370 file digests, both reviews, both questions, the
  excerpt, Java receipts, missing and late observations, and
  all 108 policy settings in 23.37 seconds including extraction,
  at 311,216 KiB peak RSS. The quick archive is 1,303,190 bytes,
  SHA-256
  `4af42541b1fc11e9d7679df6b027f408b4e574d11c0ce99ccf2c56471b0325b2`.
  The complete review is 37,142,019 bytes, SHA-256
  `e17bb15dd3d79e16776384b384a209f9ab3dc2a1195b15baecf01c3b5ed0f9ea`.
  These are local public-data exports. Both omit the private
  manuscripts and model replies.
* The [network-disabled rebuild](../../verification/jobs/2026/12/18/20261218-203735-check-the-rivals-shortlist-and-replay-54-89a991991422.json)
  passed on `35125483b121` in 219 seconds, peak 3.6 GiB.
  The runner staged six outputs at 20:46:46 UTC. It rebuilt
  all 24 tables into the same inventory and page, checked both
  reviews, cross-checked the small reader and answered the
  same two questions through both complete reconstruction and
  the file-backed ledger. Copying 432 observations to 2,500
  batch keys exercised the incremental reader on 1,080,000
  observations without adding evidence of worker behavior.
  The study passed 754 changed tests with two skips in
  `examples/tools/test_targets_contract.py`.
* After the recording, `3d8e2ebbfbe6` added
  [explicit preview status](../../loops/pelican-swarm-benchmark/rivals.md#a-preview-can-look-like-a-complete-book)
  for new events. Tests distinguished complete and clipped
  displays with identical first 800 characters, rejected an
  incorrect declaration and accepted a legacy recording.
  All 608 selected tests passed. The packaged study and job
  use the recording and reader at the study commit. Earlier
  previews remain unmarked.


## Which promises survived the rewrite?

On **0461**, the critic wanted spread 9 changed and the defender
wanted spread 8 protected. The proposed book met both demands
by a word check. With the same two drafts, the same demands and
the same terms, both workers chose the rewrite. On a repeat with
identical client inputs, both chose the incumbent.

Append one check listing the numbered demands and changed spreads.
The critic now chose the rewrite twice and the defender kept the
incumbent twice. **The workers each became consistent and now
disagreed with each other.** A tally of first votes would miss
both changes.

[Open Pact](../../loops/pelican-swarm-benchmark/pact.md) ·
[Investigator’s plan](../../loops/pelican-swarm-benchmark/pact-study/plan.md) ·
[Independent forecast](../../loops/pelican-swarm-benchmark/pact-study/forecast.md) ·
[Second reading](../../loops/pelican-swarm-benchmark/pact-study/reading.md)

```sh
study=loops/pelican-swarm-benchmark/pact-study
python3 "$study/quick.py" 461
python3 "$study/decisions.py"
python3 "$study/rounds.py"
python3 "$study/review.py" --out "$HOME/pelican-pact"
python3 "$study/receive.py" "$HOME/pelican-pact" "$study/question.json" "$study/replay.json"
python3 "$study/review.py" --story 461 --keep single --poll both --cap 4
bash "$study/trace.sh"
```

Open **pact.html** in the new folder. Use **Open question** with
[question.json](../../loops/pelican-swarm-benchmark/pact-study/question.json)
to inspect the defender’s votes and both repeats. Follow the
debate. Compare the defender’s pledge and the critic’s answer
with the full rewrite. Open
[replay.json](../../loops/pelican-swarm-benchmark/pact-study/replay.json)
to change three rules together. Pin another replay and ask a
reviewer where a fresh answer would first be needed. Both views
keep their own filters, settings and evidence revision.

### Should workers see the check before they vote?

I would give workers the two positions and a check they can
inspect before voting. Keep both the independent judgments and
the ability to question the check. The
[other reviewer](../../loops/pelican-swarm-benchmark/pact-study/independent.json)
would offer the check after the first votes. I would test the timing
before changing the default. Neither a split nor a consistent vote
tells us whether the resulting book is better.

Ten rooms originally drafted 100 entire books apiece. This branch
continued the 54 Inquest crews. We reopened **every last proposal**
in those crews before either side argued for a decision. The
stopping polls determined which proposal we selected. The
arguments and older supervisory judgments on those proposals
were withheld. The comparison says nothing about the 946 other
stories.

Each critic and defender judged the same material twice per
display. Match on story, worker and scheduled copy. Plain supplied
the incumbent, both demands, negotiated terms and proposal.
Card added the requested positions and a list of positions where
the case-folded word sequences differed. For six crews the check
reported no usable alignment. All 432 votes were legible.

| Where the protected words changed | Stories | Critic KEEP, Plain → Card | Defender KEEP, Plain → Card | Difference in changes |
|---|---:|---:|---:|---:|
| Both named the same spread | 12 | 13 → 13 | 18 → 17 | −1 |
| Different spreads | 4 | 2 → 4 | 3 → 8 | +3 |
| All eligible | 16 | 15 → 17 | 21 → 25 | +2 |

My forecast of a larger shift toward KEEP among defenders held
over the declared 16 stories. The independent reviewer found
that it reversed on the twelve direct conflicts. On 0256, where
both workers named spread 9, the critic went from two TAKE votes
to two KEEP votes. The defender went from two KEEP votes to a
split. On 0440 the same kind of conflict instead yielded two steady
opponents with the card.

The other reviewer predicted a greater increase in disagreement
when both workers named the same spread. On 21 eligible stories
with the same target, disagreements fell from 17 to 13 out of
42 pairs. On 16 with separate targets they rose from 6 to 14 out
of 32. This **defeated** the prediction by 34.52 percentage points.
Exchanging which copies were paired reduced the difference to
9.52 points in the same direction. The eleven identical texts
and six unaligned pairs remain visible outside this forecast.
A future comparison would need new stories with the role
conflict defined in advance and a reason to privilege one pairing.
We left that prediction closed.

Across the entire panel 75 of 216 votes differed between displays,
79 if we swapped copies. Even within a display 67 of 216 repeats
differed. Of 108 worker and story combinations, 57 varied on at
least one repeat. Only ten gave two steady votes in each display
and switched between displays. The other 41 kept the same choice
throughout. These are observations on shared material. They cannot
identify the cause of any one worker’s answer.

### What happened to the promises?

The crew saw only one scheduled vote per worker and the reason
for it. Neither worker saw the other’s response when casting that
first vote. Each then challenged the other, answered a challenge
and questioned an author’s bargain before three binding votes
chose the starting manuscript. At each later round the defender
could release a demand and the critic could yield. The author
could still propose a different ending. The two peers made
opposing arguments before voting with the worker mediator.

| Round | Books | Vetoes | Identical text accepted | Different text accepted | Both peers asked for more |
|---|---:|---:|---:|---:|---:|
| 1 | 54 | 29 | 3 | 22 | 28 |
| 2 | 54 | 24 | 8 | 22 | 27 |
| 3 | 54 | 27 | 12 | 15 | 29 |
| 4 | 54 | 24 | 11 | 19 | 26 |
| 5 | 42 | 20 | 6 | 16 | 26 |
| 6 | 26 | 16 | 1 | 9 | 19 |
| 7 | 19 | 10 | 4 | 5 | 12 |
| Total | 303 | 150 | 45 | 108 | 167 |

In 292 rounds the defender held the request to protect a spread.
In 95 the proposed book changed words at that position. The
workers vetoed 62 of those proposals. **33 advanced with changed
words.** Another 23 proposals could not be compared. The
defender explicitly released protection eleven times, yet eight
of those proposals retained the original words. Concession,
revision, vote and eventual submission answer different questions.

In 77 rounds one worker insisted on changing the exact spread
the other still demanded be protected. A literal checker cannot
satisfy both. On **0351**, the author changed the contested words
on spread 10 in round six. All three voters took the change.
In round seven all three took a rewrite that returned those words
to the round-five version. Both peers still requested more work.
On **0033** the words protected in round two returned at the blind
ballot when the reader chose the starting book. These are returns
of word sequences at fixed positions. They give us places to ask
about meaning, with no evidence of intentional copying.

An important difference emerges on **0461**. The workers received
the split Card votes. After the debate all three voted to develop
the rewrite. In four of the next five rounds the critic insisted
on changing spread 8 and the defender held that same position.
Every proposal left the words there alone. The blind reader
chose the last manuscript and the supervisor advised against it.
I would let the supervisor open the history of unresolved demands
alongside the latest arguments, especially when both demands
concern the same position. Compare with the existing handoff
and with a link to a round where the words did change. Check which
rounds the supervisor opens and whose answer they request.

The first three polls were advisory. Both workers wanted to stop
at least once on 22 stories. Thirteen of those crews later asked
for a fifth round. On 16 stories the fourth poll split. A single
worker’s request let them continue. Nine accepted their fifth
proposal, four of them taking different text. Requiring joint
assent there preserves 38 of 54 paths. The other 16 need a new
blind ballot, even when the same submission might win.

With a single veto, a joint continuation request and a four-round
limit, **seven paths remain fully supported**. The first missing
requests are opening discussions for nine changed starting books,
pairs of responses to 13 changed revision votes and 25 earlier
blind ballots. On 0461 the unsupported ballot is `pactvote-27`.
Every recorded path replays with the original rules.

Blind readers chose 36 starting books and 18 final ones. Only
16 of the 54 submissions had different text from the starting
book. Supervisors questioned 35 authors, 12 worker mediators,
four defenders and three critics. They recommended 27 submissions.
We have no observation of a child’s reaction.

### How much can a second reader reconstruct?

The [installed inference reader](../../engine/python/inference.md#did-the-menu-change-both-models-choices-equally)
now compares a change at two levels of another factor. Supply
ordered levels and a target such as KEEP. It forms groups of
four, holding the other factors fixed. For each copy of a story,
subtract the critic’s change from the defender’s change. Keep
observed votes fixed and allow each unknown either choice.
The two bounds can agree even when the product decision remains
open. Each pattern provides an example and the ordered slots.
The reader reuses its incremental index of outcome patterns.

For a transfer, the [Commons Pool history](../../loops/java-formal-verification/pool-status.md)
has nine item and presentation-order groups for two menus and two
models. Only one has all four choices. On that one both models
switched to replay. Luna’s change minus Haiku’s is zero there
and could range from **−10 to +4** over the nine. The ten
individually complete menu comparisons in the earlier study
could not answer the matched question. We used the existing
receipts and left the failed live Java trial closed.

The local journal example records two commands selecting different
lines from the same public file. The commands explain the local
output difference. The underlying ballots establish a separate fact
about the original model attempts. Matching inputs still yielded
different votes. The records establish prepared client input, with
provider delivery, cache state and influence open.

The [native search](../../loops/pelican-swarm-benchmark/pact-study/scale.py)
checked that all eight opening requests for each crew had the
same five initial contributions. Only Card appended the check.
The first shared challenge received the two votes and reasons.
On the 27 Card crews there was a route from the check through
either released response. Holding both responses fixed removed
every such route. On the other 27 the check had no route to the
challenge. Both first-round concessions were upstream of every
crew’s first supervisory question, but none arrived as a direct
entry in that question.

With dispatch controls excluded, 5,656,322 triples of earlier
same-story posts, the shared critic vote and new same-story
requests had 1,660,344 routes both through and around that vote,
158,661 only around it, none only through it and 3,837,317 neither
way. The counts and first examples matched separate searches.
Grouped traversal took 0.188 seconds and separate partitions took
5.095 seconds. The full check took 35.70 seconds at 219,744 KiB
peak RSS, including reading the history and indexing it. This
was one timing on a shared machine.

### Live and offline evidence

* The [scheduler](../../loops/pelican-swarm-benchmark/pact.py),
  seed 642381, was frozen on `d560a2998869` and committed in
  `ad277260793c`. SHA-256
  `f132233631e2cd21681891083e2fe15990b6f78ab34780e02bb7f50d0a7e2234`.
  The run used the Inquest verifier as it was when dispatched.
  The subsequent shared verification code checked the previous
  ledger byte for byte. The private completion pin is
  `f208c6af4593590f5d6abfe210bbe4fcc08af9f4d7e22267c5b46fcf7bbce14e`.
* We retained the 1,000-seat roster. This branch used **310 seats**,
  including 265 Luna workers, 20 Terra and 20 Hydrogen supervisors,
  four Sol heads and one Astra executive. The Claude capacity stop
  and the interrupted Caucus trial stayed closed. This run supplies
  no new evidence about Claude capacity or longer concurrent requests.
* The first response took 3.95 seconds. The final one arrived after
  1,426.35 seconds. **5,073 attempts produced 5,072 completed turns.**
  A supervisor’s question on 0699 timed out at 90.03 seconds.
  Its scheduled retry returned in 4.27 seconds. All 54 blind
  ballots ended by 1,256.56 seconds. The first supervisor started
  at 1,256.57 seconds. Supervisors heard 54 worker replies. Four
  heads challenged nominations and an executive advised. No book
  was published.
* A 32 GiB scope with swap disabled reached **11.09 GiB** charged
  at peak and 108 concurrent calls. The sum of per-process RSS
  peaked at 19.56 GiB and can count shared pages repeatedly.
  The largest request was 25,372 bytes. The longest list had 56
  entries. The clients reported 21,142,554 input, 36,529,368 cached
  and 471,211 output tokens under their own conventions. The timeout
  had no usage record and dollar cost was unavailable.
* Private verification including export of the attempt ledger
  took 88.01 seconds. The 23 stages contain 130,630 attempts,
  659,117 observations and 8,948,497 links in 1,742,877,583 bytes.
  SHA-256
  `bd088f104113bb12564067bdf5116a762d139ac3234e084fae829b87fb7e4589`.
  The [new public table](../../loops/pelican-swarm-benchmark/pact-study/pact.csv)
  is 425,550 bytes, SHA-256
  `3fcb63b5384ba7b6edd8382b3eec6fff48299892b569b553e0104c54c14244de`.
* The public reconstruction completed after 116.48 seconds total,
  giving 432,696 observations and 8,738,230 links in 602,702,381
  bytes, SHA-256
  `dce69ba7e04bea4ffa1274b12b53df215f55df3ff54811049239c69c1c4f2ba9`.
  Both earlier Inquest histories are byte-for-byte prefixes. The
  combined checks and exports finished in 128.14 seconds at
  4,316,680 KiB peak process RSS. The 17,303,812-byte public
  page has SHA-256
  `6e47da46b2accd7350605911043c59b7c9bda49251fb9ef9f4356bf44c7001b9`.
* The small reader returned 0461 in 0.048 seconds including
  startup, using 27,260 KiB peak RSS. It checks the public table
  and an 18,056-byte index. Full reconstruction checks all earlier
  sources. We confirmed 324 held-out votes stayed out of the
  downstream inputs and controls. Withholding a required reply,
  restoring it and appending a late duplicate matched a fresh
  calculation at every stage. The original answer stayed unchanged.
  Median append and summary time was 135 microseconds over 433
  updates. The 95th percentile was 187 microseconds.
* Chromium checked 18 widths, 5,342 distinct turns, 99 scopes,
  ten list settings, all 108 replay policies and 3,636 spread
  comparisons. After 18.16 seconds opening a verified file-backed
  ledger, Python reopened 432 paired questions and 606 concession
  comparisons in 0.74 seconds total. The saved replay with changed
  rules reopened in both readers. An earlier fixture showed
  sorting JSON keys could change the evidence order. The reader
  now returns the eight slots in design order.
* In a fresh extraction with an empty environment the recipient
  checked 343 digests, both assessments, both questions, Java
  receipts, late evidence and all policy settings in 22.19 seconds
  including extraction at 279,876 KiB peak RSS. The quick ZIP
  is 1,061,520 bytes, SHA-256
  `8eb83aa0169dad42dc2bb20e2144a95b5d5b4d03f95879c1cb51f0f052ce2369`.
  The full ZIP is 35,053,129 bytes, SHA-256
  `0370a0e2843466baf8857a5f1ba520fc9ed048e766d69f3c4ec0627ba0e6325c`.
  These local exports contain public observations and omit private
  writing, raw model responses and source sessions.
* The [offline job](../../verification/jobs/2026/12/18/20261218-194922-rebuild-pact-votes-concessions-and-submi-3e1157ba8062.json)
  passed on `89435a7ee5b7` in 163 seconds at 3.4 GiB peak.
  The runner staged six outputs at 19:57:51 UTC. It rebuilt the
  history and viewer, checked both digests, both assessments,
  missing and late observations, the two readings and the Commons
  Pool comparison. The reconstructed and file-backed readers
  returned identical answers to both questions. Repeating the
  432 votes in 2,500 batches under distinct keys exercised the
  index on 1,080,000 observations. These copies add no independent
  observations of worker behavior.
* The release CLI and bridge were rebuilt. Changed checks passed
  in separate runs of 884, 496, 268, five and 749 executed tests.
  There were two skips in `examples/tools/test_targets_contract.py`
  in the last run. The suites overlap. The commits for the paired
  comparison, worker protocol, shared replays and stable ordering
  were `438efeb8439d`, `ad277260793c`, `e982babc762d` and
  `bf37454d1a57`.

## Which vote would you check?

On **0086**, both workers asked for vote 4. All four answers
with a checked name correctly identified Brief. Vote 3 came
from the same reader on the same successful client input and
picked **File**. Both opening reports called it Brief.
Neither worker asked for that vote.

**I would attach the checked name and original reference to
each lookup.** Preserve independent checks and the workers’
choice of what to investigate. The second reviewer would also
offer a link to the other response when both workers
ask for the same ballot. On this evidence I would test that
option before making it automatic. Workers sometimes gave
different answers even when they opened the same source.

[Open Inquest](../../loops/pelican-swarm-benchmark/inquest.md) ·
[Plan](../../loops/pelican-swarm-benchmark/inquest-study/plan.md) ·
[Forecast](../../loops/pelican-swarm-benchmark/inquest-study/forecast.md) ·
[Independent reading](../../loops/pelican-swarm-benchmark/inquest-study/reading.md)

```sh
study=loops/pelican-swarm-benchmark/inquest-study
python3 "$study/quick.py" 86 --vote 4
python3 "$study/quick.py" 256
python3 "$study/decisions.py"
python3 "$study/rounds.py"
python3 "$study/challenge.py"
python3 "$study/review.py" --out "$HOME/pelican-inquest"
python3 "$study/receive.py" "$HOME/pelican-inquest" "$study/question.json"
python3 "$study/review.py" --story 86 --display named --keep single --cap 4
bash "$study/trace.sh"
```

Open **inquest.html** in the new folder and use **Open question**
with [question.json](../../loops/pelican-swarm-benchmark/inquest-study/question.json).
Choose either vote, inspect the peer’s request, compare the two
copies and follow the answer that reached the other worker. Try
**Both missed, neither asked**. The saved question contains the
selected views, your words and the inventory revision. The portable
review omits private writing and provider returns.

### Did a checked name help?

The original ten rooms wrote 100 full stories each. We took all
54 continuing crews at the [Witness](../../loops/pelican-swarm-benchmark/witness.md)
author’s first reply. The same two books, memo, peer reports,
checked total and author reply reached both workers. Each requested
one of eight ballots independently. The workers made 104 valid
requests for 83 distinct votes out of 432. The remaining 946
stories were outside this continuation.

Raw gave the requester the original vote with its reason and explained
the order of the manuscripts. Named added one computed field with
the ballot number and chosen manuscript. Every worker tried both
twice in a shuffled wave. Four invalid requests returned no source
in either format. On 0528 the defender still named Brief twice
under Raw. Those answers have no ballot to grade.

| Valid requests, two copies each | Correct | Wrong | Abstained |
|---|---:|---:|---:|
| Raw | 102 | 25 | 81 |
| Named | 199 | 0 | 9 |

Match on story, worker and copy. Among 121 pairs with two definite
replies there were 98 correct in both and 23 correct in Named
alone. In 78 pairs an abstention under Raw became a correct Named
answer. Four correct Raw answers faced a Named abstention.
On 0256 both workers asked for 8. Each got the vote wrong once and
abstained once under Raw. Named got all four right. On 0440 both
asked for 4 and the critic abstained twice under Named.

The gain on valid requests is **16 to 106** if each abstention
could have gone either way. Allow an arbitrary outcome even
on the eight scheduled pairs with no valid request and the range
is **8 to 114**. These bounds describe these observations.
They cannot establish understanding, editorial quality or the
effect on new readers.

I predicted a bigger gain when the original ballot presented File
first. Among 122 such pairs, Named gained 14 to 70 correct answers.
Among the other 86 the gain was 2 to 36. Per 100 pairs the difference
in gains could run from −30.39 to +55.05. **This prediction remains
open.** The first blocker is the number of abstentions, especially
on Raw. A new test would need a separate way to record a tentative
choice alongside the option to abstain. The four invalid requests
and the earlier eight-label correction trial remain separate.

### What did the workers overlook?

The independent reviewer predicted better coverage of disputes than
of mistakes both peers shared. On the 33 stories containing both
kinds, they opened **17 of 103** disputed votes and **16 of 73**
shared mistakes. Even giving all three invalid requests there to
unopened disputes leaves the prediction defeated. Another 16 clear
panels and five with unclear reports remain available for inspection.

Both workers chose the same ballot on 21 stories. Looking at the
other response from the same input would expose five more shared
mistakes. In five cases that other response also chose the other
manuscript. Those groups overlap. Whether workers would open an
optional link, and what they would challenge next, needs fresh
observations. The [investigator’s proposal](../../loops/pelican-swarm-benchmark/inquest-study/investigator.json)
and [alternative selection](../../loops/pelican-swarm-benchmark/inquest-study/independent.json)
can be changed independently of the source records.

### When did the workers overrule each other?

Only the first scheduled answer of each worker in the assigned
format reached the shared debate. Both peers pressed the other on a
specific concession, answered a challenge and received the author’s
bargain. The two peers and worker mediator chose the starting book.
Each later round put the incumbent against a whole new manuscript.
They could veto a proposal and keep arguing.

| Round | Crews | Rewrite advanced | Rewrite vetoed | Mediator broke a peer tie | Mediator dissented from both |
|---|---:|---:|---:|---:|---:|
| 1 | 54 | 28 | 26 | 15 | 11 |
| 2 | 54 | 34 | 20 | 15 | 4 |
| 3 | 54 | 38 | 16 | 5 | 10 |
| 4 | 54 | 38 | 16 | 9 | 6 |
| 5 | 43 | 31 | 12 | 7 | 6 |
| 6 | 34 | 21 | 13 | 7 | 9 |
| 7 | 27 | 19 | 8 | 7 | 5 |
| Total | 320 | 209 | 111 | 65 | 51 |

Both peers on **0390** voted to keep the incumbent seven times,
requesting more debate every time. Their mediator agreed through
round four, then backed each of the last three rewrites. The
same schedule on **0086** led to a succession of rewrites.

Of 209 accepted proposals, **167 changed the text** and 42
repeated the incumbent. Another 102 different texts were vetoed.
Of thirteen crews with a split continuation vote after four rounds,
ten accepted a fifth proposal. Only five of those acceptances changed
the words. A count of approved proposals would double the number of
changes in this group.

Sixteen crews had both workers ask to stop at least once in the
first three advisory polls. Six of them later asked for a fifth round.
Thirteen submitted different words from those current at their first
joint stop. We cannot tell which text a blind ballot at that earlier
point would have selected. At the seven-round limit, 24 crews still
had both workers requesting more debate.

The blind readers picked the terminal version on 32 stories and the
starting version on 22. On 30 the submission differed from the
starting manuscript. Supervisors called on 44 authors, eight mediators
and two defenders, recommending 19 submissions. On 0086 both peers
chose each rewrite, even when the mediator voted against rounds five
through seven. The sixth proposal repeated the fifth verbatim. The
reader selected the seventh and the supervisor advised against it.

All 54 paths replayed under the recorded rules. Requiring joint
assent to a fifth round left 41 supported. Sharing Named replies
everywhere, granting a single veto and stopping after four rounds
left five. The first unsupported steps were paired challenges on 27
stories, an opening rewrite discussion on one, reactions to changed
votes on 15 and earlier blind ballots on six. No missing answer
was generated.

### How the reader checked the comparison

The [installed adapter](../../engine/python/inference.md#which-factors-could-the-missing-replies-reverse)
can bound a target across several factors at once. Every comparison
holds the other factor levels fixed. A missing, ambiguous or
unmeasured endpoint can support either outcome. The known partner
still counts. Changing a record adds a new observation. The reader
updates the affected group and keeps the earlier answer available.
The extremes of different factors need not occur together.

Applied to the Java factory’s [Commons Pool records](../../loops/java-formal-verification/pool-status.md),
the same query checked menu and model independently. The domain
menu received six more requests for replay on ten completed pairs.
The range is **0 to 14** over the 18 scheduled pairs. Comparing
models at fixed menu and item gave one more replay request on four
completed pairs, with a range of **−3 to 11**. Missing replies could
erase the menu difference or reverse the model difference. Neither
the menu nor the count decides which path was useful. The failed
live Java trial stayed closed.

The [local journal example](../../loops/pelican-swarm-benchmark/inquest-study/trace.sh)
records two commands reading the same file with different selectors.
The outputs differ. The commands explain the local difference.
The original ballots give separate evidence for a different kind
of variation. The same client input there produced different votes.
Neither record establishes provider state or the reason for a vote.

The [native search](../../engine/src/inference.rs) now groups up to
64 distinct handoff and target pairs per traversal. A differential
test covered two blocks, repeated queries, labels, held inputs,
gaps and opaque transformations. On the earlier 401,039-observation
Witness history, comparing 4,411,154 triples took **3.007 seconds**
in the original grouped search and **0.192 seconds** with shared
traversal. The counts and example paths matched. Independent
partitions took 4.830 and 4.891 seconds respectively. The full
checks took 44.42 and 39.57 seconds. These are single timings on
a shared machine during live work.

On the new history, the [scale check](../../loops/pelican-swarm-benchmark/inquest-study/scale.py)
compared 4,879,789 triples of earlier same-story posts, the released
critic’s answer and new same-story requests. Omitting
dispatch control links, 1,214,279 had paths through and around the
answer, 157,608 only around it, none only through it and 3,507,902
neither way. Grouped queries took 0.166 seconds. The separate
partitions agreed in 3.86 seconds. The whole check including input
verification took 30.74 seconds at 212,536 KiB peak process RSS.

The critic’s first shared challenge never received a ballot directly.
Hold the earlier memo, checked total and both earlier reports fixed.
On all 27 Named crews, all eight ballots still had a path to the
challenge. A checked field depends on the whole table even when it
returns just one name. Holding those checked fields fixed left
two distinct votes on 16 of those stories and one on 11. The Raw
crews retained two votes on 13 stories and one on 14. Holding the
two shared answers fixed as well cut every remaining ballot path.
This is a calculation about recorded dependencies. No path alone
establishes what a worker understood.

### Live and offline evidence

* The frozen [scheduler](../../loops/pelican-swarm-benchmark/inquest.py)
  is in `81fba24bf959` on `c07bb81f2d53`, seed 587403. Its SHA-256
  was `a7986fef70702e18c8a1c188926c21c40f4720f6b882fd7083f373ae61dbfcaa`.
  The new private completion pin is
  `ebc4b67d951193f4c6a7bc8c37a233fb3d22900b95cb791ec9e95ad93bf7ce3c`.
* We retained the 1,000-seat roster and used 310 active seats in
  this continuation, including 265 Luna workers, 20 Terra and 20
  Hydrogen supervisors, four Sol heads and one Astra executive.
  The earlier Claude capacity stop and interrupted Caucus trial
  stayed closed. We did not retest mixed provider capacity.
* The first reply took 3.76 seconds. The 4,761 completed turns
  took 1,229.67 seconds from dispatch to last response. Two invalid
  replies on rewrites in rounds five and six required retries,
  making 4,763 attempts. The blind ballots finished at 1,130.49
  seconds. The first supervisor started at 1,130.51 seconds. The
  supervisors heard 54 defenses, heads challenged four nominations
  and one executive advised. No book was published.
* The live scope capped memory at 32 GiB with no swap and peaked
  at 10.36 GiB charged. Summed process RSS peaked at 19.52 GiB,
  which can count shared pages repeatedly. Peak concurrency was
  108. The largest request contained 26,268 bytes. The longest
  input list contained 56 entries. Each call used a fresh client
  and explicit handoffs. The clients reported 20,293,157 input,
  34,278,642 cached and 455,067 output tokens under their own
  conventions. Dollar cost was unavailable.
* The private verifier checked prepared client requests in 133.44
  seconds including export of the attempt ledger. Over 22 stages
  it retained 125,557 attempts, 633,544 observations and 8,378,340
  links in 1,662,308,610 bytes. The SHA-256 is
  `f25e2bfa819f1a61c4e0538d820795dbd8192d38be64b31ff8e2487cb29b1cfe`.
  The [public projection](../../loops/pelican-swarm-benchmark/inquest-study/inquest.csv)
  is 397,847 bytes, SHA-256
  `cb149398c839cc2f4f8e274d4b155395ee8f834745e56020f17c2e47d6f03b66`.
* The public reconstruction reached 416,123 observations and
  8,180,698 links after 161.18 seconds total. Its 567,015,191 bytes
  have SHA-256
  `680a3f339d326f0ed4c18fc6bb39e0e61cce5fc8b2b262a5ae964185f1e544ae`.
  The two corresponding Witness histories are exact prefixes. The
  combined verification and exports took 171.33 seconds with
  4,141,420 KiB peak RSS. The public page is 15,946,608 bytes,
  SHA-256
  `8a00c534fdc9dd0778bbbba984c43c629fb183f110f672c62eb3fa269b299b2f`.
* The verifier checked 324 held-out replies against subsequent
  inputs and controls. The initial check, restored observation
  and late duplicate gave the same selections and bounds as fresh
  queries at each revision. Across 433 updates the running summary
  including append took 405 microseconds at the median and 488 at
  the 95th percentile. Earlier answers stayed unchanged.
* Chromium checked the completed page across 18 widths, 5,513
  distinct turns, 99 scopes, nine example filters and 108 policy
  settings. Python reopened 432 comparisons on a single verified
  file-backed ledger in 0.213 seconds after 16.11 seconds loading
  it. The saved browser question and the native comparison of the
  two original inputs were checked separately.
* The quick archive is 1,018,818 bytes, SHA-256
  `a6330e6e550a4d5c9a21070198eb491f592fbcfacaaea6af03c49d3ee90e34a5`.
  The full review is 33,483,596 bytes, SHA-256
  `b8a5ad56b257214ac124f1e992b2ed569acc4707654b81a7b8a761e931115a55`.
  We extracted both outside the checkout. In an empty environment
  the full archive verified 318 file digests, the ledger, both
  assessments, saved question, comparisons and policies with
  `python3 -I recheck.py`. Extraction and checks took 20.75 seconds
  at 266,700 KiB peak process RSS.
* Changed tests passed for the scheduler and adapter (`81fba24bf959`,
  880), native search (`f581c155ca21`, 663), page (`6cd3a8177f32`,
  268) and original input records in saved answers (`751d56de4bd5`,
  five) and the portable study (`a069ac3791c2`, 589). These runs overlap.
  The first check flagged a name shared
  by the Witness reader and a retired tool. The corrected invocation
  reproduced the same saved answer byte for byte.
* The [offline job](../../verification/jobs/2026/12/18/20261218-190325-reconstruct-inquest-handoffs-and-peer-ch-718e13032316.json)
  passed on `a069ac3791c2` in 132 seconds at a 3.2 GiB peak.
  The runner staged six outputs at 19:11:15 UTC. It checked the
  history and page digests, assessments, withheld and late evidence,
  the selection challenge and Java comparison, and identical answers
  from the rebuilt and file-backed readers. It also replayed the
  432 opening readings in 2,500 batches with distinct keys. Those
  1,080,000 observations measure incremental analysis at scale and
  add no independent model judgments.

## Which four votes did the workers mean?

**I would keep the ledger’s checked ballot list beside the author’s
and mediator’s discussion.** A correct total can conceal completely
different evidence. On **0390** one model reader chose Brief on votes
**1, 2, 7 and 8**. The shared critic named **3, 4, 5 and 6**. The
worker mediator named those same four after receiving the checked
total. Every attribution was reversed. The records show a route from
the critic to the mediator. They cannot show that the mediator
copied the critic.

[Open Witness](../../loops/pelican-swarm-benchmark/witness.md) ·
[Plan](../../loops/pelican-swarm-benchmark/witness-study/plan.md) ·
[Forecast](../../loops/pelican-swarm-benchmark/witness-study/forecast.md) ·
[Independent reading](../../loops/pelican-swarm-benchmark/witness-study/reading.md)

```sh
study=loops/pelican-swarm-benchmark/witness-study
python3 "$study/quick.py"
python3 "$study/quick.py" 451
python3 "$study/challenge.py"
python3 "$study/decisions.py"
python3 "$study/review.py" --out "$HOME/pelican-witness"
python3 "$study/review.py" --story 390 --timing early --keep single --cap 4
(cd "$study" && python3 -m inbox "$HOME/pelican-witness" question.json)
bash "$study/trace.sh"
```

The quick example takes three files. Open **witness.html** from the
full reconstruction and load the [paired question](../../loops/pelican-swarm-benchmark/witness-study/question.json).
Select an individual ballot and follow it back to the presentation
order. Inspect the original critic’s inputs beside the later
mediator’s. Try a different filter and send a counterexample back.

### Does seeing a checked total sooner help?

The ten rooms had each written 100 complete drafts. We continued all
54 crews from Recount, including five with identical text in the
two slots. The other 946 stories remain outside the trial. Each crew
started at the same memo as before Recount’s first peer challenge.
Its earlier reader had chosen between the two drafts for retelling
and rereading, twice per question in each order. All choices were
made by models.

Each peer saw both books, the memo, eight votes with their reasons
and the ordered list of manuscript names. Early added the checked
total. Late withheld that field. Critic and defender each named
the eight choices twice per display. We shuffled all 432 requests.
Each repeat used identical initial bytes and a fresh client.
The workers, stories and infrastructure recur across comparisons.

| Display | All ballots correct | Correct total with substitutions | Wrong total | Unclear |
|---|---:|---:|---:|---:|
| Early | 27 | 44 | 132 | 13 |
| Late | 31 | 46 | 136 | 3 |

On 36 of the 54 stories at least one report preserved the total while
substituting a different set. On **0451**, every initial report gave the right total and every
report identified the wrong set. On **0221**, exchanging the replies
within each pair of identical reader inputs would preserve all four
subtotals by question and order while changing six labels. That
exchange is an offline calculation.

The reviewer predicted more substitutions under Early on the 30
panels with disagreement on a repeated vote. Matching the same story,
peer and copy gave 120 pairs. Among 116 complete pairs, 12 showed
a substitution only under Early, 14 only under Late, nine under
both and 81 under neither. Each display had five exact sequences
across these panels. The two copies suggested opposite directions.

**The forecast stays open.** Four pairs had an unclear reply. The
[paired bounds](../../engine/python/inference.md#could-missing-observations-reverse-the-comparison)
keep the observed side and allow either result for the missing side.
Early minus Late ranges from −3 to +1. This bound covers the observed
case keys and makes no sampling or independence claim.

The same command on the Commons Pool factory’s earlier menu trial
found six replay requests under the domain menu and zero under the
plain menu in ten complete pairs. Keeping the observed partners in
eight incomplete pairs gave a possible difference of 0 to 14. On a
different question, comparing recommendations to leave the case open
after selected and supplemented inputs, the difference ranged from
−12 to +16. Identical prepared requests on lines 16 and 21 of the
[receipts](../../loops/java-formal-verification/pool-status.jsonl#L16)
gave different sightings but the same recommendation. Lines 52 and
55 had the reverse pattern. These are old observations. No new Java
dispatch or verdict followed.

### Where did the check stop working?

Only the first scheduled critic and defender replies from one seeded
display entered each debate. Half the crews used each display. The
author, both peers and the mediator then received a checked total
and the shared exchange. The original ballots and list of names stayed
out of those requests.

**The first blocker for comparing corrections was the peer reply.**
Only two of 108 updates yielded eight labels. The other 106 leave the
peer’s reading unknown. Eleven of 54 mediator replies were usable.
One was exact, three preserved the total with substitutions and seven
gave a different total. No conclusion about repair rates is warranted.
The editorial discussion and votes were separate records and continued.
Leave the correction trial closed until an independent check shows that
a separate citation step reliably returns verifiable ballot references
under comparable load.

On **0172** both shared peers cited only vote eight, correctly. The
mediator identified 1, 5 and 8. All three nevertheless chose to
rewrite File, the reader’s majority choice. On **0256** both peers
and the mediator identified every choice correctly. They chose File
too. The chosen draft alone hides the evidence failure.

The [second reviewer](../../loops/pelican-swarm-benchmark/witness-study/independent.json)
would leave timing to the crew, allow individual ballot references
and test reversing the letter mapping first. On the three unanimous
File panels, 20 of 24 opening reports were exact. On the two unanimous
Brief panels, none of 16 were. These are five cases identified after
the trial. The books and memos differ. I would first compare attaching
the checked list with providing an optional link, keeping the memo,
reports and author reply fixed. Measure references separately from the
editorial argument and keep the power to overrule the reader with the
crew. Neither proposal changed this run.

### Which decisions waited for the workers?

Each revision required a critic’s challenge, a defense, a negotiated
bargain, a full rewrite, two opposing arguments, two answers with
votes, a mediator vote and two continuation polls. A new round kept
the opening exchange and the preceding round. The ledger retained the
entire debate. A proposal advanced unless at least two workers voted
KEEP.

| Round | Proposals | Vetoed | Split votes | Both peers asked to continue |
|---|---:|---:|---:|---:|
| 1 | 54 | 26 | 19 | 43 |
| 2 | 54 | 28 | 12 | 42 |
| 3 | 54 | 26 | 19 | 36 |
| 4 | 54 | 24 | 19 | 36 |
| 5 | 47 | 23 | 8 | 35 |
| 6 | 35 | 18 | 9 | 32 |
| 7 | 32 | 17 | 10 | 27 |

Four rounds were mandatory. Either peer could demand round five.
Both had to ask to continue after five and six. At the limit 27 crews
had two requests outstanding and five had one. Across the first three
rounds 12 crews had a poll in which both asked to stop. Seven of those
later asked for a fifth round. An advisory poll cannot establish how
a binding vote on an earlier exit would have gone.

Of those 12, three crews later advanced new text and five submitted
text different from the version present at their first joint stop.
The blind reader could also return to the starting book. On **0172**
the workers accepted no new text after their joint stop, but their
submission still differed from what they held then.

Of 330 proposals, 162 were vetoed, 124 advanced with changed text
and 44 advanced with identical writing. Eight proposals did not
contain the requested twelve spreads by the separator check. Votes
split on 96. The text changed from the start on 41 stories before
the blind ballot and 28 after it. Of the 11 seventh rounds that
advanced changed text, nine won the ballot.

[On 0390](../../loops/pelican-swarm-benchmark/witness-study/witness.csv#L2183)
the crew unanimously kept Brief as the starting draft. After a
unanimous first veto, both peers voted to take four successive
rewrites against the mediator’s objection. They then vetoed an
identical submission unanimously. The final proposal changed the
text, lost two votes to one and left both peers asking for more.
The [ballot](../../loops/pelican-swarm-benchmark/witness-study/witness.csv#L4462)
sent the fifth rewrite to senior review. The supervisor declined to
recommend it.

The first supervisor question arrived 1,130.75 seconds after the first
dispatch, just after the last blind ballot. Supervisors questioned
47 authors, four mediators and three defenders. They recommended 20
submissions. One blind ballot and one supervisor nomination were
unclear and used first-slot fallback. Department heads disputed
nominations and one executive advised. No book was published.

The 108 policy settings retained all 54 paths on the observed rules.
Requiring both peers after four rounds left 43 supported. Sharing Early
reports for everyone, granting a single veto and limiting debate to
four rounds left two. The first missing requests were 27 author
responses, one opening challenge, reactions to 13 changed votes and
11 blind ballots. The missing replies stay open.

### What entered the decision?

The private verifier rechecked every prepared request against its
source fields. All 324 reports held out of the debates were absent
from subsequent inputs and controls. In 175 of 202 clear repeated
pairs, labels differed on unchanged initial inputs. Fourteen more
pairs were unclear. Timing alone cannot explain those differences.

Across 6,480 combinations of opening votes and audit or exchange
requests, every vote had a path around the checked total. In 4,752
there was also a path through it. No mediator reconstruction got the
original ballots directly. When we held the shared memo, checked
total and both shared peer reports fixed, none of the eight votes
remained reachable from the mediator’s request. Releasing any one of
those four made all eight reachable, on every story. This counts a
calculation as a route even where it reduces eight choices to a
single number.

The native summary agreed with separate ancestry partitions on
4,411,154 combinations of earlier same-story posts, verified totals
and new single-story requests. With dispatch controls omitted, there
were 1,270,086 routes both ways, 69,638 around the total alone, none
through it alone and 3,071,430 neither way. Grouped calls took 2.57
seconds and separate queries 3.94 seconds before classification
in Python. Verification, indexing and all checks took 32.41 seconds
at 205,612 KiB peak process RSS.

The [ordinary journal example](../../loops/pelican-swarm-benchmark/witness-study/trace.sh)
recorded the same counter on the 0390 panel and critic selections.
The installed reader showed the two file producers, one on each side,
and identical output bytes. Checking the individual votes recovered
the two disjoint sets. This local calculation recreates the review
question without rerunning any model.

### Live evidence

* The [scheduler](../../loops/pelican-swarm-benchmark/witness.py)
  at `0b9d1ce4e939` ran from frozen source on parent `7f6da1985e50`.
  Its SHA-256 was
  `ba5d912f0e45c65ac070a9dd0a64327c13eb1a96e90d4e54bdf5b9d8a84723f7`.
  Seed 631975. The private completion pin is
  `461847a0f638c3499fb3fca767b7efddf4217a309372cce6104e489cd16b8aee`.
* The live stage took 1,206.40 seconds from first dispatch to last
  reply. The first reply took 4.25 seconds from dispatch. It made
  4,710 attempts for 4,709 completed turns. One invalid response
  required a retry. The maximum initial request size was 25,288 bytes
  and the most inputs in a request was 50. Clients reported 19,492,022
  input, 33,858,549 cached and 467,541 output tokens under their own
  conventions. Dollar cost was unavailable.
* The roster had 1,000 seats. The active 310 were 265 Luna workers,
  20 Terra and 20 Hydrogen supervisors, four Sol heads and one Astra
  executive. Each request used a fresh client. The earlier Claude
  capacity stop, interrupted Caucus run and Java trial stayed closed.
  The live scope allowed 32 GiB, no swap and 108 concurrent calls.
  Charged memory peaked at 10.06 GiB. Sampled summed process RSS
  reached 19.22 GiB and can count shared pages more than once. The
  workshop did not exhaust the available memory.
* Private checking and writing the ledger took 203.26 seconds. Its
  120,794 attempts span 21 stages, 609,421 observations, 7,942,412
  links and 1,592,229,492 bytes. SHA-256
  `555c9bdc7b0ce8d5e6334ed3b05ff0494339b6a69d21f2ee7054132d5d9dee9a`.
  The previous private ledger was an identical prefix. The
  [public projection](../../loops/pelican-swarm-benchmark/witness-study/witness.csv)
  is 396,012 bytes, SHA-256
  `18bf997a57bfeb8ac0f8d836a77df76a7e0041396438973406fde60fdf53c353`.
* The full public history has 401,039 observations, 7,762,528 links
  and 538,621,929 bytes. SHA-256
  `c3e95ab34caed4a91d86332aba56c0654fe85557228738d7d92d8d5681f0c13c`.
  The initial export caught an unavailable citation. Three unclear
  answers had been cited as if they contained ballot labels. The
  investigator now cites the original unclear codes. Both drafts
  verified against the same history. No replies were replaced.
* The quick example printed in 0.06 seconds. Withholding one report
  left 16 unresolved timing pairs. Restoring it reduced that to 15.
  A late duplicate returned it to 16. Full and incremental answers
  agreed at each step and the old snapshot stayed unchanged. Across
  433 writes with summaries, median latency was 52 µs and p95 105 µs.
* Chromium checked the 16,121,024-byte public page at 18 widths,
  all 5,299 included turns, 99 scopes, nine example filters and
  108 policy settings against Python. Page SHA-256
  `6b6478a2c656d4918def660496da57f3965d40b415e23f3e5953b14235eb6d67`.
  The batch reader checked 540 paired questions in 1.51 seconds
  after loading. A fresh recipient checked all 295 files, two
  assessments, example question and policy replay in 19.62 seconds
  at 264,604 KiB peak RSS under a 1 GiB limit. The quick archive
  is 1,088,297 bytes, SHA-256
  `538d3adc5ce30bca132848f6d4075407f4698aaaa97db4ab808b0a6561e114a2`.
  The full review archive is 32,332,246 bytes, SHA-256
  `be1bff932817ed0423286497c9c8640fbb6f1b1f1bb17ecaa57cde952e5dc303`.
* Changed checks passed on `0b9d1ce4e939` (430), `a922f5c243b4`
  (872), `f7fb2aa77bfc` (268) and `895653068da5` (269). The batch
  test initially looked for a field outside its view. After fixing
  the test, the six Witness checks passed. The review phase suite
  reported a verified retry of
  `test_lost_domain_session_warns_and_lands_without_a_replacement`
  after a transient not-running state.
* On `2bad01a45479`, 590 changed checks passed. An isolated copy
  also reopened a browser question between two copies of the study
  question. The two study answers matched the original bytes.
  Removing the 10,598 private choice and reason fields from the
  private page reproduced the shared data exactly.
* The [offline job](../../verification/jobs/2026/12/18/20261218-182149-reconstruct-witness-handoffs-and-peer-ch-9ad8cb6c1d27.json)
  passed on `2bad01a45479`. The runner staged six outputs at
  18:29:20 UTC after 112 seconds with a 3.1 GiB peak. The job required
  matching page and history hashes, both assessments, identical
  answers from a fresh rebuild and the inbox, the Java challenge
  and 2,500 batches of the bounds check. The 1,080,000 observations
  in that last check reused the 432 opening reports with new batch
  keys. They measure replay scale and add no independent judgments.

## Can a worker debate lose a fact everyone got right?

**I would put a checked count and its individual ballots beside a
mediator's memo.** On **0699** the same worker counted the votes four
times. All four reports correctly said five. Both peers requested
the votes. Both reported six. The mediator received the shared
exchange and recounted six. The record shows where each number
appeared. It cannot tell us which argument convinced anyone.

[Open Recount](../../loops/pelican-swarm-benchmark/recount.md) ·
[Plan](../../loops/pelican-swarm-benchmark/recount-study/plan.md) ·
[Forecast](../../loops/pelican-swarm-benchmark/recount-study/forecast.md) ·
[Independent reading](../../loops/pelican-swarm-benchmark/recount-study/reading.md)

```sh
study=loops/pelican-swarm-benchmark/recount-study
python3 "$study/quick.py"
python3 "$study/decisions.py"
python3 "$study/challenge.py"
python3 "$study/review.py" --out "$HOME/pelican-recount"
python3 "$study/review.py" --story 699 --access always --keep single --cap 4
python3 "$study/review.py" --question "$study/question.json" --binary itl
python3 "$study/scale.py" --history "$HOME/pelican-recount/history.jsonl" \
    --spool "$HOME/pelican-recount" --binary itl
```

Open **recount.html** and load the [paired question](../../loops/pelican-swarm-benchmark/recount-study/question.json).
Inspect the original vote order, the memo that was shared and the
inputs to the recount. Select another turn and save a new question.
The quick example uses just three files. Full reconstruction uses
the 20 public projections. Both work without a model.

### Does adding manuscript names help?

The ten rooms had each produced 100 full drafts. This trial kept the
54 crews that debated two versions in Crossing and Duet. We branched
after Duet's first eight anonymous choices per story. The reader had
judged two drafts for retelling and rereading in both orders, twice.
These are model choices. No child or family participated.

Every mediator got the two books, all eight ballots with reasons
and the order guide. In half of the requests an extra list named
the manuscript each vote selected. No request supplied a computed
total. The question was the same throughout. How many votes did Brief
receive? The order of the 216 calls was shuffled. Each copy used
a fresh client. The two copies per display had identical starting
inputs. These are paired observations on 54 stories.

| Evidence supplied | Correct on first copy | Correct on repeated copy | Both correct | Counts differed |
|---|---:|---:|---:|---:|
| Original ballots | 9 / 54 | 13 / 54 | 6 / 54 | 29 / 54 |
| Also name each choice | 29 / 54 | 32 / 54 | 21 / 54 | 25 / 54 |

The reviewer predicted a gain on the 39 panels where counting
position one gives a different total from counting votes for Brief.
Both named reports were right on 15 of those panels, both original
reports on five. Neither display yielded two correct counts on any
of the five unanimous panels in that subset. Repeated judgments
share a reader, a story and infrastructure.

On 15 other panels counting position one gives the exact total
from different ballots. On **0049** positions 3 and 7 in the list
of votes selected slot one. Votes 4 and 8 picked Brief. There is no
overlap. A comparison of totals alone would miss every substitution.

The [overlap query](../../engine/python/inference.md#did-two-rules-select-the-same-records)
also checks the Commons Pool menu. On diagnostic 26 one of eight
completed lookups chose C. One asked for coverage. They were
different requests. Four missing results leave the case unresolved.
The version that counts choices by letter and the version that
counts retrieved records answer different questions. No new Java
trial or proof verdict followed.

### What happens when peers check the memo?

Only the first scheduled report of one display entered each debate.
The seed assigned 27 crews to each display. Critic and defender
could each reopen the original eight ballots independently. They
requested them 104 times out of 108. A peer who opened the evidence
got the original votes and reasons with the order guide. The extra
list of manuscript names stayed out of those requests. After the
author answered the objections, the mediator recounted from the memo
and shared exchange. Repeating the original task with fewer direct
sources would be a different experiment.

| Shared count | Recount exact | Recount wrong | Unclear |
|---|---:|---:|---:|
| Exact | 5 | 11 | 3 |
| Wrong | 4 | 29 | 2 |

On 32 stories both peers reported the same number. On 26 of those
it was wrong. Only four crews had all four initial counts correct.
One kept the correct total, two lost it and one gave an unclear
answer. An unchanged memo alone cannot establish what a worker
could reconstruct after the debate.

* **0257** is a counterexample to skipping the debate. The memo
  gave five. The defender reported six. The recount got six right.
* On **0562** all eight ballots chose Brief. The four reports said
  four. Both peers opened the ballots and returned six and four.
  The mediator reported four. The workers unanimously chose Brief,
  reversing their earlier starting decision despite the wrong count.
* On **0530** the mediator changed five to seven. Seven happens to
  be the number of first positions. The [capture example](../../loops/pelican-swarm-benchmark/recount.md#try-it-on-a-local-session)
  reproduced both numbers in an ordinary local journal. The installed
  reader identified the same original choices and one extra input,
  the presentation order. The counters were different programs.
  This does not establish the model's method.

The [other reviewer](../../loops/pelican-swarm-benchmark/recount-study/independent.json)
would first ask the peers which ballots they counted, then show the
total. I would show the checked total and sources immediately to
reduce the chance of passing an error on. Test both by holding
the memo fixed and varying when peers see the calculation. Compare
their cited sets, corrections, elapsed time and editorial choices.
An accurate count need never compel a crew to revise the winner.

### What changed over seven worker debates?

Critic, defender and mediator voted on a starting story. In 45 of
54 crews all three agreed. On 18 of 39 panels with a winner,
the crew chose the less popular book. Fifteen of those recounts
were wrong and three unclear. Only three of the 39 panels with a
winner had a correct recount. The other six correct recounts were
on ties. These observations are too sparse to decide how often
workers knowingly overruled the reader.

Each revision required a challenge, defense, bargain, complete
rewrite, two opposing arguments, two replies with votes, a third
vote and two polls. A worker saw the opening exchange and the
latest round in its context. The ledger retains all rounds.

| Round | Crews | Two or more votes to veto | Advanced with changed text | Both peers requested more |
|---|---:|---:|---:|---:|
| 1 | 54 | 33 | 21 | 45 |
| 2 | 54 | 29 | 24 | 39 |
| 3 | 54 | 31 | 20 | 41 |
| 4 | 54 | 28 | 20 | 41 |
| 5 | 51 | 26 | 20 | 40 |
| 6 | 40 | 18 | 17 | 33 |
| 7 | 33 | 13 | 16 | 29 |

Four rounds were mandatory. Either peer could obtain a fifth. Both
had to ask for a sixth and again for a seventh. At the limit, 29
crews had two requests outstanding and four had one. Of 340 whole-book
proposals, 178 were vetoed. Of the 162 that advanced, 24 repeated
the incumbent text. The three votes split on 80 proposals.

On **0699** the workers rejected four proposals. Both peers had asked
to stop after round two. Both then wanted more in every later round.
The fifth changed the book. The sixth passed unanimously with
identical writing. The seventh advanced against the mediator's
objection. A separate worker selected the seventh over the start.
The supervisor declined to recommend it. Inspect [the exchange](../../loops/pelican-swarm-benchmark/recount-study/recount.csv#L3472)
and [the vote](../../loops/pelican-swarm-benchmark/recount-study/recount.csv#L4482).
A count of accepted edits would obscure both the repeated text and
the change in appetite for more work.

Of the 16 seventh rounds that advanced new text, 14 won the separate
ballot. Across all 54 stories, worker submissions differed from
their starting texts on 41. The ballot sent a changed text forward
on 28. The first supervisor question arrived 1,115.51 seconds after
the first request. Supervisors questioned 43 authors, six mediators,
four defenders and one critic. They recommended 22 submissions.
Three later nominations were unclear and used first-slot fallback.
Four heads exchanged objections and one executive advised. No
publication or independent reader test followed.

The offline reader checked all 324 policy combinations. All 54 paths
replayed under the actual rules. Requiring both peers after four
rounds left 44 intact. Always exposing the original ballots to peers,
granting one KEEP vote a veto and limiting debates to four rounds
left three intact. Four crews first needed a new count, four needed
a different opening challenge, 17 needed new reactions to an edit
and 26 needed a new ballot. These are the first unsupported requests.
The graph supplies no alternative votes or rulings.

### Which evidence reached the new debate?

The private verifier reproduced the prepared requests. The public
check found the 162 held-out reports absent from subsequent inputs
and controls. For each of eight opening votes per story we checked
the path to two peer count requests and the recount. All 1,296
combinations had a path through the memo. Another path bypassed
it in 1,264. Holding the memo fixed left the original ballots
reachable on all 104 peer retrievals and on every recount via at
least one peer. No recount request directly contained the ballots.
A path does not establish use or influence.

Across the full history, the native summary and separate ancestry
partitions agreed on 4,012,677 earlier source, shared memo and
new request combinations. The comparison covered single-story
posts in the same story and omitted dispatch controls. There were
896 through the memo alone, 64,958 around it alone, 1,272,260
both ways and 2,674,563 neither way. After verification and indexing,
the grouped calls took 2.75 seconds, the separate queries 4.17
seconds before classification in Python. Total time with checking
was 32.86 seconds at 196,692 KiB peak process RSS.

### Repeating the investigation on a small machine

The previous Duet study had two optional checks killed under 1 GiB.
Expanding thousands of the same ancestors for each citation was a
possible cause. In a controlled overlap test with 400 shared rows and
20 citations, comparing two full assessments with the old reader used
210,444 KiB peak RSS. Recomputing the same pins from two drafts with
the new reader used 22,168 KiB. The discussion hashes agreed. One
hundred randomized histories also reproduced the original bytes.

The [new reader](../../engine/python/inference.md#compare-drafts-that-cite-overlapping-paths)
streams each path in inventory order. Use `--review-pin` to obtain
the digest of a completed assessment, then `--discuss-drafts` with
both drafts and their expected digests. To verify received assessment
files themselves, use `--verify` or `--discuss`.

* On the original 371,422-observation Duet history, file-backed
  validation reached 165,972 KiB peak process RSS. Reconstructing
  both assessment pins and the saved discussion finished at 167,204
  KiB in 21.36 seconds including import. The result matched every
  byte of the prior 121,677-byte discussion. The new recipient
  check packed and extracted a fresh archive, verified 254 file
  digests and both assessments under 1 GiB in 25.10 seconds. Process
  RSS peaked at 180,056 KiB. The scope reached its limit including
  filesystem cache.
* A separate combined check on Duet verified the discussion and all
  1,672 reader-to-author comparisons under the same cap. Its first
  blocker was the old browser harness passing numeric room `0` for
  all rooms. The question interface accepts an empty string or room
  numbers as strings. Leave that check open until the harness tests
  this conversion for all eleven room settings. The original archives
  were kept unchanged.

### Run evidence

* The schedule at `363fedb64886` ran from the frozen source on
  parent `fbf3d4a073e2`. SHA-256
  `ed65b07d4e512a50ed1caa323aa02231912c27f758ba908c1781e2d39fd1f7f3`.
  The [plan](../../loops/pelican-swarm-benchmark/recount-study/plan.md)
  and [forecast](../../loops/pelican-swarm-benchmark/recount-study/forecast.md)
  were checked before dispatch. The private completion pin is
  `076ad2d9ec06a3752488d3683a3f7dda1c9203944833fbfdd471a486aa6b6851`.
* The live stage completed 4,711 calls with no retries in 1,192.07
  seconds. The first response arrived in 3.90 seconds. The largest
  prepared client request was 24,128 bytes. The longest had 49 input
  entries. Clients reported 19,471,466 input, 33,901,646 cached
  and 466,996 output tokens under their own conventions. Dollar cost
  was unavailable.
* Of the 1,000 seats, 265 Luna workers, 20 Terra and 20 Hydrogen
  supervisors, four Sol heads and one Astra executive participated.
  Each invocation started a fresh client. The ledger carried the
  history within the crew. The earlier Claude capacity stop remains
  closed along with the interrupted Java and Caucus trials. This
  comparison gives no new evidence about Haiku, Sonnet or Fable.
* Concurrency peaked at 108 under a 20 CPU quota with swap off.
  Peak charged memory was 9.84 GiB of 32 GiB. Summing process RSS
  gave 19.26 GiB at peak and can double-count shared pages.
  Saturating 32 GiB remains open.
* The private checker took 195.68 seconds through inventory export
  and 232.25 seconds with the private page and process shutdown,
  peaking at 3,842,896 KiB process RSS. The previous export is an
  exact byte prefix. The new private history covers 116,084 attempts,
  585,651 observations and 7,528,232 links in 1,527,800,941 bytes.
  SHA-256 `9af66564c65033d97a9fee4e77edbdbbd23ce89f2f76339fc050ae2cd0ad7b79`.
  The [new public table](../../loops/pelican-swarm-benchmark/recount-study/recount.csv)
  has 386,615 bytes. SHA-256
  `5fa41a1160b67e294e025aff8ba9f756116681efd270dcea9ec2c6fdfd56063e`.
* The public ledger has 386,041 observations and 7,365,789 links
  in 511,641,647 bytes. It retains earlier planned and missing
  turns. Revision
  `2ce8f062b1c750fcf3c2d9664381778171a0acd9ca41a7ef3a57164affa81f4e`.
  File-backed import took 15.86 seconds, checking both original
  assessment pins took another 0.38 seconds, native indexing and
  the first comparison took 5.95 seconds.
* The quick reader took 45 ms including startup. The 13,879,197-byte
  offline page has SHA-256
  `d268f6d5564a7d6a1dbd221ef7be293cbdf0e46d27b6ab264a797f723a31b52d`.
  Chromium checks covered 18 widths and all 5,247 distinct turns.
  An independent script checked 99 scopes with eight example filters.
  The Python reader checked the scopes and all 270 comparison links,
  a downloaded question and the two linked requests for 0699.
  A synthetic private page tested hostile text and the writing boundary.
* Withholding `recount/report/recountauditraw1-20` made one story
  unresolved. Restoring it resolved that story. A late duplicate
  reopened it. Incremental and full comparisons matched at all
  three revisions. The first answer stayed unchanged. On the report
  projection, 217 appends and summaries took 379 µs median, 535 µs p95.
* The [volume check](../../loops/pelican-swarm-benchmark/recount-study/volume.py)
  repeated the same 432 opening votes 5,000 times with separate batch
  keys. It added and compared 2,160,000 rows in 24.22 seconds at
  530,716 KiB peak process RSS under 1 GiB. The first batch including
  writes took 4.67 ms. Median comparison update per batch was 2.31 ms.
  The 270,000 groups contained 75,000 equal counts with different
  members. These are repeated data for measuring cost. Only the
  original ballots supply evidence of behavior.
* The 766,373-byte quick archive has SHA-256
  `ff586c73a4a853da739c19a2f817045cc5887214ffa5d07626ef5df53cdb72f5`.
  The 30,741,521-byte full archive has SHA-256
  `5215f441b5cb283bcde1cca8e75b762395b5e4e6289799383d6d7f725ebe2bc6`.
  A fresh extraction checked 274 file digests, both reviewer pins,
  the Java receipts, saved question, late evidence and policy replay
  in 19.36 seconds under a 1 GiB cap, peak process RSS 245,304 KiB.
* Changed checks passed on the [schedule](../../loops/pelican-swarm-benchmark/recount.py)
  at `363fedb64886` (267), streaming reviews at `42d04445b69e`
  (860), overlap at `f22571180707` (863), the
  [question reader](../../loops/pelican-swarm-benchmark/recount_question.py)
  at `d65e15087362` (270) and the portable study at `f8c47b7b06b6`
  (591). The counts overlap. The first question test run exposed
  a shared fixture shortened from seven rounds to five by a test
  simulating an early stop. Giving that test its own copy fixed the
  interference. The full promotion suite was outside this trial.
* The [network-disabled reconstruction](../../verification/jobs/2026/12/18/20261218-173825-reconstruct-recount-handoffs-and-peer-ch-525e4ed6a35e.json)
  passed on `f8c47b7b06b6`. The runner staged six required outputs
  at 17:45:47 UTC, 101 seconds and 3.0 GiB peak. It required exact
  page and history hashes, checked the saved question, both reviewer
  drafts and the Java comparison, and ran 5,000 batches of the
  membership comparison. It used no private calls.

## Can a repeated vote hide a preference for position?

**Keep both manuscript orders beside a reader's recommendation.
Keep the vote for a starting point separate from the vote for a
finished book.** In [0390](../../loops/pelican-swarm-benchmark/duet-study/reading.md)
both answers repeated. Both recommendations reversed when the
manuscripts switched places.

[Open the study](../../loops/pelican-swarm-benchmark/duet.md) ·
[Plan](../../loops/pelican-swarm-benchmark/duet-study/plan.md) ·
[Forecast](../../loops/pelican-swarm-benchmark/duet-study/forecast.md) ·
[Independent reading](../../loops/pelican-swarm-benchmark/duet-study/reading.md)

```sh
study=loops/pelican-swarm-benchmark/duet-study
python3 "$study/quick.py" 390
python3 "$study/decisions.py"
python3 "$study/challenge.py"
python3 "$study/review.py" --out "$HOME/pelican-duet"
python3 "$study/review.py" --story 530 --access never --keep single --poll both
python3 "$study/review.py" --question "$study/question.json" --binary itl
python3 "$study/scale.py" --history "$HOME/pelican-duet/history.jsonl" --spool "$HOME/pelican-duet" --binary itl
```

Open **duet.html** in the new folder. Load
[question.json](../../loops/pelican-swarm-benchmark/duet-study/question.json).
Pin a turn and save a different question. The recipient can replay
both views and trace their sources locally.

### What was the reader choosing?

Ten rooms had each written 100 complete stories. The latest comparison
kept all 54 crews in Crossing, which had continued a dispute at workers'
request. Earlier votes, grades and senior decisions after the two
worker submissions stayed out. Each crew got its first neighboring
reader from the earlier retelling panel. The same seat compared the
two anonymous submissions eight times. The other 946 stories remain
in the history. No claim about them follows from this selection.

The [earlier comparison](#should-an-author-get-the-original-dispute-behind-a-handoff)
used different readers and different ballot formats. Duet asked which
book a child could more easily retell or a family would more eagerly
reread. It varied only that wording, the order of two stories and
the scheduled copy. All eight requests were shuffled with those of
the other crews. The reader had to choose, including on identical
writing. No child or family took part.

| One factor varied, others held fixed | Changed question | Reversed order | Repeated request |
|---|---:|---:|---:|
| Opening pair, all 54 crews | 58 / 216 | 122 / 216 | 48 / 216 |
| Opening pair, 49 with different writing | 58 / 196 | 102 / 196 | 48 / 196 |
| After debate, all 54 crews | 33 / 216 | 117 / 216 | 33 / 216 |

The counts track manuscript slots through reordering. The four
comparisons per factor share evidence. Among different opening texts
the reader picked second 254 times in 392 votes. On the five identical
pairs, **all 40 votes picked first**. A switch of slots in that last
group says nothing about differences in writing. The later panel
compared the starting and ending submissions. Its different numbers
cannot establish that the revisions improved the stories.

* **0530** had split the previous questions. Only one of four
  matched comparisons reproduced that split, as the independent
  reviewer had predicted would be possible. Of 49 different opening
  pairs, 31 split somewhere. Thirteen repeated a split in the same
  direction in at least one order. None kept it across both.
* **0256** got eight votes for File, then three workers voted to
  start from Brief. **0562** got eight votes for Brief, then three
  workers chose File. Four crews chose the book with zero reader
  votes. The starting votes were unanimous in 53 of 54 crews.
  A reader selecting only disputed votes would miss these examples.
* **0461** needed a retry on the first direct rereading choice after
  debate. The initial inputs matched. One successful input included
  a retry instruction. [Both attempts](../../loops/pelican-swarm-benchmark/duet-study/duet.csv#L3487)
  are in the history. Setting those two copies aside leaves
  32 of 214 question comparisons changed, 115 of 214 order
  comparisons and 33 of 215 repeat comparisons.

### Who saw the earlier votes?

Critic, defender and author challenged the evidence before two peers
and a mediator voted. Each of 209 subsequent cycles required a
bargain, a complete rewrite, two arguments, two replies, a third
vote and two polls. Workers vetoed 84 proposals and took 125.
Of those accepted, 89 changed the text. Workers still wanted
another cycle after three on 47 stories, with 11 split polls.
At the fourth-round cap both peers wanted more on 30 stories, one
wanted more on 13 and both said DONE on four. The fourth vote
changed the text on 19 of 47 stories. On **0728** both peers had
said DONE after one. They eventually took the fourth revision,
then both asked to continue. That revision won the ballot and the
supervisor recommended it.

The author could ask for all eight original judgments before each
rewrite. The shared context retained the opening exchange and the
previous cycle. There were 80 direct retrievals and 129 declines.
Of the 129, 39 followed a prior retrieval in the same debate.
The ledger distinguishes a new disclosure from a path through
earlier work. A link cannot tell us what the author attended to.

The second reading panel was held out. A separate ballot chose
between the starting manuscript and the workers' last submission.
The last submission had different writing on 43 of 54 stories.
Only 22 books sent to a supervisor differed from the starting text.
The first supervisor question arrived 887.50 seconds after the first
request. Supervisors questioned 44 authors, seven mediators, two
defenders and a critic, then recommended 22 submissions. Four heads
challenged department choices before one executive advised.
Four supervisor nominations were unclear. The seeded schedule used
the first entry for each. No book was published.

For **0562** the author opened the evidence in round one and declined
it in round two. Compare [the two lookups and rewrites](../../loops/pelican-swarm-benchmark/duet-study/duet.csv#L2943-L2959).
Even after holding all six opening responses fixed, the earlier edit
could carry a dependency on the readings. In the compact view there
were 1,672 possible reading and rewrite pairs. All had a path through
the mediator and another around the mediator. Holding the entire opening
exchange fixed left 640 directly supplied pairs, another 312 reachable
from previous work and 720 with neither route. The omitted older inputs
are gaps. No direct occurrence of the second panel appeared in the
requests checked.

Reproduce the compact calculation in a checkout with `itl` on the
path after building the page above. This uses only links in the new
turns. The two incoming manuscripts per story are source records.

```sh
loop=loops/pelican-swarm-benchmark
PYTHONPATH="$loop/duet-study:$loop:engine/python" python3 - "$HOME/pelican-duet/duet.html" <<'PY'
from pathlib import Path
import json, sys
from check import routes
from itl_inference import Ledger
from quick import load

html = Path(sys.argv[1]).read_text()
data = json.loads(html.split('id="data">')[1].split("</script>")[0])
assert data["duet"] == load()[0]["revision"]
events = data["events"]
h = Ledger()
active = {k for c in data["cases"] for k in c["events"]}
known = set(events) - active
for k in sorted(known):
    h.add("post/"+k, "book", "earlier")
for k in sorted(active, key=lambda k: events[k]["line"]):
    event = events[k]
    parents = list(event["parents"])
    if event["feedback"]:
        parents.append(event["feedback"])
    for source in parents:
        if source not in known:
            assert source not in active
            h.add("post/"+source, "older", "outside", mode="gap",
                  gaps=dict(source="outside the compact view"))
            known.add(source)
    h.add("prompt/"+k, "prompt", "duet", mode="derived",
          links=[("from","post/"+p,"supplied") for p in parents])
    h.add("post/"+k, "post", "duet", links=[("uses","prompt/"+k,"request")])
    known.add(k)
with h.native() as engine:
    routes(engine,data)
PY
```

Under the observed rules all 54 paths replayed through the vote and
ruling. Requiring both peers for another debate left 43 intact.
Always showing the original readings left ten. Never showing them
left 19. Turning off retrieval, granting a single KEEP vote a veto
and requiring both peers retained nine. Of the other 45, 33 first
needed a different author response, ten needed new reactions to the
vote and two needed new selection decisions. These are missing
observations under alternative rules. No answers were imputed.

### Would the same screen miss a lead in Java?

The [independent reviewer](../../loops/pelican-swarm-benchmark/duet-study/selection.md)
would attach the reversed order to a quoted split. I would also
surface mismatches between the reader and the crew, even on a
unanimous panel. Test whether mediators correctly report the vote
count when given a table of manuscript identities alongside the
original reasons. A team can disagree with a correctly counted vote.

On earlier Commons Pool receipts, five of 20 comparable plain versus
domain menu readings differed. Sixteen planned comparisons were
incomplete. Checking only the first display order missed both
case and model combinations with a disagreement. So did requiring the same split
on all six readings. Diagnostic 54 produced four differences in the
other two record orders. Primary 2 differed just once. One unchanged
repeat on the domain menu switched from refuted to open. These
recommendations have no authority over the Java verdict.

### Checks and costs

The scheduler in `193202649cf2` matches the file frozen on parent
`1307007d5132` at SHA-256
`f7bef1e509164b56b666c620f8d06b490d77ddf08da422a75be006cc9bfaa0f6`.
The [crossed comparison](../../engine/python/inference.md#did-the-question-matter-more-than-the-presentation-order)
is at `8503fd0c5705`, the [viewer](../../loops/pelican-swarm-benchmark/duet.html)
at `7ed52247238d` and the [native summary](../../engine/python/inference.md#how-many-sources-reach-each-target-both-ways)
at `258fa0a19a9a`. Changed checks passed with 266, 849, 269 and 1,006
tests respectively. The sets overlap. The full promotion suite was
outside this comparison.

* The live lock is
  `4a4c9095a34869f842f878665b92d20081e0e3f9fadbc9eb33e31d19a300f45e`.
  The stage took 958.61 seconds with a first response in 3.92 seconds.
  It produced 3,965 posts in 3,966 attempts. The largest client
  request was 24,168 bytes. The longest had 47 input entries.
  The clients reported 14,332,823 input, 28,452,224 cached and
  388,232 output tokens under adapter conventions. Cost was unavailable.
* The 1,000-seat roster retained the requested mix. Active seats
  included 285 Luna workers, 20 Terra and 20 Hydrogen supervisors,
  four Sol heads and one Astra executive. Workers carried the
  discussion in explicit ledger entries across fresh calls.
  With at most 108 concurrent calls, a 20 CPU quota and a 32 GiB
  cap with swap off, charged memory peaked at 9.77 GiB. Sampled
  process RSS summed to 19.35 GiB at peak and can count shared
  pages more than once. Saturation remains open.
* A seven-step journal captured two commands using a memo made
  from the Commons Pool record and the studio plan. The second
  command also declared the record as context and read the
  forecast. `itl inference` found both changes. The new query
  classified the plan as reaching the second command through the
  memo alone, the forecast around it, the Pool record both ways
  and an unused note neither way.
* The private verifier checked the new attempts against the previous
  18 stages in 178.38 seconds including export. The previous
  inventory is a byte-for-byte prefix. With the new stage there
  are 111,373 attempts, 561,879 observations and 7,112,733 links in
  1,463,806,385 bytes. SHA-256
  `90ada3aea2f44db43692b84e0f2f5d130b44341ad6bc0e93a4cca6fc74d820c3`.
  Including a private page the command took 211.52 seconds, peak
  process RSS 3,685,656 KiB. The new projection is
  [310,083 bytes](../../loops/pelican-swarm-benchmark/duet-study/duet.csv),
  SHA-256
  `2db77fa818edfe8ae23a938b7d1244764ba014258837a1641f7f8aaadb9caeb1`.
* The quick reader returned in 47 ms including startup. The new
  public page is 9,571,749 bytes. SHA-256
  `331a907b004bf85b5e9a4ce76d35e21a61d82f96be8540323806d2ce3cc488c8`.
  Chromium checks covered 18 widths, all turns, 198 scopes, 1,296
  comparison links, saved questions and invalid inputs. The public
  inventory has 371,422 observations, 6,968,420 links and 484,981,900
  bytes. Its revision is
  `f48d8b11b99aade63fb6fcc65a1aacb50c4141f8ebdba30102509e8a26198d72`.
* The small reader reproduced all 864 anonymous votes. Withholding
  `duet/read/duetbefore1-20` left a comparison unresolved in each
  dimension. Restoration resolved it and an additional vote reopened
  it. Incremental and full answers agreed at all three revisions.
  For 865 updates with a summary, median latency was 242 µs and
  p95 was 328 µs on the reading projection.
* Checking the public inventory in file-backed mode took 13.77 seconds.
  Indexing and first comparison took 5.58 seconds. The full survey
  verified 4,374,847 direct uses across 111,088 prompts. The history
  contains 155 prompts with unavailable inputs. All 3,082,351
  earlier source, opening memo and request combinations matched
  separate searches on counts and first examples. Grouped queries
  took 1.95 seconds, separate searches 3.04 seconds before Python
  classification. Including the checks, 29.04 seconds at 228,824
  KiB peak process RSS. On Crossing, the previous 3,158,120
  combinations also agreed in all four categories.
* The 608,445-byte quick archive has SHA-256
  `3d212e8a753b65ff9b01eb67c6de2224db72dcdf9d0821b79044f34b5a164b36`.
  The 29,354,714-byte local review kit has SHA-256
  `9aa0cb7e4ec3c89d5e208e829373f91878965f6b83c579a2d48a98c59d1db616`.
* The [offline reconstruction](../../verification/jobs/2026/12/18/20261218-165534-reconstruct-duet-judgments-and-repeated-48fb31180748.json)
  passed on `018a2067ee3c` in 76 seconds with networking off and
  2.9 GiB peak memory. The runner staged six outputs at 17:02:34 UTC.
  It required the exact history and page digests, recomputed both
  assessments and the saved question, checked missing evidence and
  exercised the Java selection. The study's 584 changed checks passed.

### What remains open

Two optional combined checks reached the 1 GiB scope limit and were
killed. One combined the full file-backed history, discussion, routes
and browser comparison. The other combined archive extraction and
compact recipient verification including reconstruction of both
assessments. Neither completed under that cap. The independent
review's 27 distinct citations expand to 31,214 occurrences of 3,509
unique observations, about 46.6 MB of canonical rows versus 5.2 MB
shared. This is one possible source of pressure. The kill alone
does not locate the allocation. Leave both tests for a later attempt
after measuring per-step memory and sharing ancestry across citations
or streaming verification. The compact reader archive worked after
extraction and all 254 full archive file digests matched.

Previous stopped trials remain closed. The provider limit at
`worker-877-h11-518-1` needs independent evidence of renewed Claude
capacity under sustained mixed waves. The Caucus timeouts at
`aopencasekeep1-777` need evidence at comparable prompt lengths
and load. The Java lookup at `0-5-ask` returned an unparseable
answer. Test again only with evidence of reliable bounded choices
within 45 seconds under that load.

## Should an author get the original dispute behind a handoff?

**Make the disputed versions available when a writer is trying to
recover a lost scene. Keep the evidence for that choice separate from
any judgment about the better book.** Giving one author the original
file coincided with more rejected wording coming back. The initial
reader advantage disappeared as workers argued and voted.

[Start here](../../loops/pelican-swarm-benchmark/crossing.md) ·
[Plan](../../loops/pelican-swarm-benchmark/crossing-study/plan.md) ·
[Selection challenge](../../loops/pelican-swarm-benchmark/crossing-study/selection.md) ·
[Second reading](../../loops/pelican-swarm-benchmark/crossing-study/persistence.md)

```sh
study=loops/pelican-swarm-benchmark/crossing-study
python3 "$study/quick.py"
python3 "$study/persistence.py" --story 530
python3 "$study/challenge.py"
python3 "$study/review.py" --out "$HOME/pelican-crossing"
python3 "$study/review.py" --question "$study/question.json" --binary itl
python3 "$study/review.py" --story 901 --keep both --rule either --cap 2
python3 "$study/scale.py" --history "$HOME/pelican-crossing/history.jsonl" --binary itl --spool "$HOME/pelican-crossing"
```

Open **crossing.html** and choose **Open question** with
[question.json](../../loops/pelican-swarm-benchmark/crossing-study/question.json).
Compare the first author turns. Pin a later vote and export your own
question. **Read reviews** gives two assessments that a recipient can
recompute against the same observations.

### How a unanimous vote can mislead

In [0901](../../loops/pelican-swarm-benchmark/crossing-study/crossing.csv#L375-L377),
Brief and Echo started with identical 5,694-byte requests. File had
8,696 bytes. Brief returned the incumbent verbatim. Echo wrote
different text, and the hidden readers gave it a YES majority. The
crew never saw Echo. A reviewer had predicted at least one veto.
Brief did vote unanimously to keep the incumbent. Its first vote was
between submissions with **identical writing**. The second and third
proposals were different and lost unanimously too. File took three
successive rewrites and won the ballot. The supervisor said NO.

The ten rooms had each written 100 complete stories. We revisited the
100 later crews at their last Quorum worker poll. Both peers wanted
more debate at the cap on 80 paths in 54 crews. We kept one such path
per crew, drawing by seed when both qualified. A worker mediator saw
the dispute through that poll. The next critic, defender and mediator
negotiated from a summary, the advanced book and a fixed objection.
The author made three proposals in shuffled dispatch order. Only
File's initial author request prepended the previous incumbent,
proposal, two arguments and three votes. Neither debate received
the later Quorum grades, ballot or supervisor decisions.

| What reappeared from the rejected version? | Brief | Echo | File |
|---|---:|---:|---:|
| Whole spread in the first proposal, out of 49 aligned stories | 4 | 4 | 13 |
| Whole spread in the final submission, out of 49 | 4 | Held out | 7 |
| Three-word sequence in the first proposal, out of 44 with candidates | 7 | 7 | 21 |
| Three-word sequence in the final submission, out of 44 | 9 | Held out | 16 |

A whole spread has to match the rejected text at that position and
differ from the advanced one. Five stories could not be aligned.
Eight of the 49 aligned pairs had identical writing and no possible
contrast. The first comparison changed four times on the unchanged
repeat and 13 times between Brief and File. For the exploratory
[phrase check](../../loops/pelican-swarm-benchmark/crossing-study/traces.py),
we excluded every three-word sequence present in any of the seven
shared choices or reasons, then looked anywhere within a spread.
Ten stories had nothing left to track. Neither check establishes
copying or measures whether a condition survived.

* **0431** brought back eight spreads in File. Four were still there
  after a third debate, the ballot and a YES recommendation.
* **0447** brought back spread 12 on all three File rewrites.
  Every rewrite lost. Brief alone had a match on the final submission.
* **0972** recovered spread seven on Brief alone. Seeing both drafts
  was unnecessary for that observed match.

### What happened before escalation?

Each active path required two whole-book revisions and a third when both
peers asked again. The 108 paths generated 286 proposals plus 54 Echo
controls. Workers advanced 175 and vetoed 111 of the 286. In 46 votes
the writer returned the incumbent's exact text, including 26 TAKE
decisions. Twenty-one first votes split across conditions. Three of
those splits nevertheless advanced identical writing.

After one round both peers said DONE on 14 paths. Seven finished with
different text after further work. Two even requested a third debate.
At three rounds both peers still wanted more on 58 of 70 paths.
Seventeen of those 58 had vetoed every rewrite. Keeping a book, asking
to keep working and liking the result are three different judgments.

Three neighboring readers judged each incumbent and every proposal,
including vetoes and controls. They answered a retelling question
1,182 times. They disagreed in 62 of 330 same-reader comparisons on
identical writing. The grades were held out of the debate and selection.
The ballot asked which book a family would read again.

| Which manuscript gets counted? | Brief alone YES | File alone YES | Both YES | Both NO |
|---|---:|---:|---:|---:|
| First proposed | 1 | 6 | 40 | 7 |
| Advanced by first vote | 1 | 2 | 41 | 10 |
| Sent to the ballot | 7 | 0 | 41 | 6 |

In six of those seven final disagreements the ballot chose File. The
seventh chose the original. Four disagreements survive restriction to
the 29 ballots with three distinct texts. All four chose File. On
[0530](../../loops/pelican-swarm-benchmark/crossing-study/crossing.csv#L3895-L3904)
Brief got three YES readings, File three NO readings. File won and the
supervisor recommended it. Different questions, variation between
readers and different versions can all matter. No child readers took part.

The first supervisor question came 1,001.30 seconds after the first
request. Supervisors asked 50 authors, three defenders and one mediator
to testify. They recommended 19 of 54 submissions. Department heads
challenged each other's nominations before one executive recommendation.
No book was published.

### Which evidence could actually reach the writer?

The [journal CLI](../../engine/cli/README.md#can-a-source-reach-the-same-decision-two-ways)
now suggests a follow-up when a shared source arrived indirectly. Try
`itl inference --bypass SOURCE HANDOFF TARGET` at the same revision.
A local session summarized a real Commons Pool inventory and copied
the summary twice. Output hashes were identical. The second copy also
declared the inventory as context. The command showed the same two file
links through the summary and the additional direct route. The offline
demo traces a different second route through a conversation predecessor.

The [native index](../../engine/src/inference.rs) can now return one
shortest path and each hop's evidence label for either route. The
[Python reader](../../engine/python/inference.md#how-did-the-source-get-there)
can ask about many sources against one handoff. In the new workshop
all 162 first writer requests had paths through **and** around the
mediator if scheduling dependencies counted. Removing dispatch controls
left paths around the memo on every File request and 24 each for Brief
and Echo. In those 24 stories the old incumbent had fed its own
replacement. Holding the advanced manuscript fixed removed all those
extra Brief and Echo paths. Only File included the rejected submission
directly. The private verifier checked the prepared inputs. Provider
delivery, hidden state, interpretation and influence remain unknown.

Changing the veto to require both peers, letting either ask for more
and cutting the cap to two preserves eight complete decisions. Nineteen
crews need new debate and 27 a new ballot. The cap overrides the
changed poll rule here. Restoring a cap of three exposes the poll
change and leaves 24 complete decisions. These are the first missing
steps under the replay rules. No substitute decisions were generated.

### A challenge from outside the selection

The first independent reconstruction skipped the random draws made
during room assignment. It predicted eight qualifying rival cases.
Replaying initialization and checking every path and ballot order gave
seven. Across all allowed draws the range is four to ten. The original evidence is
unchanged. Six crews with no joint request got NO majorities on both
final versions. On **0882**, both pairs said DONE and all six hidden
readings said NO.

The reviewer tried the same two-answer selection on the Commons Pool
record. Twelve of 36 planned lookups had two open recommendations,
ten other pairs answered and 14 were incomplete. Three of the ten
agreed on refutation from a diagnostic outside the registered search.
Restricting review to joint requests would leave those cases out.
The Java authority and the studio retain their own decision rules.

I would next separate access to the rejected writing from access to
the votes. Hold each writer's other inputs fixed, repeat the control
and include a random sample of crews that stopped. Independently repeat
the retelling and rereading questions on the same shuffled manuscripts.
That would test two explanations the current comparison cannot separate.

### Checks, time and storage

* The plan and scheduler were fixed on parent `ef49a63d0d9a`.
  The [scheduler](../../loops/pelican-swarm-benchmark/crossing.py)
  at `291182497656` matches SHA-256
  `8cfe35cde6fe5bd563f6c818e999d746cd3712cad258a7ff29cdf55e2b1054ce`.
  Native path witnesses are at `353fbd52cfc9`, the page and paired
  questions at `e6fd1f66dab0`, the journal CLI at `47583bb13271`,
  the study at `03fa99d9a536` and the file-backed reader at `72d0e6b082af`.
  The local checkout includes the inference changes since the
  reference, including `6ef93b16a482` on `develop@origin`.
* Live lock
  `e3fd1fad229ff87c738bde4c511f89f59bd738a3386df9b5b54d1c6e69902e26`.
  All 4,543 calls returned on their first attempt. The stage took 1,093.81 seconds.
  The first answer took 3.84 seconds. We used 108 concurrent calls,
  a 20 CPU quota and 32 GiB with swap off. Peak charged memory was
  9.97 GiB. The sampled sum of process RSS peaked at 19.47 GiB and
  can count shared pages repeatedly. The run fits the limit and
  leaves the saturation point unknown. The largest request was
  44,127 bytes. The longest had 93 entries.
* Of 1,000 roster seats, 303 Luna, 20 Terra, 20 Hydrogen, four Sol
  and one Astra participated. Workers carried state through the
  explicit ledger across fresh client calls. The clients reported
  15,424,213 input, 32,690,218 cached and 453,690 output tokens under
  the adapter's conventions. Dollar cost was unavailable.
* The private history across 18 stages includes 107,407 attempts,
  541,926 observations and 6,808,984 links in 1,419,058,119 bytes,
  revision `4905cbfc34519ed3a820760ac5cde1d3e4f829cff3a32cddd6b7a8d7b74e799a`.
  Verification and export took 151.89 seconds. Including public
  reconstruction, the private page and process exit took 188.20 seconds
  with 3,826,728 KiB peak RSS. Both inventories preserved their entire
  Quorum byte prefixes.
* The 391,893-byte [public table](../../loops/pelican-swarm-benchmark/crossing-study/crossing.csv)
  has SHA-256 `c6f2292136314e236d236c837aa0bfbb02ac0ec95cbce02f71006ae27e5ead3d`.
  Revision `98d93abee48b1baa2aa7a1bf3fe3d99c47e37f93be50f2fe8be10f1eb5e84e0a`
  holds 358,483 observations and 6,677,814 links in 465,128,310 bytes.
  The public reconstruction can check the projections for consistency.
  It cannot recalculate them from the private manuscripts.
* The small example answered in 44 ms. Chromium loaded the
  199,088,071-byte public page in 1.48 seconds. The browser and ledger
  agreed on 2,376 filtered views. We checked 141 paired questions,
  a downloaded question and a returned assessment. Withholding the
  first File reading on **0021** left one comparison unresolved.
  Restoring it resolved that case. A late duplicate reopened the case.
  A full calculation agreed at all three revisions. Earlier snapshots
  remained intact. Across 109 updates including sensitivity counts,
  the median was 101 µs and the 95th percentile 169 µs.
* On this export, in separate processes, the installed
  [inference reader](../../engine/python/inference.md#inspect-a-large-inventory-with-less-memory)
  verified rows in memory in 12.99 s at 641,468 KiB peak RSS. With
  `--spool` it took 16.79 s at 168,528 KiB. The first comparison of
  scene matches took 2.12 and 2.31 ms respectively after loading.
  Both produced the same comparison digest. Large answers and indexes
  still use memory. These are individual measurements on this host.
* The [route survey](../../loops/pelican-swarm-benchmark/crossing-study/scale.py)
  ran within a 1 GiB process group in 40.85 s including import,
  indexing and a cross-check. All 3,158,120 distinct same-story
  triples agreed with the single-target ancestry partitions.
  With dispatch edges excluded, 59,922 had only a path through the
  memo, 50,545 only one around it, 1,006,092 both and 2,041,561
  neither. These count comparisons over recorded events. The batch
  flags took 12.97 s and the per-target partitions 3.58 s. A dense
  question like this one benefits from one traversal per target.
  On the warm index 4,291,210 direct post uses across 107,123
  prompts took 254 ms to count. There were 155 unobserved inputs.
* The [offline job](../../verification/jobs/2026/12/18/20261218-161620-rebuild-the-crossing-handoffs-and-compet-33b7feb5fb6c.json)
  passed on `03fa99d9a536` with networking off. It required the
  original history and page hashes and six outputs. Elapsed time was
  81 seconds at 3.2 GiB peak. The runner staged its receipt at
  16:19:56 UTC. The changed selections passed 266, 986, 293, 537,
  237 and 844 checks with overlap.
* The local review kit is 40,553,640 bytes, SHA-256
  `d65acee6ef31a9938f48d9e9bdfbc19ab02ca28da37f3e4f4dd590507bf6792f`.
  A clean extraction verified the inventory and file hashes, both
  assessments and the compact examples. The 92,483-byte quick kit
  has SHA-256 `ef54d1a147e00f3ece05ba17b1839265fac069cf4b6832184e23edf5713d9d32`.
  It reproduced the quick output with an empty environment apart
  from its path, home and temporary directory.
* No stopped trial was resumed. The earlier Haiku provider limit
  at `worker-877-h11-518-1` needs independent evidence of renewed
  capacity across sustained mixed waves. The Caucus timeouts on
  `aopencasekeep1-777` need evidence at comparable prompt lengths
  and concurrency. The unparseable Java reply on `0-5-ask` needs
  reliable bounded choices within 45 seconds under that load.

## Should the defender hear the critic before committing?

**Keep an independent first vote and open the criticism during debate.**
That is my recommendation for preserving disagreement. A team that
wants earlier convergence might prefer Reply. Neither goal settles which
book is better.

[Start here](../../loops/pelican-swarm-benchmark/quorum.md) ·
[Plan](../../loops/pelican-swarm-benchmark/quorum-study/plan.md) ·
[Independent challenge](../../loops/pelican-swarm-benchmark/quorum-study/selection.md)

```sh
study=loops/pelican-swarm-benchmark/quorum-study
python3 "$study/quick.py"
python3 "$study/timing.py" --ms 500000 --story 21
python3 "$study/review.py" --out "$HOME/pelican-quorum"
python3 "$study/review.py" --question "$study/question.json" --binary engine/target/release/itl
python3 "$study/scenes.py" --exclude-earlier --minimum 2
python3 "$study/challenge.py"
python3 "$study/check.py" --binary engine/target/release/itl
python3 "$study/scale.py" --binary engine/target/release/itl
```

Open **quorum.html** and choose **Open question** with
[question.json](../../loops/pelican-swarm-benchmark/quorum-study/question.json).
Start on **0021**. The two unchanged calls both said KEEP.
The defender who saw the criticism said TAKE. The later binding votes
were unanimous in opposite directions. On **0056** the same initial
split ended with two unanimous KEEP decisions. On **0172** every
opening vote said TAKE, yet Solo later chose KEEP. Inspect the
intermediate arguments in the ledger. A change in their wording
may matter even when the votes stay the same. On
[lines 124–126](../../loops/pelican-swarm-benchmark/quorum-study/quorum.csv#L124),
Solo and Echo each started with the same 7,816 bytes. Reply added
215 bytes after the eleven common entries. Reply started before either
control. The labels describe conditions, independent of timing.

### How much disagreement disappeared?

The original ten rooms had written 100 complete stories each. We continued all
100 crews working on the selected stories. Each got the two completed
Caucus rewrites in shuffled order, together with both negotiations.
No unfinished turn was resumed. The other 900 stories remain in the
inventory. Each crew used one critic response for both paths. Each defender got
eleven entries on Solo and Echo and one extra on Reply, the critic's
vote and reason. No subsequent request used Echo.

| Out of 100 stories | Solo | Echo | Reply |
|---|---:|---:|---:|
| Defender sided with critic | 62 | 73 | 93 |
| Defender disagreed | 38 | 27 | 7 |

Two unchanged calls disagreed **27** times. Reply differed from Solo
37 times. Among the 73 pairs with matching Solo and Echo votes, Reply
alone agreed with the critic 18 times and alone disagreed twice.
**0849** is a contrary case. The critic, Solo and Echo favored the
second manuscript. Reply argued for the first and the binding majority
followed it. A single repetition, common seats, task wording, ordering,
different prompt lengths and unobserved provider state limit attribution.

| Defender's opening votes on Solo and Reply | Same binding choice | Different binding choices |
|---|---:|---:|
| Same | 58 | 5 |
| Different | 18 | 19 |

Of 24 different choices, two were between identical manuscripts.
A second reviewer asked for different writing and matching independent
votes. This leaves 63 stories, 19 opening disagreements and 13 different
binding choices. Eleven belong to both sets. Their stricter question
and mine share the same history. Both are preserved in the discussion.

### Does a losing version disappear?

The 200 paths each negotiated a new ending, wrote a full manuscript,
argued both sides, voted and polled the peers. Both peers asked for a
second round on 59 Solo paths and 52 Reply paths. Of the resulting 311
rewrites the workers advanced 139. There were 172 vetoes.

The [spread check](../../loops/pelican-swarm-benchmark/quorum_scenes.py)
looks for a whole spread with the same words at the same position
as the rejected opening version and different words from the winner.
Of 200 first rewrites, 24 paths had no opening contrast and ten
had an unaligned book. Among the remaining 166, 64 had a match.
Only 45 still had one on restricting the count to positions absent
from both supplied earlier incumbents and requiring both to align.
On **0021**, Reply's rewrite matched spreads 10 and 12 of the rejected
book. That rewrite was itself rejected. Following only the winner
would miss this work. A match cannot establish copying.

Twenty-seven final submissions had such a match. Thirteen reached
senior review through one of the two working paths. The opening control
won 25 of the 100 ballots and has no corresponding worker path.
Restricting the 13 to spreads without the earlier matches leaves
ten books. **0672** is a useful warning. Eleven of its spreads
matched the rejected version alone against the opening winner.
Ten were also in one or both earlier incumbents.

The comparisons are local to one story and spread position. A missing
or malformed spread leaves that manuscript unaligned. A match is on
the sequence of words, ignoring case and punctuation. Of the 311
rewrite responses, 63 repeated their incumbent byte for byte.

Eighty paths still had two MORE votes at the cap. A three-round
limit alone leaves 46 crews with all their recorded decisions and 54
needing new debates. Changing three settings together (both peers
required to keep, either can reopen, cap three) leaves only three
crews with complete decisions. The replay stops at the first unsupported
request for each path. Keep those questions open for future trials.

### What did the readers see?

The [second reviewer](../../loops/pelican-swarm-benchmark/quorum-study/challenge.py)
recovered both Caucus panels by submission ID after shuffling.
On 14 of 88 distinct pairs one side earned more YES votes twice,
even giving every missing vote to the rival. Excluding retried
readings reduces this to eight. Requiring opposite majorities twice
leaves **0440**, **0447** and **0778**. On **0697** one slot led
twice on identical writing. The old panels assessed one objection.
The new anonymous panels predicted whether a child could retell
the ending. They never supplied evidence to the crews.

On **0447** Solo and Echo disagreed. After debate, Solo advanced the
book that lost both earlier readings. Reply advanced the other one.
The new majorities said NO and YES respectively. On **0440** and
**0778** both paths chose against the earlier majorities and both got
YES on the new question. Changing the check changes the interpretation.

There were 1,533 anonymous readings on 511 submissions. Comparing
the same seat on identical text within a story gave 81 opposite
answers in 357 pairs. A book can participate in several pairs.
The two final submissions differed in text on 64 stories, yet
majorities on the retelling question differed on only 16 of 100
stories. Nine favored Solo and seven Reply. Agreement with a critic
does not settle reader preference.

The ballot chose 35 Solo slots, 40 Reply and 25 controls. Slot
duplication matters. Only 40 choices were new rewrite IDs, 19 Solo
and 21 Reply. Supervisors questioned 92 authors, four mediators,
three critics and one defender before recommending 51 books and
declining 49. The heads challenged one another's nominations.
Executive advice favored the earlier Closed submission on **0378**.
No book was published.

I would next randomize access to the critic's vote and reason
separately, reverse manuscript order and repeat each condition.
Check the risks each defender names before seeing the vote and
ask other readers both questions. Include **0849** to test a case
where the otherwise less common direction occurred.

### Where did waiting matter?

At 176 concurrent calls in Charter, all 2,368 initial requests from
60,000 through 69,999 bytes succeeded. At 224 in Caucus, 30 of 1,851
timed out. For this separate comparison we used 144 calls at most
and a shorter history of the two negotiations. The prior timeout,
Claude limit and Java failures remain closed. This comparison cannot
isolate a change of concurrency or establish reliability at 224.

The first negotiation started 198.88 seconds after the first call.
The first full rewrite came back at 321.81 seconds. The last opening
binding decision took until 796.58 seconds. The [timeline](../../loops/pelican-swarm-benchmark/quorum-study/timing.py)
checks when the named inputs were recorded and when the worker
actually started. Only the worker debates ran independently.
The recording retains a common start, client limits and a final join.

At 500 seconds, 144 paths had all three opening votes and had
already finished the critic's next turn. A two-path prerequisite
would admit 110 paths at that cut and the old studio-wide rule
none. On **0021** Reply had already finished a whole rewrite
while Solo still lacked its three binding votes. This is a
comparison of recorded input availability, without rescheduling
the same service or manufacturing any replies.

The new [requirements query](../../engine/python/inference.md#which-groups-have-all-their-inputs)
separates absent IDs, missing evidence and exclusions. An ordinary
four-action session using the installed reader showed identical output
and one extra declared context input. On the earlier Caucus data,
requiring first attempts alone reduces 163 eligible paths to 139.
Removing one real reply on **0029** and restoring it brought four
groups back. The 3,999 incremental summaries over 602 groups took
0.99 µs median and 3.06 µs at the 95th percentile, excluding append.
The full and compact projections agreed.

In [Commons Pool](../../loops/java-formal-verification/pool-status.md#which-comparisons-have-all-three-readings)
22 of 36 lookups have all three parent readings. Requiring both menus
and models at the same case and order leaves one of nine groups,
dropping the diagnostic 54 disagreement. Of eight lookups where
status was added, three recommendations moved toward the registered
disposition and two away. A reader might reasonably abstain without
the primary result. No additional Java model calls were made.

### Evidence and limits

- The [scheduler](../../loops/pelican-swarm-benchmark/quorum.py)
  was pinned on parent `9c51686a098f` and matches `9058f776da29`,
  SHA-256 `2fd551081fcef8e5cd80e771f31e689de023de2d00af528d010cb30a6bf88591`.
  The requirements reader is `1a19e6e7e266`, the page and spread
  reader `51b7197e6f19` and the [portable study](../../loops/pelican-swarm-benchmark/quorum-study/)
  `2a9126ce3fe2`. Earlier interrupted inputs retain their own pins.
- Live lock
  `fec8d7e2193714ad166b97fdc332eab5029adc77ee74ad21c415180837b63776`.
  Under the 32 GiB limit with swap disabled and 20 CPUs of quota,
  the live stage took 1,707.92 s. First return at 3.80 s. Peak
  charged memory was 10.75 GiB and peak summed sampled process
  RSS was 24.89 GiB, which can count shared pages repeatedly.
  The largest client request was 43,916 bytes. The longest had 93
  entries. Peak concurrency was 144. This demonstrates operation
  within the limit. The run did not exhaust the available memory.
- All 6,807 calls returned on the first attempt. Of 1,000 inherited
  seats, 475 Luna, 20 Terra, 20 Hydrogen, four Sol and one Astra
  were active. The Claude seats remained out after the earlier
  provider limit. The clients reported 24,752,150 input, 48,731,136
  cached and 644,160 output tokens under the adapter's conventions.
  Dollar cost is unavailable.
- The private 17-stage history contains 102,864 attempts, 519,035
  observations and 6,566,910 links in 1,376,722,273 bytes. Revision
  `f0b635f9b90f4446389f880e69286c6bc6f091175b138dbeee77ead679826f5c`.
  Verification and export took 96.94 seconds. With the public
  reconstruction and private page, 132.10 seconds wall time and
  3,729,732 KiB peak RSS.
- The [public table](../../loops/pelican-swarm-benchmark/quorum-study/quorum.csv)
  is 574,065 bytes, SHA-256
  `aa1c537b845079a15c0de1342fb054179611f1d2b4a9bb9267ccfa5707455dff`.
  Public revision
  `d862a7d20bd11fef0bb47296fcf18aebb61c639b9df27ddf28b6955322ef859d`
  has 343,065 observations and 6,448,467 links in 447,365,954
  bytes. Reconstruction took 19.03 seconds. Both histories
  preserve the complete previous byte prefix. The public table
  checks earlier comparisons for consistency and withholds model
  writing. It cannot verify the original bytes independently.
- The three-file quick reader gave a first answer in 50 ms.
  Chromium loaded the 190,696,475-byte public page in 1.90 seconds.
  The browser and ledger agreed on 10,571 filtered views, 72 replay
  settings, 2,340 input intervals and 42 clock cuts. The paired
  question and a new assessment replayed. The outer local script
  exited on signal 15 before writing its final marker. All eight
  timed subprocesses produced their complete reports, including
  the browser checks under their own resource scope. An independent
  clean extraction of the 39,149,649-byte kit reproduced the history,
  both assessments, policies, HTML, challenge and saved answer.
  Archive SHA-256
  `cea5c4c3969adb7bc84a64576f12846a76fcc705ac136ae352bd5b6cf009977e`.
- The [native comparison](../../loops/pelican-swarm-benchmark/quorum-study/check.py)
  checked 2,400 routes with and without dispatch controls. None of
  4,033 held reply IDs (including earlier gaps) appeared directly
  in the 6,807 new requests.
  Counting the 651,926,811 earlier × new prompt pairs on the warm
  index took 167 ms. These are comparisons over the same history.
  The [scaling check](../../loops/pelican-swarm-benchmark/quorum-study/scale.py)
  matched all counts and first examples on 4,032,014 distinct
  within-story pairs, 87 ms grouped and 6.30 seconds streamed.
- For 101,425 prompts with direct contributions there were 3,322,933
  distinct group memberships. We excluded 1,000 prompts without
  contribution links and 155 unobserved inputs. Restoring
  `post/xobject2-900` in a status projection completed 432 groups
  in 451 µs including append and summary. The full requirements
  calculation took 3.92 seconds. Withholding the first-round Reply
  assessment on **0021** left one unresolved comparison. Restoring it
  resolved that comparison. A late duplicate reopened it while
  preserving the earlier snapshot. The full and incremental answers
  agreed. Across 201 updates with sensitivity counts the median was
  157 µs and the 95th percentile 242 µs.
- Changed-test runs passed 523, 827, 269 and 353 checks in
  overlapping selections. The [offline reconstruction job](../../verification/jobs/2026/12/18/20261218-153612-rebuild-the-quorum-worker-debates-and-co-2d4bf023c282.json)
  passed on `2a9126ce3fe2` with networking disabled, five required
  outputs, 1m49s elapsed and 3.1 GiB peak memory. The receipt
  was staged in the runner workspace at 15:40:16 UTC.
  The decision about when to reveal the critic's position remains
  with the studio.

## Should both peers get the reports behind one memo?

**Keep the reports available for inspection. Test a smaller synchronization
boundary before making disclosure automatic.** We got a different
preliminary majority on 15 of 100 stories. On 11 of the 15, the critic
and defender gave the same votes on both paths. Their reasons differed.
In each of those 11 the mediator broke the tie differently without
having received the reports directly.

[What to open](../../loops/pelican-swarm-benchmark/caucus.md) ·
[Plan before dispatch](../../loops/pelican-swarm-benchmark/caucus-study/plan.md)

```sh
study=loops/pelican-swarm-benchmark/caucus-study
python3 "$study/quick.py"
python3 "$study/barriers.py" --story 440
python3 "$study/review.py" --out "$HOME/pelican-caucus"
python3 "$study/review.py" --question "$study/question.json" --binary engine/target/release/itl
python3 "$study/challenge.py"
python3 "$study/check.py" --binary engine/target/release/itl
python3 "$study/scale.py" --binary engine/target/release/itl
```

Open **caucus.html** and import
[question.json](../../loops/pelican-swarm-benchmark/caucus-study/question.json).
**0131** shows the difference between giving a peer more evidence
and giving the mediator a new answer. Compare the critic's two turns.
They share 130 inputs. Closed ends with the Marks memo, while Open first
inserts judgments on the incumbent and the proposal at positions 131
through 136. The memo moves to 137. The peers still split TAKE and
KEEP. The mediator heard both replies and voted TAKE on Closed and
KEEP on Open. After cross-examination all three voted TAKE on each path.

### The first blocker

The live trial stopped during the joint review of the first rewrites.
At [line 3553](../../loops/pelican-swarm-benchmark/caucus-study/caucus.csv#L3553)
on **0778**, Luna worker 750 exhausted three attempts at
`aopencasekeep1-777`. The defender was to argue for the incumbent.
The 64,133-byte initial request timed out after 90.132 seconds.
Two retries, each appending a 79-byte correction, timed out after
90.046 and 90.056 seconds. The last failure was event 3,727.
Already running work continued to return. The batch closed with one
exhausted turn and 155 planned turns without recorded attempts.

There was **no vote on the new proposals, final ballot or senior
review**. The earlier binding votes were complete. The interruption
snapshot is separate from a completion lock. Leave the trial closed.
A new trial would be justified by independent evidence that long
requests like these can complete reliably inside the client deadline
under the proposed load. Start with fewer concurrent calls and compare
timeout rates at the same prompt sizes. The observed timeouts do not
identify their cause. The earlier Claude provider stop and missing
Java decisions also remain closed.

### What could have continued?

The first review batch required two arguments and six blind readings
per path. Workers never saw the new blind readings. A missing
reading anywhere blocked debate everywhere. The [prerequisite
calculation](../../loops/pelican-swarm-benchmark/caucus-study/barriers.py)
holds every actual reply fixed and returns the missing IDs for each
proposed rule.

| Replies required before the next peer vote | Paths with inputs out of 200 | Crews with both out of 100 |
|---|---:|---:|
| All crews, arguments and readings | 0 | 0 |
| All crews, arguments alone | 0 | 0 |
| One crew, arguments and readings | 44 | 22 |
| One crew, arguments alone | 130 | 65 |
| One path, arguments and readings | 88 | 22 |
| One path, arguments alone | 163 | 65 |

I would let each path proceed after both arguments, with the blind
readings still required for senior review. A competing reason to keep
crews together is to reduce differences in when the two paths meet
the service. An eligible path still needs actual worker decisions.
These counts supply no counterfactual replies or timing estimates.

### What changed when the workers debated?

The ten original rooms each wrote 100 books. We continued the same
100 crews after the Marks memo, before the peers voted. The other
900 stories remain available. Closed repeated all 200 original peer
requests with identical initial bytes. Open inserted six reports
with retained reasons into each peer request. Their order was implicit.
Length changed too. No retries affected those opening requests.
The mediator received only the peer handoffs and shared ledger.
All three then voted again after a critic's challenge and the
defender's answer. Only these last votes chose a book for rewriting.

| Changed from original Marks | Closed alone | Open alone | Both | Neither |
|---|---:|---:|---:|---:|
| Individual peer votes, 200 | 12 | 17 | 7 | 164 |
| Preliminary majorities, 100 | 5 | 10 | 6 | 79 |
| Binding majorities, 100 | 4 | 6 | 7 | 83 |
| Binding, no crew retries on these votes, 79 | 4 | 3 | 7 | 65 |

Just five of 15 initial differences persisted. Five other disagreements
appeared. Two of the ten binding differences handed over identical
prose, including **0841** where all four submissions had the same text.
The [independent reviewer](../../loops/pelican-swarm-benchmark/caucus-study/independent.json)
looked for a peer switching only in Open and a majority switching only
in Open. The two sets of 17 and ten crews overlap only on **0672**,
where the original peers agreed. Selecting previous tie breakers alone
misses it. On 12 earlier splits decided against the memo, four preliminary
majorities changed only on Open. In all four both peers kept their votes
across all three settings.

The same reviewer asked what remained without retried votes.
Withholding only those responses leaves five crews without a definite
majority on at least one path. Withholding also the later mediator
answers that had those votes as inputs leaves **21**. The same distinction
arises on [Pool](../../loops/java-formal-verification/pool-status.md#which-requests-named-the-rule-directly).
When the plan or status entered a decision, a change in recommendation
could leave the reported finding untouched. Of eight added status
reports, five changed only the recommendation relative to two agreeing
controls. One changed only the finding. Fourteen of 36 lookups lack
decisions. No new proof ran.

### What happened to the books?

Each path negotiated a new ending, protected a scene and asked the
author for a twelve-spread book. Authors had a median 146 input entries.
Of 200 proposals, 40 copied the incumbent exactly, 25 changed one spread,
120 changed at least two, and 15 lacked comparable structures.
The two blind panels of three had 1,085 usable judgments across
1,200 slots. Both panels reached a majority on 172 proposals.
They differed on 23 of those. A majority needs two matching answers
and may survive a missing third response.

Compare **0440** and **0778**. In both stories every opening vote was
KEEP. Both have all twelve new judgments. On 0440 both panels found
only the Open rewrite answered the fixed objection. On 0778 both
found only Closed answered it. The latter proposal copied an earlier
submission with mixed verdicts. This is a reason to inspect competing
drafts before treating any of the votes as evidence of a better book.

A three-word phrase from a report, absent from the common contributions,
verdicts and memo, appeared in 13 Open and 12 Closed first peer
replies. A matching phrase appeared in a subsequent mediator reply
in two crews on each path. Wording can coincide even when the worker
had no direct access. Try showing the mediator identical split votes
with no explanations, Closed explanations and Open explanations.
Repeat each condition and review unfamiliar cases where the caveat
changes the decision. Keep automatic adoption and publication separate.

### Find the same source in an ordinary session

Start with `itl inference`. Copy a changed producer ID into
`itl inference --source ID`. The [CLI](../../engine/cli/README.md#why-did-todays-run-differ)
lists the later attempts that declare the source, with position and
role for each use. On the installed demo draft 03 appears in four
attempts, three times as a file and once as context. In a fresh
four-action session using the Pool history, the last two outputs
matched. Both used the same file producer. Only the second directly
declared the original evidence as context. The first had a path to it
via that file producer. The wrapper does not establish provider delivery.

The [Python reader](../../engine/python/inference.md#where-does-a-source-appear-directly)
uses the same native index for many sources. The engine counts every
direct occurrence. Unobserved targets stay unknown. In the 4,000
Caucus slots we queried 2,400 reports in 13.4 ms on the warm index.
Only the expected 200 requests had direct report links, six each.
The 155 unobserved inputs were marked unknown. We checked
14,400 paths with and without dispatch links.

### Evidence and limits

- The [scheduler](../../loops/pelican-swarm-benchmark/caucus.py)
  was fixed on parent `246595e682d7` and matches `225b6334d418`,
  SHA-256 `85abb00bd231ce055b725ee3ad7a18d2f0e37557413e89f2e904736d94f9bc2e`.
  The CLI and adapter are `38c1499f50bf`, question reader
  `86664daebc58`, interruption support `b67a0f0dab7a` and portable
  study `ecf373c57703`. All commits are local submissions.
- The live process group had a 20 CPU quota, **32 GiB** memory limit
  and swap disabled. Peak memory was 14,377,140,224 bytes (13.39 GiB).
  The 39,989,489,664-byte sum of process RSS counts shared pages more
  than once. Elapsed 919.21 seconds. First result 4.79 seconds after
  dispatch. Peak concurrency 224. Largest request 76,819 bytes.
  Of 1,000 inherited seats, 475 Luna workers acted. The other models
  did not run in this continuation.
- **3,844 usable replies in 3,972 attempts**. Of the successful
  turns, 3,722 succeeded on the first attempt, 119 on the second and
  three on the third. There were 128 timeouts. The clients reported
  43,221,885 input, 28,068,855 cached and 351,408 output tokens on
  3,844 calls. Complete cost and unreported usage are unknown.
- Interruption pin
  `6a408741cae59bd70510aa3a68cfb96d462406f6050fda788c46e10f142ae7ab`.
  Verification through 16 stages yielded private revision
  `2c51258efdb87454b3968e319422682f379eaea90c89fb8f61a9c7455d3a7a88`.
  Its 96,057 attempts produced 484,728 observations and 6,341,831
  links in 1,319,818,766 bytes. Check and export took 104.18 seconds.
  An independent invocation including the private page took 207.45
  seconds wall time and peaked at 3,563,400 KiB RSS.
- The [public table](../../loops/pelican-swarm-benchmark/caucus-study/caucus.csv)
  has 342,918 bytes and SHA-256
  `f97801302651abb6d5f28264f10600814b53cc0837f5d4b8f52286061b3d246e`.
  It reconstructs public revision
  `a6c8c839f10eace614b6fb36620369f8a17361166daf209876acd176d40ee2ea`
  in 17.77 seconds with 314,619 observations and 6,214,149 links in
  424,393,866 bytes. Both histories preserve the Charter byte prefix.
  The compact reader gave a first answer in 47 ms. The full page
  loaded in 1.94 seconds in Chromium. Browser results agreed with
  the checked ledger on 6,200 scopes, 72 policies and 3,161 input
  comparisons. Both saved views and a returned assessment replayed.
- Withholding Open on **0021** left 16 first-panel comparisons
  unresolved. Restoring it left 15. Adding a duplicate with no second
  reading left 16. The earlier answer remained unchanged. Incremental
  and full calculations agreed. On this projected selection, 201
  updates including the sensitivity query took 202 µs median and
  321 µs at the 95th percentile.
- [Scaling check](../../loops/pelican-swarm-benchmark/caucus-study/scale.py).
  Counting 4,052,400 visible direct contribution uses across 95,773
  prompt records took 275 ms including transfer on the warm index.
  An independent scan agreed. On 2,218,000 distinct same-story pairs,
  grouped and streamed comparisons agreed on all counts and first
  witnesses in 109 ms and 2.20 seconds respectively. Grouping the
  entire 91,773 × 4,000 product took 168 ms. These counts describe
  comparisons over the same observations.
- Changed-test runs passed 278, 978, 280, 281 and 232 checks in
  overlapping selections. The offline checks used the real receipts
  above and exercised the earlier Java record. No promotion or
  external publication was requested.

The small offline handoff took 94,941 bytes including the barrier
calculation. The complete de-identified handoff took 37,095,148 bytes.
Its SHA-256 was
`73b2e7452936ae4737557ca86dfb05e19c85efe87ec49769d4b85f6864eceaab`.
A clean extraction reproduced the page, ledger, discussion, policies,
answer and challenge offline. Original requests and writing remain
private.

## Should mediators get the readers’ reasons?

**Keep the reasons available for review.** I would leave automatic
disclosure undecided. Mediators recommended different drafts in 14
of 100 stories. Workers picked different submissions in 14 stories.
Only seven stories appeared in both groups.

```sh
study=loops/pelican-swarm-benchmark/charter-study
python3 "$study/quick.py"
python3 "$study/review.py" --out "$HOME/pelican-charter"
python3 "$study/review.py" --question "$study/question.json" --binary engine/target/release/itl
python3 "$study/challenge.py"
python3 "$study/check.py" --binary engine/target/release/itl
python3 "$study/scale.py" --binary engine/target/release/itl
```

Open **charter.html** and import
[question.json](../../loops/pelican-swarm-benchmark/charter-study/question.json).
On **0086**, use **Swap views**. The mediator saw the same six reports
in order. **Marks** included just the verdicts and **Notes** also
included the retained reasons. The first differing input is the first
incumbent report. The next two peers received only the memo from this
exchange. Neither saw the reports directly. Follow the advice to a
critic and defender who split on both paths. The mediator broke the
tie each time. Only Marks kept the submission with favorable majorities
on both readings. On **0131** the mediators gave the same recommendations
as on 0086 but each broke the tie against their own memo.

### What changed at the new vote?

The [plan](../../loops/pelican-swarm-benchmark/charter-study/plan.md)
reopens the second Vote decision in Accord immediately after the
three votes. All 100 crews retained their earlier worker ledger,
incumbent, proposal and fixed objection. The comparison keeps the other
900 manuscripts from the ten original writing rooms searchable.
We asked each mediator for advice and a question. Both
peers could challenge it. The mediator voted after seeing both replies.

| Prior vote | Only Marks reversed | Only Notes reversed | Both reversed | Neither reversed |
|---|---:|---:|---:|---:|
| Keep incumbent | 3 | 1 | 2 | 63 |
| Take rewrite | 5 | 5 | 5 | 16 |
| All crews | 8 | 6 | 7 | 79 |

Of 14 cases with opposite recommendations, seven crews made the same
decision. Seven others received the same recommendation and still
chose differently. Three of the 14 differences in submission involved
identical writing. On **0848** two repeated panels even disagreed on
those identical manuscripts. A new submission is a separate handoff
even when it has the same text.

The [other reviewer](../../loops/pelican-swarm-benchmark/charter-study/independent.json)
would start with Marks and open the reasons to peers when the mediator
changes sides to break a tie. Among 31 crews that had accepted the
proposal, peers split in 53 of 62 continuations. All 13 decisions
against a memo in this group were tie breakers. On **0718** both
mediators recommended taking the rewrite and then broke the tie to
reject it. Only the rejected rewrite drew two favorable majorities.
The trigger misses 0086. On **0901**, going against the Marks memo
preserved the only manuscript with two favorable majorities.

I would test repeated continuations with verdicts, full reasons and
equal-length placeholders. In a separate comparison, hold the memo
fixed and vary peer access. Keep distinct submissions, exact copies
and any new grants of access visible. Each observed path here ran
once. The treatment changes length too. Provider state, delivery,
independence and causal influence remain open.

### Which findings survived another reading?

Each of the six judgments on the two opening submissions received a
new blind reading from the same seat with the same initial request.
Fifteen incumbents and 13 proposals changed majority. On the first
200 new rewrites, majorities differed between panels on 33 submissions.
Twenty-five of those 33 were among the 128 rejected rewrites. A review
limited to finalists would have missed those 25. The two trios on each
new submission ran in the same shuffled batch. The comparison follows
their designated roles regardless of start order.

Of 100 crews, 37 chose a further round on both paths, nine on
Marks alone and 15 on Notes alone. Each extra round required both
workers to ask. The 98 additional author requests had a median
of 156 preceding contributions on each path. Among 298 total new
submissions, 68 copied the last text and 169 changed multiple spreads.
Twenty-five lacked a comparable pair of twelve-spread manuscripts.
Crews kept the incumbent over 184 proposals. The two panels returned
different majorities on 51 of the 298 new submissions. The ledger keeps
both trios of judgments and the separate vote about advancement.

| Favorable majority on the book advanced | Only Marks | Only Notes | Both | Neither |
|---|---:|---:|---:|---:|
| Reopened vote, original readings | 2 | 2 | 77 | 19 |
| Reopened vote, new readings | 1 | 2 | 82 | 15 |
| First rewrite round, first panel | 3 | 5 | 78 | 14 |
| First rewrite round, second panel | 1 | 3 | 82 | 14 |
| Final, first panel | 5 | 7 | 77 | 11 |
| Final, second panel | 3 | 3 | 81 | 13 |

On the final second panel **both paths have 84 YES majorities**.
They disagree about six stories. In 52 stories the branches selected
the same submission with the same readings. Nine more had separate
submissions with identical writing.
Compare the text number, the submission ID and the actual three
outside verdicts before counting two supporting outcomes.

At the limit both peers still wanted more debate on 37 Marks and
40 Notes paths. Raising just the cap to three requires new replies
in 49 crews. The [policy replay](../../loops/pelican-swarm-benchmark/charter_policy.py)
identifies the first unsupported call. Lowering it to one calls
for a replacement ballot in 61 crews. No missing worker vote or
supervisor answer is inferred. With both peers required for a veto,
either peer allowed to continue and a cap of three, the record
supports only 12 complete paths to senior review.

The blind worker ballots picked the Marks slot 39 times, Notes 32
and the prior winner 29. All three slots remained on the ballot
even for identical books. Supervisors questioned 89 authors, eight
mediators and three defenders. They recommended 59 manuscripts.
Four heads exchanged challenges and replies before the executive
recommended the original winning submission of **0740**. No book
was published. On **0086** both panels judged the objection resolved
on both final submissions. The ballot selected Notes. The supervisor said NO.

### How to find the first difference

Run `itl inference` on a journal with two attempts. The summary
locates a changed input in declared context followed by files. In
a fresh four-action session the output bytes matched. A context
reference appeared before the same final file producer. The installed
[Python adapter](../../engine/python/inference.md#where-is-the-first-changed-input)
matched the checkout. It returned the same first difference using
`--input-diff`. For aligned pairs it can stream counts and first
examples while the native index compares source IDs and labels.

In the [Pool history](../../loops/java-formal-verification/pool-status.md#did-each-handoff-actually-change)
the same query located a status report between two matching inputs
and a matching final input on **0-1-ask**. Six of eight added reports
coincided with a different recommendation. On **2-4-ask** an unchanged
repeat also changed the recommendation. Requiring the two controls to
agree on both finding and recommendation leaves **five** cases with
added status and a changed recommendation but the same finding.
**1-3-ask** illustrates the other direction. The reported finding
changed and the recommendation stayed open. Fourteen of 36 lookups
still lack decisions.

### What the evidence can establish

The [phrase check](../../loops/pelican-swarm-benchmark/charter.md#ask-another-question-in-python)
found 9,635 distinct three-word sequences across the crews, counting
each sequence once per story. These occurred in the six reports for
that story and were absent from the common ledger and verdicts. A memo matched
one or more on 19 Notes paths and eight Marks paths. A later worker
also matched a memo phrase in three and two stories respectively.
On **0086**, compare [lines 621 and 622](../../loops/pelican-swarm-benchmark/charter-study/charter.csv).
The Notes memo matched four. The Marks memo matched none.
On **0270**, phrase 33 matched a report, the Marks memo and several
later contributions even though that report's reason was withheld.
This is a check on wording. Meaning, earlier knowledge and influence
remain judgments.

On **0648** the last Notes proposal drew two favorable majorities.
The incumbent received two unfavorable majorities. The vote kept
the incumbent. A search for rejected drafts that scored higher
on both readings surfaces this story. Both were **text 5**. They
were separate submissions of identical writing. A change to the
submission would still change the handoff. In particular, review the
author's reason separately before claiming an editorial gain.

### Evidence and limits

- The [schedule](../../loops/pelican-swarm-benchmark/charter.py) and
  [plan](../../loops/pelican-swarm-benchmark/charter-study/plan.md)
  were fixed on parent `b24f951c9c04`. The scheduler digest
  `53fd79b6fe92ea248203ab2755dc9806c01cd0e54c9cd3591892b9558ba89b71`
  matches `930b48e643f4`. The engine and adapter are `17ba520506bd`.
  The viewer and question reader are `9ee6a53cd206`.
- The live run used a 20 CPU quota, no swap and **32 GiB** of memory
  allowance. Peak cgroup usage reached 12,368,936,960 bytes (11.52 GiB).
  Summed process RSS peaked at 32,094,822,400 bytes and counts shared
  pages more than once. The workload stayed below the memory limit.
  Elapsed time was 1,612.99 seconds, first result 4.24 seconds after
  dispatch and peak concurrency 176 calls.
- Of the inherited 1,000 seats, 475 Luna workers, 20 Terra and 20
  Hydrogen supervisors, four Sol heads and one Astra executive
  were active. Supervisors began questioning workers after 6,566
  usable worker responses. The questions had a median of 189 earlier
  contributions. A ruling used up to 212. Maximum request size
  was 99,396 bytes. Usage appeared on 6,920 attempts with reported
  totals of 74,491,400 input, 49,544,704 cached and 667,616 output
  tokens under client-specific accounting. Complete cost is unknown.
- **6,919 usable responses in 6,921 attempts.** On 0825 one Notes
  rereading timed out after 90 seconds. A blind ballot returned an
  invalid response. Both automatic retries succeeded. Inspect
  `anotesagaintwo1-824` and `chartervote-56`. A corrective suffix
  changed the final input for the retry. Input equality across repeat
  judgments refers to the initial request.
- The private lock
  `9343c3bd662179157b1d93cee9c2ee45d7834d9a6fe6915681243f1b7ff7f333`
  checked through 15 stages including the interrupted trial. Its
  92,085 attempts produced 465,249 observations and 5,767,186 links
  in 1,206,471,653 bytes. Revision
  `752b81fa5864c27653cebdf9017c2d94df312a5d18e172d13878e1085e58a070`
  took 63.26 seconds to check and export. Including reconstruction
  and the private page took 85.71 seconds before interpreter teardown.
- The [public table](../../loops/pelican-swarm-benchmark/charter-study/charter.csv)
  has 595,365 bytes and SHA-256
  `04a01fa451bdd29fbecb8623beb9cbcec50a5b6b936c0638f4a03c2ee12cb512`.
  It reconstructs revision
  `c2d7e2fa299acbbc320fc8f04ef1f296d2ca11d2fbf04952f5a8229dd3d2c5ca`,
  293,727 observations and 5,605,526 links. Reconstruction took
  16.46 seconds. The 143,554-byte quick archive needed 48 ms for a
  first answer. Both histories preserve their Accord byte prefixes.
  The public version checks consistency of the private comparisons.
  It cannot independently prove the equality of withheld writing.
- The [checks](../../loops/pelican-swarm-benchmark/charter-study/check.py)
  withheld a Notes outcome for **0021**, restored it and then appended
  a duplicate. The unresolved count moved from one to zero to one.
  Fresh and incremental answers agreed and the earlier answer stayed
  unchanged. Across 201 projected appends and sensitivity queries,
  median latency was 133 µs and p95 was 235 µs.
- The native first query including indexing took 4.56 seconds.
  It checked 14,376 routes, including the effects of excluding
  dispatch controls. All 100 pairs of mediator requests differed
  on six field labels. Each pair of initial peer challenges differed
  on the single forwarded memo. A million queries repeating 400 recorded
  pairs took 0.56 seconds. Across the 100 stories, 48,576 earlier
  prompts and 6,874 new ones yielded **3,359,754 distinct within-story
  pairs**. [Streaming](../../loops/pelican-swarm-benchmark/charter-study/scale.py)
  took 6.38 seconds. Grouped comparisons took 116 ms with the same
  counts and witnesses. Over all earlier and new prompt records the
  sparse comparison counted 587,104,826 pairs in 207 ms. Exactly
  3,924 matched on direct source and label order. The comparison used
  recorded inputs. No new model calls were made to obtain them.
- [The study](../../loops/pelican-swarm-benchmark/charter.md) is in
  `8515674c0049`. A clean recipient reproduced the 384,789,431-byte
  public history, 72 replay settings, both assessments, the saved
  question answer, independent challenge and offline page. The
  33,883,026-byte archive has SHA-256
  `4f0e63156d748258519c0b6b90c6dc8b05ec4754ddadea835fcc15c14ce2ffd6`.
  Chromium opened the 163,439,484-byte page in 1.64 seconds.
  It covered 84,844 visible turns. All 5,338 scopes, 72 replay
  settings and 1,907 aligned worker differences matched the reader.
  On the supplied question the native comparison found a shared
  prefix of 139 and six changed labels starting at position 140.
  The second agent's 1,400 preliminary observations matched the final
  table. The reader also checked a browser-exported assessment.
- The release build succeeded offline. The selected checks passed
  267, 943, 269 and 232 tests with overlap.
  The earlier trials remain closed. The Haiku trial stopped at a
  provider limit. A new mixed comparison needs independent evidence
  of renewed capacity through sustained waves. The earlier live Java
  trial first failed on malformed Luna output at 0-5-ask and also had
  timeouts. A fresh trial needs evidence that bounded choices reliably
  arrive within 45 seconds under the intended load.

## Should a crew be able to reject a rewrite?

**Give workers a way to defend keeping a draft. Show a rejected
proposal and the original grades alongside any later rereading.**
I would keep that option experimental. The first comparison favored
the veto. Later panels disagreed, sometimes on identical writing.

```sh
study=loops/pelican-swarm-benchmark/accord-study
python3 "$study/quick.py" 88
python3 "$study/choices.py"
python3 "$study/review.py" --out "$HOME/pelican-accord"
python3 "$study/challenge.py"
python3 "$study/check.py" --binary engine/target/release/itl
python3 "$study/scale.py" --copies 5000
```

Open **accord.html** and follow [the guide](../../loops/pelican-swarm-benchmark/accord.md).
Begin with **0088**. Both paths advanced the same first proposal. In
**Who argued for each draft?**, select a critic's request for more
debate. The same seat voted DONE under Adopt and MORE under Vote.
The initial inputs matched. Neither path exercised a veto. On the
second proposals, zero out of three outside readers said YES under
Adopt and two under Vote. The defender voted DONE both times but supplied different reasons. Story **0157** went the other way. The
direction of the difference alone cannot establish what the veto did.

### Which book reached the next worker?

The [plan](../../loops/pelican-swarm-benchmark/accord-study/plan.md)
started from all 100 first Choice proposals in Petition. Ten original
writing rooms had drafted 100 whole manuscripts each. Keep all 1,000
stories searchable, including the 900 outside this comparison. Each
crew inherited its worker discussion, earlier requests and any granted
readings up to the first rewrite. A defender argued for the incumbent.
A critic argued for the rewrite. They answered each other's challenges
and voted separately. A worker mediator read both votes and cast a
third. Branch only after that dispute.

**Adopt** took the proposal regardless. **Vote** let at least two
explicit KEEP votes retain the incumbent. Both paths then challenged
the result, bargained over scenes and an ending, and proposed and
debated a second complete rewrite. A third round required two MORE
votes. One outside panel of three Luna seats per crew judged the
unchanged manuscript and every proposal against the same objection.
Use each advanced submission's original readings. Keeping a book
carried its grades forward. A new submission received new readings
even on an exact copy. A final repeat asked each seat again on both
endpoints. No new grade went into any negotiation or senior decision.

Of the **75 first vetoes**, 35 kept the only book with a favorable
majority and four discarded it. On the other 25 stories the first
follow-up poll had identical initial inputs on both paths. Across
50 pairs, 11 critics and six defenders changed their MORE or DONE vote.
These same-input controls expose variation even when no text changed.
They come from crews that chose the proposal, a selected group.

| Among all 100 crews | YES only on Vote | YES only on Adopt | Both YES | Both NO | Unresolved |
|---|---:|---:|---:|---:|---:|
| First advancement | 35 | 4 | 44 | 17 | 0 |
| Second advancement | 21 | 10 | 59 | 10 | 0 |
| Final advancement, original readings | 21 | 6 | 61 | 12 | 0 |
| Same finalists, fresh readings | 20 | 9 | 59 | 12 | 0 |

The [investigator](../../loops/pelican-swarm-benchmark/accord-study/investigator.json)
would keep the option and show original and later readings side by
side. In **0472** the incumbent drew three YES votes and neither second
proposal won a majority. In **0736** two vetoes kept a unanimously
rejected incumbent over unanimously favored proposals. Then all three
seats switched to YES on the incumbent. Nothing in its initial grading
request changed. None needed a retry. Delivery, provider state and the
reason for those reversals remain unknown.

### What can the second veto explain?

The [challenge](../../loops/pelican-swarm-benchmark/accord-study/challenge.py)
compares three books per crew using their recorded readings. Of 100
second proposals on Adopt, 69 had a favorable majority. Vote already
had 76 **before** applying its second veto. Of the 69 second vetoes,
12 kept the sole favorable majority and eight lost it. That accounts
for four more, giving 80 in all. The seven between proposals could
reflect the first decision, variation between continuations or other
unobserved differences. No new answers have been assigned to workers.

There were 45 third rounds under Adopt and 42 under Vote, with 25 crews
extending both. Both workers still wanted another debate on 34 Adopt
and 33 Vote paths at the limit. Vote advanced the original submission
in 64 crews. In 15 Adopt and 11 Vote endpoints, fresh readings changed
the majority. On **0680**, **0736** and **0822** a whole trio switched
sides. A stable net direction hides individual reversals.

**Blind preference differed from resolving an objection.** The worker
ballots chose the Adopt slot 48 times, Vote 30 and the starting slot
22. Slots can contain duplicate manuscripts. Supervisors questioned
92 authors, five mediators and three defenders. They recommended 60
of the 100 submissions. Four heads exchanged objections and replies
before the executive chose the starting Treaty manuscript on **0172** as
advice. Nothing was published.

The [independent reviewer](../../loops/pelican-swarm-benchmark/accord-study/independent.json)
proposes reopening both books on a veto. Among 69 second vetoes,
Vote alone earned a majority YES in 18 and Adopt alone in eight.
Compare the actual rejected proposal instead of the other path.
On **0778** both advancing texts scored NO and the rejected proposal
scored YES. On **0901** a veto preserved a unanimous YES through a
second panel. On **0849** three YES votes fell to one. Of 69 vetoes,
13 involved identical manuscripts. Three of those would look like
a gain or loss on original grades alone.

I would test the choice by freezing each first vote and randomizing
whether to honor it across repeated continuations. The other reviewer
would ask a fresh crew to compare the books without seeing that vote.
Reserve a separate blind repeat for rejected proposals as well as
finalists before making either process the default.

[Change both votes](../../loops/pelican-swarm-benchmark/accord-study/choices.py)
to test another assumption. Count each seat only once per distinct
text per story through round two. Allow either answer on conflicting
readings. Identical text on two paths gets the same verdict. The net
advantage under the recorded rules then ranges from **8 to 13**.
Require both critic and defender to agree on KEEP in the first round
and 15 second debates would need fresh calls. With an ordinary majority
in round two and either outcome allowed on those missing debates, the
range becomes **−5 to +15**. These are bounds under a rule. No probability
or new worker response is implied.

Try `review.py --keep both --rule either --cap 4 --story 88` for a
different question. Across 100 stories this combination retains 14
complete paths to senior review. The other 86 require new worker
decisions. The [replay](../../loops/pelican-swarm-benchmark/accord_policy.py)
names the first missing calls on each path. Both independent replies
stay open if a different submission would advance.

### How to spot a reversal

On **0088**, compare [accord.csv](../../loops/pelican-swarm-benchmark/accord-study/accord.csv)
lines 1111 and 1113 for the critic and lines 1112 and 1114 for the
defender. Even the two DONE replies from the defender had different
retained reasons. Of 1,982 pairs of aligned tasks, 407 lacked a
counterpart because one path stopped. Of 1,575 with both contributions,
50 had matching prepared inputs. In all 50, the reasons differed even
when the votes agreed. The independent check on **0736** compares
the initial readings at lines 231–233 with 6056–6058. The private
check established equal initial grading inputs. None of these claims
relies on inferring input equality from a matching byte count.

[Pattern sensitivity](../../engine/python/inference.md#would-another-measurement-reverse-the-comparison)
keeps ordered values across several measures. An agreement count
alone would group opposing recommendations together. The same public
query on Commons Pool saw two recommendations change from open on
identical repeats to established on **3-2-ask** and unknown on
**0-2-ask** with the status representation. Both had three NO
findings. Fourteen of 36 cases still lacked decisions. I checked
the installed reader on a fresh four-action journal. It distinguished
a handoff through a memo from an additional declared context route
with identical output bytes. Provider inputs remained unknown.

### Evidence and limits

- The [schedule](../../loops/pelican-swarm-benchmark/accord.py) and plan
  were fixed before launch against `02f370c2d658`. The recorded source
  SHA-256 `99de219f8036606d312ebb205492b85a5bebcda61378bc6d21106335d768dbaf`
  matches `33f9f4a426d2`. The adapter is `cae92c68b40a` and the
  private reader and viewer are `df6a4555377e`.
- The live trial ran 1,564.18 seconds with 176 simultaneous calls at peak,
  a 20 CPU quota, no swap and a 32 GiB limit. The cgroup peaked at
  11,070,676,992 bytes. Summing resident processes gave 31,604,527,104
  bytes including shared pages. The run did not saturate 32 GiB.
  The first reply arrived 4.52 seconds from first dispatch. The first
  supervisor call started after 6,218 worker calls. The longest input
  was 100,708 bytes. The largest handoff used 195 contributions.
- All 6,571 attempts returned usable replies. The 520 active seats
  comprised 475 Luna workers, 20 Terra and 20 Hydrogen supervisors,
  four Sol heads and one Astra executive from the 1,000-seat roster.
  Across the 287 new submissions, 63 copied the previous text exactly,
  166 changed multiple spreads and 27 lacked a comparable twelve-spread
  pair. Keep these distinct from the 100 shared first proposals.
  Reported token fields totaled 67,356,226 input excluding cache,
  46,983,808 cached and 646,211 output. Accounting is client-specific
  and a complete price is unavailable.
- The private lock `344d4036033de8a04ca94eaf59a6e2c3d58730a40219a3b7b71521cde5f5be81`
  checked through 14 stages, including the earlier interrupted trial.
  The attempt history has 85,164 attempts, 430,529 observations,
  4,795,381 links and 1,015,886,133 bytes. Revision
  `41c91fc039b4e29b586ebf12a21c71be68c4fac594ec57f00b3aa66fcad00a35`
  retains Petition as an exact byte prefix. The check and export took
  68.31 seconds. Including public reconstruction and the private page
  took 86.90 seconds before interpreter teardown.
- The 534,700-byte public table SHA-256 is
  `89805aa6340f546d5ab132bb9b5b5f089adf9a4ff6e0cf79166e80cebddd7ea4`.
  The portable history revision
  `0f32feb9170786c4b6754411fdff85a49160bed1f94fdf62ad41ab6402549594`
  covers 261,104 observations and 4,593,304 links. Public reconstruction
  took 14.56 seconds. The same seat on the same manuscript returned
  conflicting votes in 248 of 1,338 unordered pairs. Pairs overlap.
- Withholding one outcome on **0021**, restoring it and introducing a
  duplicate gave one, zero and one unresolved comparison respectively.
  Fresh and incremental answers matched and the earlier answer stayed
  available. Across 201 projected appends and sensitivity queries the
  median was 163 µs and p95 was 246 µs. A **synthetic** million rows
  from 5,000 copies in 20 separate shards took 22.56 seconds with
  a peak of 77,744 KiB. These are repeated measurements of capacity.
- The native index took 3.81 seconds through the first comparison.
  It checked 7,270 routes including dispatch exclusions and classified
  514,397,593 old × new direct input pairs in 178 ms after indexing.
  An independent count matched the 3,387 equal dependency lists.
  This measures ordered references, distinct from private byte equality.
- The public reader, table and assessments are in `d6ee44333136`.
  The history retained the previous public revision as an exact byte
  prefix and took 319,681,815 bytes. The 122,909-byte quick archive
  opens any story with Python. The first answer took 46 ms here.
  The 134,978,193-byte public page opened locally in Chromium in 1.34 s.
  Browser and independent counts matched across 4,060 filter combinations
  and 72 replay settings. The exported draft was accepted by the Python
  reader. One story changed majority on both paths, so 26 changes
  correspond to 25 stories. The clean recipient reproduced the page,
  inventory, policy report, discussion, both assessments and the Java
  challenge from the 28,745,171-byte public archive, SHA-256
  `57484471c89a0506ddcf49855ec8343bd6c8bbe87146821efe18d796248b6a8c`.
- The selected runs passed 269, 783, 267 and 53 checks respectively.
  These runs overlap. The first test process received a termination
  signal. The selected checks completed in a separate process group.
  The release binaries built offline. No promotion was requested.
- The earlier Haiku provider limit and incomplete Java decisions stay
  open. No retry of either trial. A new mixed trial needs independent
  evidence of sustained Claude capacity. A fresh Java trial needs
  evidence of reliable bounded choices within its 45-second limit at
  the intended load. The results here concern the available seats.

## Should workers open earlier reviews before another rewrite?

**Give workers access to the evidence and show when a verdict changed on
unchanged text. Test letting a crew defend keeping a manuscript.** A vote
to keep arguing, a preference between stories and a judgment on one
objection often disagreed.

```sh
study=loops/pelican-swarm-benchmark/petition-study
python3 "$study/quick.py" 680
python3 "$study/review.py" --out "$HOME/pelican-petition"
python3 "$study/challenge.py"
python3 "$study/check.py" --binary engine/target/release/itl
python3 "$study/scale.py" --copies 834
```

Open **petition.html**. In story **0680**, expand **Compare blind votes
on every version**. Three readers unanimously rejected text 3 at first
and unanimously accepted it the next time. Compare [the table](../../loops/pelican-swarm-benchmark/petition-study/petition.csv)
lines 2228–2230 with 4228–4230 and the submissions at 1528 and 3528.
The same three Luna seats got identical initial grading bytes with the
same objection. No retry intervened. Both workers withdrew after the
second submission. Neither saw the new grades. The preference ballot
picked this version. The supervisor advised against it. The evidence
rules out a manuscript change as the explanation for the new votes.
Delivery, provider state and the reasons for the reversals remain open.

See [the guide](../../loops/pelican-swarm-benchmark/petition.md)
to exchange a question, return a competing assessment or replay a policy.

### The choice before the debate

The [plan](../../loops/pelican-swarm-benchmark/petition-study/plan.md)
resumed 100 crews from ten rooms of 100 original drafts. They took
their last unaided Treaty manuscript and worker discussion before the
ballot. In 90 crews a worker still wanted more debate. A critic and
defender petitioned separately for two earlier blind readings of that
exact manuscript. The author read their arguments and decided.
The author said OPEN in 97 crews. Letting the two petitioners decide
by unanimity would also open 97, **changing six crews**.

Sealed kept both earlier readings out. Choice supplied both verdicts
and reasons on OPEN. The other three pairs began with identical inputs.
On **0778** the two sides targeted and protected spread seven,
changed all twelve spreads and received opposite first-round majority
judgments. Both second edits received a majority NO. Three cases cannot
establish how often a fresh start would change the outcome.

The interleaved branches negotiated competing endings, mediated demands,
rewrote whole books and tested their bargains. Both workers had to
vote MORE after round two to open a third. Three outside seats read each
submission and the starting text in separate calls with no author
explanation. All 1,743 new grades stayed outside the negotiations and
senior review. These are judgments from one model family.

| Among 97 OPEN crews | YES only with readings | YES only sealed | Both YES | Both NO | Unresolved |
|---|---:|---:|---:|---:|---:|
| First edit, majority | 15 | 20 | 33 | 29 | 0 |
| Second edit, majority | 17 | 22 | 24 | 34 | 0 |
| Second edit, require unanimity | 8 | 10 | 13 | 18 | 48 |
| Last edit, majority | 16 | 23 | 25 | 33 | 0 |

The [investigator](../../loops/pelican-swarm-benchmark/petition-study/investigator.json)
compared the second edits before optional stopping. **0530** received
three YES votes only on Choice. **0472** went the other way. Taking
only the third reader reverses the aggregate direction, 21 versus 17.
The [challenge](../../loops/pelican-swarm-benchmark/petition-study/challenge.py)
asks what happens if every seat gets one consistent vote on each
distinct text per story. Through round two, 44 repeated combinations
of seat and text split and 139 stayed consistent. Allow either answer
for a divided seat. The resulting net advantage for Sealed is **one
to ten** on the 97 stories. This is a range under that rule, without
probabilities. For the 18 with divided earlier readings the same rule
permits a tie or one extra positive majority for Choice.

The [second reviewer](../../loops/pelican-swarm-benchmark/petition-study/independent.json)
asked why require two rewrites at all. Of 61 OPEN crews starting with
two earlier YES votes and a fresh YES majority, 16 lost that majority
on both second edits. In **0033** three YES votes became six NOs.
The ballot restored the starting text and the supervisor agreed.
Selecting positive starts can exaggerate apparent losses on a repeat.
In **0111** all three seats reversed on identical Sealed drafts. Test
a jointly defended option to keep the current book after debate, crossed
with granting the requests. Add a second sealed control and reserve
another panel for repeats.

Of 481 complete submissions, 89 copied the previous text exactly,
344 changed words on multiple spreads and 333 on at least three.
In 32 comparisons one or both texts lacked twelve nonempty spreads.
Critic and defender targeted the same spread 312 times. Across all
crews, 37 Sealed and 44 Choice paths opened round three. Of these
81, both workers still asked for more at the limit on 57 paths.
A fourth round under that rule would reopen 41 crews. Stopping at
two would require 54 new ballots. The [replay](../../loops/pelican-swarm-benchmark/petition_policy.py)
reports the first missing action on each branch.

The blind ballots advanced 49 starting texts, 26 Sealed and 25 Choice
endpoints. Supervisors questioned 98 authors, one defender and one
mediator, then recommended 54 of 100. Department heads challenged
one another's selections. Executive advice picked the unchanged
**0172**. There was no publication or automatic policy change.

### How the same question transfers

The [repeat query](../../engine/python/inference.md#did-the-same-input-get-different-answers)
keeps caller-defined keys and counts pairs from value frequencies.
It preserves missing measurements, unknown keys, exclusions and the
first conflicting observations. Grouping by story and exact text
across all rounds gave 488 groups. Of these, 155 had conflicting
votes. Add the reader and 52 of 222 repeated combinations had a
conflict, with 1,242 combinations observed once. Reviewers can
compare the two questions on the same pinned ledger.

On the Java Pool history, grouping by model and prepared request
revealed one changed recommendation in 50 pairs of observed decisions.
Both `2-4-selected` and `2-4-repeat` reported the primary violation,
but one recommended refutation and one left it open. On diagnostic-26,
`0-3-status`, `0-3-selected` and `0-3-repeat` all left it open. Only
the repeat reported seeing the violation. The matched query still
shows 14 unresolved panels. In a separate four-invocation local
journal, `itl inference` found a direct context route added alongside
a shared file producer. Output bytes matched. Provider requests and
sampling were unobserved. The Python reader exported by the built
CLI reproduced both Pool comparisons.

### Evidence and limits

* The run took 1,368.21 seconds. First reply in 3.96 s. Of 5,864
  attempts, 5,863 completed their turn. The malformed ballot at
  `worker-308-petitionvote-24-1` recovered on the first retry.
  No timeouts. The 1,000-seat inherited roster had 520 active seats,
  475 Luna, 20 Terra, 20 Hydrogen, four Sol and one Astra.
  These are roles across fresh calls with explicit ledger inputs.
  Peak concurrency 176. Largest initial or retry request 87,615
  bytes, most references 176. The 32 GiB scope with swap disabled
  and 20 CPU equivalents reached a sampled cgroup peak of **10.04
  GiB**. The host was well below memory saturation. Summed process
  RSS includes shared pages several times.
* Studio lock
  `96a7fc17bd36c3f0d70ed51838ddd328f77de2182ce1081a92563845a738d989`.
  Verification of the 13 private stages and ledger export took
  49.45 s, 66.22 s through the private page. Across the chain,
  78,593 attempts, 397,483 observations and 3,967,783 links in
  849,760,739 bytes. Private revision
  `c8368e306a5036894c2386e2212d24cb9d32082989c617a1f9b9382bdb393495`.
  The public table has 461,463 bytes, SHA-256
  `84a0ae7eebf43a90b2ddd2dad0176aaa4a070ba32737fa1b91abf7f0ec93f245`.
  Its reader took 11.77 s to reconstruct 234,983 observations with
  3,766,776 links in 267,433,296 bytes. Public revision
  `ce293af967556b1849715de698e9f23dfb97ed804bc732ec3fe8242037d4d54a`.
  Both ledgers retained the byte-identical Treaty prefix.
* The [checks](../../loops/pelican-swarm-benchmark/petition-study/check.py)
  verified 7,010 paths with and without dispatch edges. Withholding
  one grade reduced conflicting pairs from 548 to 547. Restoration
  reproduced the full counts. A late gap added three unresolved
  pairs. The original answer stayed fixed. Median append and summary
  took 14.5 µs, p95 45.27 µs. The [scale fixture](../../loops/pelican-swarm-benchmark/petition-study/scale.py)
  used 834 synthetic copies of 1,200 readings, counting 1,652,140,656
  pairs over 1,000,800 rows in 10.60 s with 360,340 KiB peak RSS.
* Native index and first comparison 3.15 s. The index scanned
  5,782,800 cross-branch pairs in 11 ms. It compared all 72,420
  earlier prompt records to 5,863 new ones in 128 ms after indexing,
  424,598,460 pairs with 600 exact ordered input matches. Such
  matches describe dependencies and evidence labels. They alone
  cannot establish byte equality. On the same direct inputs from
  Treaty the previous and revised executables reproduced all counts
  and witnesses on 389,738,075 pairs. Median scan time after indexing
  fell from 2.953 s to 0.090 s over three runs each. Lists sharing
  endpoints can still require a full pair scan.
* The minimal reader opened 0680 in 39 ms. Chromium loaded the
  71,354-turn page in 1.17 s. Verified 141 citations, 60 policies,
  5,607 filter selections against the ledger and a saved assessment.
  A clean offline extraction reproduced the page, ledger, policies,
  assessments, analysis and Java challenge. The review archive has
  24,252,260 bytes, SHA-256
  `f65237ae9eec0db7875c3a9cadff1e9d7f30825872a0fe8b29662397543e3576`.
  The three-file ZIP has 110,602 bytes, SHA-256
  `51f0a6b5b78b97022f46c6c3aa3485a21b2393d26bc35c6052b83e00393e4436`.
* Local develop tracked `1559dffe`. Tested schedule
  `bee2f0a076d6867c5eca2becae50b1c332408417`,
  engine `6ef93b16a482012f8877869045dd22508d87efe2`,
  replay `5cf9e55f4cf2d36bd22cea2f45e0af512e8dd0fc`,
  private reader fix `18b0b00d35309bc434d2770cb12819a63e8c58af`
  and portable study `9fc1b61c3ff4124ec5981361ce64679865437fea`.
  The offline release build and cost lint passed. Overlapping selected
  runs passed `0e1ea4ecaa2143c99105f566ce7bedd0` (276 checks),
  `1bc707cbc92042f58a677f0982bcaa1e` (930),
  `a5fa50446e844160a25a170aa1cc3915` (267),
  `ce586d20ac0e4675a05fca81d2210aa6` (4) and
  `66a073199fc0451797042310d8e3e494` (53).
* Two earlier trials remain closed. The Claude provider limit at
  `worker-877-h11-518-1` needs evidence of renewed capacity for
  sustained mixed waves. The malformed Luna response at Java Pool
  lookup `0-5-ask` needs independent evidence of reliable choices
  under load within its 45-second window. This run allowed 90 seconds.

## Should an earlier reader’s verdict enter the debate?

**Keep the earlier reading available for a worker to challenge. Test
optional access before making it a default.** The clearest difference
was in how often the two workers agreed on continuing. The evidence
for a general improvement in the writing is much weaker.

```sh
study=loops/pelican-swarm-benchmark/treaty-study
python3 "$study/quick.py" 697
python3 "$study/review.py" --out "$HOME/pelican-treaty"
python3 "$study/challenge.py"
python3 "$study/check.py" --binary engine/target/release/itl
```

Open **treaty.html** locally. Use [the guide](../../loops/pelican-swarm-benchmark/treaty.md)
to trace the verdict, exchange a question or reproduce two assessments.

### A grade became a worker input

On **0697** the earlier outside reader and both fresh readings of
the starting text said NO. The [plan](../../loops/pelican-swarm-benchmark/treaty-study/plan.md)
gave only one branch the earlier verdict and reason. The original
objection stayed fixed. After two rewrites, both readings of the
Shared edit said YES. Both workers withdrew. Without the advice
both readings said NO and both workers demanded another round.
A rule requiring two MORE votes still reopens only the latter path.
On **0279** the starting verdict held at YES on both new readings.
At round two only the Shared rewrite received two NOs. On **0160**
all three texts were identical and the Shared readings disagreed.

These were the same 100 crews selected from ten rooms of 100 original
manuscripts. Each resumed before the Exchange final ballot with the
recorded worker discussion and two assigned votes. The two branches
ran interleaved. Workers proposed conditions for withdrawing a demand,
defended a competing sequence, cross-examined one another and negotiated
terms with a peer mediator before each complete rewrite. The two votes
afterward were independent requests. Every new reading stayed out of
the debate. The panel saw the two negotiations after a blind preference
ballot. Model readers cannot establish a child's response.

| Second-round comparison | Only with advice | Only without | Both YES | Both NO | Unresolved |
|---|---:|---:|---:|---:|---:|
| First scheduled reading | 12 | 10 | 68 | 10 | 0 |
| Repeat | 20 | 11 | 64 | 5 | 0 |
| Both readings must agree | 7 | 2 | 52 | 2 | 37 |

All 100 baseline checks used the same reader and initial prepared
bytes as the earlier reading. On the unchanged text **22** pairs of
fresh judgments split. Of 26 earlier NOs only seven received two new
NOs. The [investigator](../../loops/pelican-swarm-benchmark/treaty-study/investigator.json)
focused on those seven. Three gave two positive readings on Shared
alone, one on both and three had a split pair.

The [independent reviewer](../../loops/pelican-swarm-benchmark/treaty-study/independent.json)
asked what happens if an identical text must receive the same label
within a story. When fresh readings conflict, allow either label.
For the seven confirmed NOs the net advantage for Shared is between
two and five YES labels using the starting text and second edits.
Include first-round readings of those same texts and the range
becomes **zero to five**. On 0697 the Shared rewrite repeated its first
text exactly. It had already received YES and NO. The Plain rewrite
on **0347** also repeated a disputed text. Across all 100 cases the
wider range is −21 to +33. These are bounds under the proposed rule.
They assign no probabilities. On **0398** all three Shared edits
received two YES readings and all three Plain edits two NOs.
The blind vote picked Shared. The supervisor advised against it.

Both workers requested more debate in **83** Plain branches and **62**
Shared branches. But either could keep the discussion open. That rule
sent **92** and **86** into round three. Requiring both votes would
remove 33 debates and require 29 fresh ballots.
The [replay](../../loops/pelican-swarm-benchmark/treaty_policy.py)
preserves the first unsupported action in each case. Changing the
limit or the compulsory rounds can also require a new argument.

At the three-round limit at least one worker still wanted more
on 90 of 92 Plain paths and 77 of 86 Shared paths. Raising the
limit to four under the original rule would require new debate in
97 crews. Comparing the **last** edits changed the first-reading
contrast to 17 versus 10. Repeats went 12 versus 13. The endpoints
cost different numbers of rounds in 20 stories.

Of 578 manuscript submissions, 212 copied the preceding text exactly.
252 changed words on multiple spreads. In 23 comparisons at least
one version lacked twelve nonempty spreads. The critic targeted the
same spread the defender protected 407 times. Of 1,870 distinct
three-word sequences counted within stories in the earlier reasons
and absent from the opening contributions, some recurred in worker
replies in 43 Shared stories and 29 Plain stories. Six Shared
manuscripts across three stories had such a match. No Plain manuscript
did. On **0530**, sequences 6 and 18 occur in both second-round votes,
the next argument, reply, terms and complete book. The blind ballot
picked Plain. The same words can arrive by several paths. A match
does not identify the source of an idea.

Blind ballots picked 36 Shared, 36 Plain and 28 starting slots.
Seven selections lost a literal pass and two gained one. Supervisors
questioned 86 authors, ten defenders and four mediators. They
recommended 59 books. After cross-examination among four department
heads, executive advice favored **0989** from Plain. To test optional
access, randomize the availability of the full assessment or just its
reason against an unchanged control. Have different readers evaluate
distinct texts in shuffled order. Leave the decision with the operator.

### What can be independently checked

* The [native index](../../engine/python/inference.md#what-changed-across-two-sets-of-requests)
  groups direct changes across two lists. A fresh four-command session
  produced two identical output files. Only the latter command declared
  the earlier source separately. The reader identified a single insertion
  and aligned it at position zero. A separate randomized calculation
  matched all counts and first examples for 493,500 pairs at six revisions.
  The [common reader](../../engine/python/inference.md#which-cases-accounted-for-the-change)
  groups outcomes **after** matching, retaining conflicting fields and
  unresolved cases. In [Commons Pool](../../loops/java-formal-verification/pool-status.md)
  all six altered recommendations were in the domain view, one already
  changed on repeat, and seven cases per view were unresolved. Two
  groups kept the same recommendation across conflicting findings.
  Allow either outcome for missing lookups on diagnostic-54 and the net
  change in refutation recommendations ranges from −8 to +2.
* In 1,370.55 s, 5,856 calls yielded 5,855 completed turns. The first
  reply came after 4.21 s. A malformed response on
  `worker-460-treatyvote-77-1` recovered with one corrective retry.
  No timeouts. Peak concurrency 176. The 32 GiB scope had swap off,
  a 20-core CPU limit and a sampled cgroup peak of 9.69 GiB. The run
  stayed well below saturation. Summed process RSS counted shared
  pages repeatedly. The largest prepared input had 73,209 bytes.
  One request had 139 references. The inherited 1,000 seats included
  520 active in this continuation, 475 Luna workers, 20 Terra and
  20 Hydrogen supervisors, four Sol heads and one Astra executive.
  Token counts follow the client conventions in the adapter.
  The studio lock is
  `4c8b657c63f665e7d9590d11110b1f2cf1138e6eb42a01e5cae9f1de0465645c`.
* [Treaty table](../../loops/pelican-swarm-benchmark/treaty-study/treaty.csv)
  475,259 bytes, SHA-256
  `e130ab8d3faabd113d329234a91c9e6578d0c00ce30536bc905d2d6403074818`.
  Verification and export of the twelve private stages took 40.05 s,
  55.32 s through generating the private page. The private ledger had
  72,729 attempts, 367,684 observations and 3,286,870 links in
  712,811,320 bytes, SHA-256
  `77d407bcad1dcbd8e1f74364ae5b5634ba9f05e732deab488aeb72d7872f5ad3`.
  Reconstructing the public ledger took 9.76 s. It has 214,569
  observations and 3,091,582 links in 224,956,505 bytes, SHA-256
  `94194157ad1cb093bdc92965f6b3d63f1bc19d22a6e79be8c2f6e6650a42aa13`.
  Both retained their byte-identical Exchange prefixes. Public readers
  rely on the private check for equality of text, wording and request
  bytes. Provider assembly, caches and delivery remain uncontrolled.
* The [scale check](../../loops/pelican-swarm-benchmark/treaty-study/check.py)
  measured 2.65 s including the native index for the first request
  comparison. It verified 4,068 paths with and without dispatch and
  6,764,472 pairs across branches in 79 ms for the pair scan. Exactly
  100 had a single insertion, all opening challenges. After indexing,
  comparing 66,565 earlier to 5,855 new prepared inputs took 2.902 s
  for **389,738,075 pairs**. A second calculation confirmed 200 exact
  matches on ordered dependency IDs and labels. The scan counts links,
  independent of text equality. Appending one reading and updating a
  grouped answer cost 72.4 µs median and 121.53 µs p95. Withholding
  the Shared result for 0029 left 38 unresolved cases. Restoring it
  gave 37. A late duplicate returned the count to 38. Incremental
  and full answers agreed and the held snapshot remained unchanged.
* The minimal reader opened 0697 in 45 ms. Chromium loaded the
  65,491-turn offline page in 973 ms. Checks covered 156 citations,
  narrow layouts, question import and export, all 30 stopping
  policies and 2,686 selections. The corresponding ledger queries
  agreed. A saved draft reproduced the investigator's selection.
  A clean extraction reproduced the ledger, HTML, policies, discussion,
  counts and Java challenge. The review archive was 20,389,200 bytes,
  SHA-256 `3444f4326136d7b81b9410ae31193003997766686d49566c1864b722589c317c`.
  The three-file reader was 116,746 bytes zipped, SHA-256
  `cfa43792bace3ff5c33e20f5c5e3f9679517428d209924fd40292d29f66514b4`.
* Local develop tracked `1559dffe`. Tested schedule
  `a4a2333c533ebb1472e2e2c883de93606d99ce81`,
  engine `37d6ea6313d215ae9730d26e9c2f07d51928e3fa`,
  replay `5fca72acc285cbcdcb0307904cf4092829afbe30` and
  portable study `110004a5031d73ba9f02a5132eab04eddbc932cb`. The offline release build passed.
  Overlapping selected runs passed
  `ae7af44887f841dfb9c8973d75fd1aea` (274 checks),
  `22d60ab2161a4dfaaeb470f81036e4fb` (922),
  `397734148bd64725ba81838d381b1386` (268) and
  `f2bf549c11a64f5f992fc6c5bdfdd022` (54). Cost lint passed.
* Earlier blockers remain. No new attempts on the interrupted mixed
  roster or the incomplete Java comparison. The Claude provider
  limit at `worker-877-h11-518-1` needs renewed capacity for sustained
  mixed waves. The malformed Luna JSON at Pool lookup `0-5-ask` needs
  independent evidence of reliable choices inside that trial's
  45-second window under load. This experiment used 90-second calls.
  No publication or automatic policy change followed.

## Would the same worker vote differently?

**Keep the debate, the rule for dispatch and the outside reader's test
separately reviewable.** A crew can select the version a reader wants
to hear again even when another version better answers a named
objection. A change of vote may have no effect on dispatch, or it
may determine whether a proposed solution ever gets written.

```sh
study=loops/pelican-swarm-benchmark/exchange-study
python3 "$study/quick.py" 472
python3 "$study/review.py" --story 472 --out "$HOME/pelican-exchange"
python3 "$study/challenge.py"
python3 "$study/check.py" --binary engine/target/release/itl --scale
```

Open **exchange.html**, round two. Follow the starred votes to the
next challenge. Swap the two orders in Replay. See the
[guide](../../loops/pelican-swarm-benchmark/exchange.md) to inspect
the withheld alternatives or ask another reader about the same turn.

### A vote that changed what was written

On **0472 Open**, the critic wanted to change spread eleven and the
defender wanted to protect it in all four rounds. The crew chose
the defender's alternative in the first. Both new versions copied
it exactly in the second, and three separate readings said NO on
whether it resolved the objection. No second-round vote needed a
retry. The critic voted MORE twice with MORE listed first, DONE
twice in reverse order. The defender voted DONE four times.
Only the assigned critic requested more work.

Swapping the orders would have ended this debate and required a
different final ballot. In the recorded third round the crew chose
the author's new manuscript. Of three distinct texts it was the only
one judged to answer the objection. Both workers still
wanted another round at the limit. The final ballot returned to
the first defender version. The supervisor recommended it. See
[rows 3379–3386](../../loops/pelican-swarm-benchmark/exchange-study/exchange.csv#L3379)
for the pivotal votes and rows 7270 and 7570 for that ending.

On **0519 Hold** the three initial grade requests were identical.
The verdicts on the standing, author and defender copies were NO,
YES and YES. Client reports showed 7,296 cached input tokens in
each case, plus 1,773, 1,773 and 1,769 other input tokens. Even the
two matching counts came with different answers. The boundary stops
at the prepared client request. Delivery, provider state, exact
model context and the reason for the differences remain unknown.

### What the ledger showed

The [plan](../../loops/pelican-swarm-benchmark/exchange-study/plan.md)
reopened one branch per group from the ten rooms of 100 original
manuscripts. It honored the End mediator's archive choice this time.
Of 100 requests, 39 brought back the original text, question and
all four reviews, two the first debate and 59 neither. In 41 crews
the packet differed from the one supplied after the earlier
mediator answer, counting an unclear choice as no packet.
The workers argued, defended, replied, countered and mediated before
two simultaneous rewrites. A separate worker read the objection and
each anonymous text. These grades never entered a debate. Each crew
reader saw three anonymous manuscripts including the standing text.

| Round | Crews | Picked standing slot | Author | Defender | Pick graded NO with a YES available |
|---:|---:|---:|---:|---:|---:|
| 1 | 100 | 32 | 44 | 24 | 20 |
| 2 | 100 | 38 | 34 | 28 | 18 |
| 3 | 93 | 24 | 39 | 30 | 14 |
| 4 | 87 | 26 | 30 | 31 | 21 |

Only 243 ballots had three distinct texts. Of the 73 picks graded
NO with a YES available, 48 had three distinct texts. Of 131
rounds with at least one repeated successful grading request, 30
returned different verdicts on identical inputs. The outside reader
and the crew reader had different tasks. Neither establishes a child's
preference.

The 380 debates yielded 760 whole manuscripts. 158 copied the prior
text exactly. In 482 edits words changed on multiple spreads.
Sixteen comparisons lacked two complete twelve-spread versions.
Workers wanted to change and protect the same spread in 256 debates.
At the four-round limit 81 of 87 crews still had an assigned MORE. The final
ballot changed the starting text in 85 stories. Two gained a
literal pass and three lost one. One ballot returned 6 for five slots
on **0680**. The first slot advanced by rule.

Supervisors questioned 85 authors, nine mediators, five defenders
and one critic, then recommended 62 books after replies. Four heads
challenged each other's selections. Executive advice chose **0190**.
Its two third-round rewrites were identical, yet one received YES
and the other NO. The assigned votes closed the debate. Repeating
those two votes would instead open a fourth round. No publication
or change to the default rules followed.

### Testing an explanation

The [investigator](../../loops/pelican-swarm-benchmark/exchange-study/investigator.json)
kept 601 of 760 four-vote comparisons with no corrective retry,
excluding 636 observations. In 24 comparisons both repeats agreed
within each order but the vote switched across orders. In 161
at least one pair changed on the repeat. Of the 1,354 individual
same-order pairs without a retry, 933 had different reported total
input token counts despite identical prepared requests. Seventy-five
gave different decisions with matching totals.

The [independent reviewer](../../loops/pelican-swarm-benchmark/exchange-study/independent.json)
counted two other ways four answers could split two against two.
One occurred 24 times as well, the other 12. Only three optional
decisions could have been reversed by changing a single speaker's
consistent split. Including retries, of 193 optional decisions,
repeating the assigned pair would change 15 and reversing their
orders would change 13, eight in common. On **0221** a repeat
alone would reopen the discussion. These are local contrasts at
fixed histories. Evidence for a systematic order effect remains weak.

In a replay from the start, opposite orders for dispatch need seven
new debates and five new final ballots. Repeat the assigned votes,
require both to request MORE and cap discussion at three rounds.
Ten rulings remain usable. Share those votes in the ledger as well
and none do. The [replay](../../loops/pelican-swarm-benchmark/exchange_policy.py)
identifies 78 new objections, 16 ballots and six supervisor
questions before it can go further. Test a worker challenge at a
pivotal decision alongside an unchanged repeat, with the objection
fixed before revision. Leave adoption to the operator.

### Reproduction and limits

* The [incremental reader](../../engine/python/inference.md#did-the-two-fields-change-together)
  groups agreement on two fields with independent gaps.
  The [native comparison](../../engine/python/inference.md#where-do-the-shared-inputs-end)
  finds the first change of input ID or evidence label without
  returning every input. In a fresh session of four wrapped commands,
  two identical outputs shared the same producer. Only the second
  declared a direct additional source. A separate calculation matched
  the native prefixes on 160,000 pairs and incremental counts at 32
  synthetic cuts. The recorded Java case had six changes to the
  recommendation alone, two to the finding alone, 14 consistent
  on both and 14 unresolved.
* The 32 GiB scope disabled swap and limited CPU to 20 cores.
  In 1,796.22 s, 7,899 attempts produced 7,673 completed turns.
  One malformed reply at `worker-302-xguard1-848-1` and 225 timeouts
  recovered with one corrective retry each. Of 1,000 inherited seats,
  475 Luna workers, 20 Terra and 20 Hydrogen supervisors, four Sol
  heads and one Astra executive participated. Peak 224 concurrent
  calls, up to 76 references and 41,651 bytes per request. First
  response in 3.92 s. Sampled cgroup peak 10.79 GiB. Summed process
  RSS counted shared pages repeatedly. Memory saturation remains
  untested. The clients reported input and output counts on 7,674
  attempts and no dollar totals. An auxiliary line counter pointed
  to an earlier folder. The independent incremental reader matched
  the sealed event count and SHA-256
  `f9080c7c9f149a1e7be422aa1f1d82ff7e7e7f6b3a16dc250089f7ea3dfb6a51`.
* [Exchange table](../../loops/pelican-swarm-benchmark/exchange-study/exchange.csv)
  604,904 bytes, SHA-256
  `23d9bcb4ebf031dfb900a93da1996b861fa63ec95b0e461b06d19c1bba403396`.
  Lock `b73fdfea998612a0ce361fef2cffb6428d49343377edbb66c782db07b8e1b778`.
  Private verification and export of 11 stages took 38.80 s, 51.04 s
  through generating the private viewer. The private inventory had
  66,873 attempts, 337,828 observations and 2,724,092 links in
  600,052,904 bytes, SHA-256
  `6bd2541c88fe238c06960befe51c8e439278d1d104d41dc31f05c710ff9b1b07`.
  The public ledger had 191,779 observations and 2,535,297 links in
  188,372,744 bytes, SHA-256
  `990ebfc335a31194b3c6607dcc446c140a42ec526d5d9b381c3c7645c461a569`.
  Both had byte-identical predecessor prefixes. Public verification
  starts from the released measurements. Text stays private.
* The small reader returned 0472 in 52 ms. First native pair including
  indexing 1.983 s, 9,252 path checks with and without dispatch
  37.01 ms. Comparing all 4,619,280 distinct pairs from the 3,040
  voting requests took 16.644 s. Exactly 10,640 pairs shared the full
  ordered evidence and labels, all within one crew and round. These
  are comparisons of recorded dependencies. Each role and reminder
  can still ask a different question. Adding one vote and updating
  joint counts cost 185.57 µs median and 246.42 µs p95. Withholding,
  restoring and appending a duplicate matched fresh answers without
  changing the old snapshots.
* Rebuilding the public report took 12.734 s and 1,381,020 KiB
  peak RSS. Chromium loaded the 59,636-turn view in 804 ms. It
  checked all 168 replay settings, 41 citations, question exchange
  and narrow layouts. All 14,850 filter combinations agreed with
  independent counts. A clean extraction reproduced both assessments,
  policy results, Java challenge, ledger and HTML. The complete
  offline archive is 16,712,952 bytes, SHA-256
  `6e13ab3bb65dd6f940c44bb0a2c041ed06c1d979899e2730bf34d76e95ca6326`.
  The three-file story reader is 137,589 bytes zipped, SHA-256
  `96ce0fd6f9a8d30fe54f39eba3c1fa6189df1d8502343f60275957408be9a586`.
* Local develop tracked `1559dffe`. Tested schedule `99c6e0a3c0954b3e3d3f4e89bf10407ebec1a616`,
  engine `51439b74a90a0add5b41682e5beae9253d45e066`,
  replay `852d940ed71cc2e58b1890cf6e5e26ed3162e14c`,
  attempt costs `b0f6a7eb57bd1fa5d7998a787a9dfca60a4094b8`
  and portable study `3e3f7856ab73f923c82d60163505c2b5fe81e2d6`.
  Offline release build and cost lint passed. Overlapping selected
  checks passed in runs `bbf06585cfda42249dfabbeb5e392bf1` (427),
  `0f1ad243764f412e8cbb02a0ea5834b3` (916),
  `ae5bc85f04fb424ab50572dc55e6a65a` (270),
  `1525f786218047899aae063a84e620dd` (266) and
  `a6b0ac7a37314f90904fe29893ff7278` (52).
* No retry of either blocked experiment. The earlier mixed roster
  stopped at a Claude provider limit. A new attempt needs renewed
  capacity for sustained mixed waves. The Commons Pool trial first
  lacked a parseable Luna answer at `0-5-ask`. Retry only with
  independent evidence of bounded responses within 45 seconds under
  the intended load. This run still had 90-second timeouts.

## Does asking again settle a disagreement?

**Keep access to older sources and ask for an explicit decision before
dispatching another rewrite.** A worker's decision can change on an
unchanged request. A response format that gets clearer answers can
also move the choice. Keep the earlier response, any clarification
and the rule that used one of them visible separately.

```sh
study=loops/pelican-swarm-benchmark/recall-study
python3 "$study/review.py" --quick 211
python3 "$study/review.py" --story 211 --out "$HOME/pelican-recall"
python3 "$study/challenge.py"
python3 "$study/check.py" --binary engine/target/release/itl --scale
```

Open **recall.html**. On **0211 Hold**, the critic called for another
rewrite on both identical inputs. After the mediator retrieved the
original reviews the critic voted DONE. The defender had already
switched to DONE on an unchanged repeat. On **0965 Hold**, the
defender went the opposite way with the reviews. Use the
[guide](../../loops/pelican-swarm-benchmark/recall.md) to change
the selection, send a question or compare two interpretations.

### What the ledger changed

The [experiment](../../loops/pelican-swarm-benchmark/recall-study/plan.md)
forked both discussions at the third rewrite for each of 100 groups
from ten rooms of 100 original manuscripts. The new mediators received
the last six entries and both Recent reactions from Focus. Those new
opinions had never reached the original workers. Of 200 requests, 41
opened the earlier question, text and all four reviews. Nine declined,
150 were unclear and none retrieved the first debate. The original
rule supplied nothing on an unclear request. On 24 Hold branches this
reopened the three previously withheld reviews.

Only 21 of 82 worker comparisons with extra material had three clear
votes. The [investigator](../../loops/pelican-swarm-benchmark/recall-study/investigator.json)
found six switches among 27 pairs with two clear answers after retrieval
and five among 28 on the repeat. The [second reader](../../loops/pelican-swarm-benchmark/recall-study/independent.json)
included the 318 other comparisons and asked about pairs of workers.
When the two controls agreed about dispatch, Linked differed on 21
branches, 14 without a packet. All nine switches toward more debate
had an unclear reply and no explicit MORE. On **0084** the branches
switched in opposite directions even though neither had a packet.
Short and Echo were controls. Only Linked steered the debate.

| Additional edits so far | Both DONE | At least one MORE | Other unclear pairs |
|---:|---:|---:|---:|
| 0 | 34 | 30 | 136 |
| 1 | 22 | 58 | 86 |
| 2 | 14 | 59 | 71 |
| 3, the limit | 11 | 52 | 67 |

Of 440 whole-book revisions after argument, defense, reply and
mediation, **166 returned exactly the previous text**. Across the
three rounds the counts were 46 of 166, 61 of 144 and 59 of 130.
In 262 revisions a word changed on at least one comparable spread,
and ten had incomparable spread counts. Eight revisions reused new
three-word sequences from two worker roles. The test misses paraphrase
and cannot establish influence. On **0347 Hold** both sides disputed
spread ten every round. The second edit changed it and reused three
sequences from the defense and two from the reply. The third returned
the same text. Both voted DONE. On **0680 Hold**, the final revision
also reused wording from the two sides, but the defender still asked
for MORE. Both manuscripts advanced and received YES.

The final texts repaired six literal failures and lost eight passes.
Four-way ballots offered both third and both stopping texts. Only 56
had four distinct texts. One unclear vote routed **0423** to the first
slot. Supervisors questioned workers on all 100 choices and recommended
56. Heads challenged the nominations and executive advice selected
**0190 Open 3**. No publication followed.

Of the 45 policy combinations, using Short as the opening control,
continuing only on an explicit MORE and capping further edits at two
requires four new arguments and 94 new ballots. Two stories retain
a ruling under that calculation. Allowing four rounds under the
recorded rule needs 119 new arguments. Nothing simulated those answers.

### Moving the choices

The [follow-up](../../loops/pelican-swarm-benchmark/recall-study/placement.md)
interleaved three fresh calls at each of 600 decisions. Plain repeated
the original input exactly. Front and End added the same sentence
before the evidence or after the format instruction. They had equal
byte counts and the same ordered posts. The original mediator answer
and packet stayed fixed for the worker votes, even when a new answer
would have retrieved different evidence.

| Input | Clear requests of 200 | Clear votes of 400 | Both DONE | At least one MORE | Other unclear pairs |
|---|---:|---:|---:|---:|---:|
| Original | 50 | 169 | 34 | 30 | 136 |
| Plain | 61 | 173 | 39 | 28 | 133 |
| Front | 179 | 301 | 84 | 49 | 67 |
| End | 200 | 400 | 103 | 97 | 0 |

End recovered all 120 decisions unclear on Front. Of 301 worker
votes clear on both, **66 switched from DONE to MORE and 21 from
MORE to DONE**. Both workers switched toward MORE on **0021 Open**
and toward DONE on **0965 Hold**. Of 179 jointly clear mediator
requests, 84 changed. Three End responses requested the first
debate. None of those packets went to a worker.

Of the 136 branches originally continued on uncertainty alone, 75
had two DONE votes on End. They accounted for 192 recorded rewrites.
The other 61 had at least one MORE. That is a reason to test a
clarifying question in the loop. Savings remain unmeasured.
On **0347 Hold** both reminder conditions would have stopped before the disputed
wording changed. Try repeating both positions with the option order
reversed and checking the subsequent manuscript against independently
identified objections. Leave any change of default to the operator.

### Evidence and limits

* The [reader](../../engine/python/inference.md#why-is-a-comparison-unresolved)
  now distinguishes an absent slot, a recorded gap, one measurement and
  a duplicate. It updates examples as evidence arrives. For 400 worker
  comparisons only 68 had all three votes, and 121 had no clear vote.
  An earlier writing-room observation shared the generic decision kind.
  The scale check exposed that collision. The new projection names its
  own kind and reuses the original ledger as a byte-identical prefix.
  An offline browser check also caught a worker and department head
  sharing an earlier name. The page now uses the verified public IDs.
* In a fresh session with four real wrapped commands, the installed
  reader showed identical outputs with different declared dependencies.
  Using the same comparison on saved Commons Pool observations revealed
  two changes to the reported finding alone and six changes to the
  recommendation alone. Fourteen of 36 lookups still have three gaps.
  The earlier Java trial first stopped on an unparseable Luna
  response at `0-5-ask`. Retry only with independent evidence of reliable
  bounded choices within 45 seconds at the intended load. A new mixed
  run needs renewed Claude capacity after the prior provider limit.
  Neither blocked comparison was retried.
* Recall made 4,933 calls, all with usable responses, in 1,169.25 s.
  Of 1,000 inherited seats, 475 Luna workers, 20 Terra and 20 Hydrogen
  supervisors, four Sol heads and one Astra executive contributed.
  Peak parallelism 200, first reply after 4.28 s from first dispatch,
  up to 43 parent references and 17,776 bytes per request. Sampled
  cgroup peak 9.20 GiB. The reminder trial used 285 of the
  same workers, 1,800 calls with no retries in 389.53 s, peak 160 at
  once and 7.81 GiB. Its first reply arrived in 3.97 s.
  Both scopes had 32 GiB limits, swap disabled and a quota of 20 CPUs each.
  Neither demonstrated saturation. Summed process RSS counts shared
  pages repeatedly. No dollar totals or independent delivery receipts.
* The [debate table](../../loops/pelican-swarm-benchmark/recall-study/recall.csv)
  has 272,965 bytes. Recall lock
  `12951aa149482bb6114d95f5d6d99ed958991d6b0f3d98bc2d46df0a8fb18b1d`.
  Rechecking the private record and exporting the final projection took 52.76 s. Public debate
  revision `31be28f0d2f46246401b05b7fb5b1ccfe77c768311efd191f8fe29212372802f`
  has 158,094 observations and 2,017,570 links. Both assessments cite
  this revision. The 74,022-byte
  [reminder table](../../loops/pelican-swarm-benchmark/recall-study/placement.csv)
  extends this ledger to 164,094 observations and 2,077,294 links
  in 154,705,063 bytes, SHA-256
  `20c7f4ca01de5e6b5bd88df3c3979ebc0af712b111f3184575167d5f83ffc652`.
  Placement lock `c81fac59978fab896ecdbc2ebd7601c4d066a62d5a928809688af7e51665da34`.
  Checking and exporting ten private stages took 39.02 s. The 58,974
  attempts, 298,750 observations and 2,234,481 links occupied
  505,771,191 bytes, SHA-256
  `fd193670e49e91ea176bae8e13e7b6eeaf8262e1a94016e7bb61e96ad7562fc7`.
  Both private prefixes matched byte for byte.
* The pinned story lookup took 83 ms. Native indexing and first path took 2.35 s. The engine
  checked 4,596 paths in 18.59 ms and 800 ordered input pairs in
  4.11 ms. Appending a vote and updating coverage took 57.17 µs median,
  177.56 µs p95. On 1,008,000 replicated observations in 24 whole-case
  shards, each incremental result matched a fresh calculation including
  the examples. Median update for 1,200 observations 13.35 ms, total
  including cold checks 34.37 s. Replication adds no behavioral evidence.
* Public reconstruction with the two readings, history and page
  took 11.25 s and 1,098,180 KiB peak RSS. Chromium loaded the local
  page in 649 ms. All 1,386 filter combinations agreed with independent
  counts. The browser exercised 34 citations, all 600 reminder controls,
  sharing, mobile layouts and invalid links. A clean extraction caught
  an early copy of an incomplete challenge report. After packing the
  completed report the recipient reproduced both assessments, ledger,
  45 policies, Java challenge, reminder counts and page. Archive
  11,859,270 bytes, SHA-256
  `92f8479eb4cfed49537379dffde5f09837e5b31b2dd3035aa86b6a5c2805e177`.
* Tested reader `846aa49f41fa9388c5fc82aacb9bc5a79c76ecc4`,
  scheduler `94c277113af62d6bb62e84bd4150c405b183fee1`,
  placement `e7783d3f59e6cf84703fcbdd829ea3a275427f13`,
  exact repetitions `fade016db0f75fc2b01997f3753467bf168a1c0a`
  and portable study `e32007d363efba9b26127630bf330deb5ff86d44`. Local develop tracked `1559dffe`.
  Release build and cost lint passed. Selected checks overlapped.
  Runs `68e5fdd6a6d5495d8d2015807910e855` (725),
  `07d93852b85e49df9c90fff0809c4f83` (277),
  `ace1925c742e42b8855bae35b3a069b8` (479),
  `094151cbe4784bbb9aaec2f743a67002` (6) and `540eba067e884f1b94040ed0dd67fafe` (55) passed.

## Did workers agree to stop after three rewrites?

**Keep the full discussion available. Test a focused handoff when
asking for a decision.** After three rounds, 175 of 200 branches
advanced without another debate. Only **two** had explicit DONE votes
from both workers. The remaining 173 had at least one unclear reply.
The scheduler continued only on an exact MORE.

```sh
study=loops/pelican-swarm-benchmark/forum-study
python3 "$study/review.py" --story 431 --reactions --out "$HOME/pelican-forum"
python3 "$study/challenge.py"
python3 "$study/check.py" --binary engine/target/release/itl --scale
```

Open **forum.html**. Expand round three on Hold. The critic asked
for another rewrite. A fresh call on exactly the same prepared input
said DONE. The fourth draft added the required word to an interior
spread, breaking the rule. Both blind votes in each order picked
second. Switching the order switched the winning manuscript. The
separate three-way ballot sent Hold to the supervisor, who said NO.
Use **Ask a reviewer** to share the selection and turn. The
[guide](../../loops/pelican-swarm-benchmark/forum.md) explains the
private evidence boundary and the three replay settings.

### What reached the decision

The [forum plan](../../loops/pelican-swarm-benchmark/forum-study/plan.md)
takes one manuscript from each of 100 groups in the earlier ten rooms
of 100 whole drafts. Each crew originally saw a single review.
Hold kept the worker ledger through the first full edit. Open gave
the same new crew access to all four reviews of the *preceding* text.
The uncompleted rereadings and prior senior advice stayed outside
both branches. The earlier Claude capacity limit stands. The mixed
comparison needs renewed capacity for a full wave. It was left open.

On each branch the critic and defender argued, the critic answered
back, a mediator proposed a resolution, the author rewrote the whole
book and both sides responded separately. Of 200 branches, 25 requested
a fourth round and eight a fifth. Five of the last 16 responses still
said MORE at the cap. The 633 revisions included 317 on Hold and 316
on Open, median 94 and 95.5 word tokens. Starting from 91 literal passes
on each side, 87 final Hold and 91 final Open manuscripts passed.

The [second trial](../../loops/pelican-swarm-benchmark/forum-study/focus.md)
interleaved two new calls at every third-round decision. Repeat kept
all 93 to 154 earlier contributions. Recent kept the last six, including
the two adjacent manuscript versions and four arguments between them.
Both received the same literal check. No retry was needed on any of
these 1,200 original and later calls. The verifier checked all 400
full repeats against the original prepared bytes.

| Condition | Median bytes | MORE | DONE | Unclear | Choice copied latest draft |
|---|---:|---:|---:|---:|---:|
| Original | 45,855 | 26 | 37 | 337 | 37 |
| Repeat | 45,855 | 30 | 26 | 344 | 43 |
| Recent | 4,858 | 96 | 140 | 164 | 7 |

Recent gained a clear decision in 198 cases and lost one in 18 relative
to Repeat. The two agreed on 22 of 38 jointly clear answers. Switching
from the recorded reactions to Recent would change the continuation
decision for 84 of 200 branches. No crew received those new answers.
On **0519**, the original Hold critic and the repeat defender copied
the draft into the choice field. Both recent replies said DONE.
A successful call can still fail to answer the question. Test an option
to reopen older arguments from the short view before adopting it.
The shorter view also lost information. Clear replies alone cannot
establish the quality of decisions or the value of a fourth draft.

### What a single ballot would miss

The [investigator](../../loops/pelican-swarm-benchmark/forum-study/investigator.json)
started with 73 cases of earlier reader disagreement. Open won 39
first ballots and all four ballots on 16. Across all 100, the first
ballot split evenly between Hold and Open. Four anonymous calls per
story picked the same manuscript 46 times. On 28 stories at least
one unchanged repeat switched. On another 26 both repeats agreed
within order and switched across orders. Of those, 22 always picked
second. All 100 pairs had distinct final texts.

The [independent reader](../../loops/pelican-swarm-benchmark/forum-study/independent.json)
included 108 more votes and asked whether an unchanged third candidate
could displace a unanimous rewrite. The three-way selections kept 26
of the 46 winners, chose the starting text 12 times and the opposing
rewrite eight times. On **0131** and **0841** the original came last and
the other two retained their first relative order. Both switched,
in opposite directions. A fresh call can also change a choice.
On **0364** the starting manuscript and Open were identical. The
[challenge](../../loops/pelican-swarm-benchmark/forum-study/challenge.py)
excludes this duplicate from the three-distinct-text comparison.

Supervisors recommended 11 of 29 unchanged starts, 16 of 35 Hold
and 24 of 36 Open selections. Terra reviewed 40 and Hydrogen 60,
with 10 and 41 YES respectively. They reviewed different books.
No preference or model effect follows from these counts. On **0190**
all four pairwise votes favored Open. The starting version won the
three-way ballot and eventually the executive recommendation.
There was no publication.

The [policy replay](../../loops/pelican-swarm-benchmark/forum_policy.py)
checks 45 scenarios. Requiring both DONE votes before advance, capping
debate at four and overriding the shortlist on unanimity would need new
debates on 97 stories and new ballots on two. Only one original hearing
remains reusable. Overriding only on unanimity with the original round
rules needs 20 new hearings. Each path stops at its first missing reply.

### Transfer and verification

* The installed [agreement summary](../../engine/python/inference.md#which-answers-stayed-together)
  finds which answers agree within each case, even across unrelated
  vocabularies. It retains an example key per pattern and replaces it
  on late ambiguity. On the saved Commons Pool evidence, 21 complete
  lookups had matching opening recommendations. All 14 with an identical
  third input stayed the same. Five of seven with changed inputs switched.
  One other lookup had already changed on the repeat. Fourteen more
  remained unresolved. No Java proof was retried. In a separate ordinary
  four-command wrapper session, `itl inference` reported added context
  on matching outputs and showed the two routes to the same source.
* The forum ran for 1,315.15 s with 200 simultaneous clients, 5,286
  attempts and 5,284 replies. One timeout and one invalid response
  recovered. Of 1,000 inherited seats, 475 Luna workers, 20 Terra and
  20 Hydrogen supervisors, four Sol heads and one Astra executive
  contributed. Up to 162 input references and 66,330 bytes per call.
  Focus used 190 of those workers for 800 calls in 149.74 s at up to
  160 simultaneous clients. First replies after 4.35 and 4.13 s from
  first dispatch. Separate 32 GiB scopes with swap disabled and a
  20 CPU quota reached sampled cgroup peaks of 8.89 and 7.67 GiB.
  Summed process RSS includes shared pages. Neither run established
  memory saturation. No dollar totals were reported. Client isolation
  cannot establish independent provider state or delivery.
* Forum lock `c0b766f94926c632087e78b8984a1da8a5178410305bc1575501c8474a919f82`.
  Verification and export took 52.94 s, including 32.93 s to check the
  seven runs. Focus lock `2cf9c4e152968f20b7ceed9fad47c2e292533b5a2d8001326c372861da96300d`.
  Private verification and export took 27.53 s across all eight.
  Earlier tables and both ledger prefixes matched byte for byte. Private
  evidence covers 52,241 attempts, 264,643 observations and 1,947,344
  links, SHA-256 `479d9e35d762654ada181c88ae2f6471452798086300f07bed43587da4c2daab`.
* [Forum table](../../loops/pelican-swarm-benchmark/forum-study/forum.csv)
  257,391 bytes. Inventory `db88bec29641fa0e660f354ffb2a5a24f835064481a47e5d4c00faa420b0475b`.
  With [the replay](../../loops/pelican-swarm-benchmark/forum-study/focus.csv)
  the public ledger has 145,708 observations, 1,811,902 links and
  135,045,849 bytes, SHA-256 `a22125d25a305e20a53e0971cc1c5cb0bd73277eedcd9f77651917c1e6e4862c`.
  A clean offline extraction reproduced both readings, all policies,
  cited paths, Java comparison, page and ledger. The 10,263,595-byte
  review archive has SHA-256 `aad09f2d0ea70827141ca9490243d99c5f8bd70ce54bd027b79498c6ddd5bc61`.
  Reconstruction with both reviews and HTML took 9.60 s at 960,276
  KiB peak RSS. Chromium opened the page in 534 ms locally and checked
  1,188 filter combinations, 27 citations and all 400 replay inputs.
* Native indexing and a first path took 1.68 s. The 1,584 route checks
  took 14.65 ms, 300 alignments 3.17 ms. A single appended ballot with
  updated counts and examples took 41.22 µs median and 93.74 µs p95.
  A million replicated measurements in 25 independent shards took
  25.73 s with fresh comparisons included, median 3.30 ms per update
  of 400 rows. Each cold answer matched, including the surviving
  examples. Replication adds no new behavioral evidence.
* Tested reader `364303d947861756ead3903b4bec575bed572e4e`,
  scheduler `e24aab040eb83c295ac238cb79912713704a2b25`,
  focused comparison `548b574d376b1a711db7f40ca1a247332fced2c3`
  and portable study `9eaba6816e4dd4f425be6161a1774e51236b4eba`.
  The live contracts pinned the scheduler and plans before dispatch.
  Local develop tracked `1559dffe`. Release build, cost lint and
  selected checks passed. Runs `80bbaf75f12b40eaa4ef6d56bdd38dfc`
  (720), `d87506760ac5485a84013eba426243a9` (279),
  `d13f910ae93f4f4ca076bc660ad86708` (264) and
  `8010daa797d84bc090d8db00c5503282` (53) overlap.

## Would another reader expose a disagreement?

**Try a second model before treating a single review as consensus.**
Of 200 complete manuscripts, 148 drew both YES and NO to the same fixed
question. Pairing the lead review with another call to the same model
revealed 45 of those splits. Pairing it with the other model revealed
111. Whether giving a crew those two reviews improves a revision is open.

```sh
study=loops/pelican-swarm-benchmark/appeal-study
python3 "$study/review.py" --story 257 --out "$HOME/pelican-appeal"
python3 "$study/challenge.py"
python3 "$study/check.py" --binary engine/target/release/itl --scale
```

Open **appeal.html**. On **0257**, one review said NO and reached the
crew. The second Haiku call said YES and was withheld. The critic asked
for a change to spread 11. The defender wanted to keep 11. The author
returned the manuscript unchanged, and a fresh call to the first reader
said YES. Seven calls in all shared the exact prepared question and story
without retries. One planned rereading never started according to the
log. On **0491** the switch went the other way. On **0528** two readers
switched in opposite directions on the same unchanged text. A count of
YES votes can hide both changes. The [guide](../../loops/pelican-swarm-benchmark/appeal.md)
shows how to share a link to a turn, a failed check or a missing record.

### Where the experiment stopped

The [plan](../../loops/pelican-swarm-benchmark/appeal-study/plan.md)
requires two revisions, with a third on demand. All 200 crews finished
the first debate and edit. **The first blocking result was a Claude
provider limit at attempt 1,816**, Haiku 1 rereading **0519**.
Earlier timeouts and malformed replies had recovered. The driver
stopped new calls. In-flight attempts finished. There was no restart,
provider substitution or new senior review. Try the comparison again
only after renewed capacity for a full wave at this concurrency, using
a new recording. No conclusion about approval after two revisions
survives this interruption.

Of 800 planned new readings, 280 returned (158 YES, 121 NO, one
unclear), five hit the limit, three lacked a valid response and 512
have no observed attempt. None reached the crews. Only five stories
had four clear new readings. The [reader](../../loops/pelican-swarm-benchmark/appeal_review.py)
keeps all the planned slots but adds no prepared prompt for an unobserved
attempt. Its interruption snapshot is separate from a completion lock.
The other 195 cases remain unresolved as four-way comparisons. They
still contribute to [pairwise counts](../../engine/python/inference.md#how-often-did-two-readers-disagree)
where both observations exist. For example 18 Luna pairs returned clear
judgments, with four splits.

### The comparison that did finish

Ten rooms started with 100 whole drafts each. The new branch continued
the 100 election winners and 100 sampled rivals before the last hearing
duels. Prior worker arguments were visible. Senior advice was withheld.
Each crew set a new question about whether a child could understand the
emotional cause of the ending. Two Haiku and two Luna calls saw that
question and a bare manuscript. Within every rival pair one randomly
selected crew got a single review, the other all four. The order and
lead reader were fixed by seed 761228. The critic, defender, mediator
and author received successively longer discussions and produced a
complete twelve-scene revision. The reader seats stayed fixed. Every
call started fresh. Provider memory, caching and delivery remain unknown.

| First debate | One review | Four reviews |
|---|---:|---:|
| Stories | 100 | 100 |
| Haiku / Luna authors | 31 / 69 | 43 / 57 |
| Split among all four starting readings | 73 | 75 |
| Starting literal passes | 88 | 85 |
| Passes after editing | 91 | 85 |
| Unchanged texts | 9 | 16 |
| Changed the targeted spread, among comparable cases | 68 / 93 | 65 / 94 |
| Kept the defended spread, among comparable cases | 38 / 96 | 47 / 97 |
| Median word tokens after editing | 98 | 95.5 |
| Prepared bytes for the four debate turns | 14,287,430 | 15,320,433 |

Both Haiku calls said YES and both Luna calls NO on 69 starting stories.
Four showed the reverse. Within Haiku, 32 pairs split. Within Luna, 52
split. Across models, 442 of 800 pairs split. These pairs overlap.
The critic and defender on **0274**, the previous executive favorite,
both named spread one. The crew saw all four reviews. Every spread
changed and the opening lost its required word. Its rival was 0257.
A word check and a reader judgment ask different questions.

The [first review](../../loops/pelican-swarm-benchmark/appeal-study/investigator.json)
examined dissent hidden from the single-review crews. The
[second reviewer](../../loops/pelican-swarm-benchmark/appeal-study/independent.json)
added 400 observations and challenged the cost of four. The
[alternative selection](../../loops/pelican-swarm-benchmark/appeal-study/selection.md)
was written after seeing the starting totals and before examining the
edits. Among the 186 stories without a starting reader retry, a repeat
exposed 42 splits, a cross-model pair 102 and all four 136. On **0033**
the two-model pair missed a dissenting Haiku vote. Changing which
other-model seat supplies the second opinion exposed 116 splits across
all 200 stories. Only 13 rival pairs had opposite unanimous model
votes for both stories. Restricting to that subset changes the comparison.

The [replay](../../loops/pelican-swarm-benchmark/appeal_policy.py)
varies the lead, panel and condition for opening the rest of the file.
With `--lead assigned --panel cross --expand agree`, all 148 disagreements
would be visible using 578 displayed reviews. This is a property of the
rule. The first two already expose 111 and every agreeing pair gets the
remaining reviews. Only 35 crew inputs remain reusable, with 79 missing
rereadings. The other 165 need a new critic response. Expanding on a
split instead would display 622 reviews while exposing the same 111
splits as the initial pair. All these calculations reuse actual replies.
They measure neither saved provider calls nor improvement in the story.

### Reproduction and cost

* Tested reader `3ceb2866cb165cb9315f5101fdcf39cf0a8a9574` and Pelican
  revision `33eeeb33a3bfaac6af25942df1e7cefb0af796a3`. The live contract recorded the source hashes
  before the interruption reader was added. Its board verifier is the
  version at `3ceb2866`. The scheduler hash was
  `d8308ca76399389901d688a5a19cf0bcee573740499da108cac2eea8cb547fa7`.
  The earlier reference is `10a33036`. Local develop tracked `1559dffe`.
* The 32 GiB scope, with swap disabled and a 20 CPU quota, peaked at
  11.15 GiB sampled cgroup high water. 288 simultaneous clients,
  258.16 s, 2,103 attempts and 2,080 replies. All 475 Haiku and 475 Luna
  seats contributed. The other 50 seats were reserved for later stages.
  The longest input was 59,764 bytes. Up to 134 input references per
  call. First response after 4.49 s, first complete reader set after
  35.04 s. Only Claude supplied dollar amounts. No total spend inferred.
* Private snapshot `ec03696040642c74e12b3fa4a55b60612fe98854bb94b864e193a3b65740cc5f`.
  Six recordings produced 233,484 observations and 1,225,836 links,
  digest `b825fff391b1271e974a88b7d1a27d7c8f2acfd6072bf25a1b6e613ac772b003`.
  The original tables and both earlier ledgers matched byte for byte
  at their cutoffs. Private verification and export took 38.88 s, then
  89.51 s under concurrent load, both below 878,100 KiB maximum RSS.
* [Portable table](../../loops/pelican-swarm-benchmark/appeal-study/appeal.csv)
  112,118 bytes, digest `fb4b0b3f163c3a20129f4884ba3b44352d15dabdb1db7150594b9aedbdc2ecd5`.
  Public inventory `18cb9aa1a31973a643070dc91eca2b438ca18ffda0f8abe0e96c3cd4bf37bb6b`
  has 131,007 observations and 1,114,184 links. Reconstruction with
  discussions and HTML took 6.78 s at 632,160 KiB maximum RSS.
  A clean offline extraction reproduced the page, selections, both
  assessments, all 45 policies, Java comparison and 96,418,752-byte
  ledger. Archive 7,020,145 bytes, SHA-256
  `51ef9c45e9aa918dc93542da150d4ab807f870691fe4f613892088941886ff1e`.
  Chromium matched all 297 tested filter combinations. Only the
  private observer can remeasure the withheld texts.
* [Checks](../../loops/pelican-swarm-benchmark/appeal-study/check.py)
  on the release build took 1.06 s to index and answer a first path,
  8.5 ms for 1,600 routes excluding dispatch. All 500 disclosed reviews
  reached the writer both through the critic and directly. None of the
  300 withheld reviews had either route. Appending one projected reading
  and updating six pairs took 33.77 µs median, 72.88 µs p95. A million
  replicated readings across 25 independent shards took 30.04 s with
  cold comparisons included. Median update 15.15 ms per 1,600 rows.
  All fresh counts matched. These copies add no behavioral evidence.
* Installed the Python reader with `itl python --inference`. The
  ordinary wrapper again distinguished a declared dependency with
  matching outputs. The [Pool comparison](../../engine/python/inference.md#how-often-did-two-readers-disagree)
  confirmed three identical inputs on 0-3 and a split observation
  despite three open recommendations. On 0-1 the observation agreed
  and the recommendation changed. All 14 incomplete lookups remain.
  No Java proof was retried.
* Changed-test runs `ca189cff18a840eca97fc532deebe366` (710 checks)
  and `602844e96d354b3091a2fb6e0cb3f9c6` (476 checks). The miniature
  exercises both a complete debate through executive advice and a
  partial barrier, plus missing and restored inputs.

## Would it help to let the writer open the dispute?

**Keep the arguments available. Test the reader before paying for a
separate lookup on every rewrite.** In the first round Link earned
15 more YES votes than Memo on the 137 stories with four clear readings.
Ten of those 15 came from stories whose authors declined the link.
On those stories both edits started from identical inputs.

### Look at a single reversal

```sh
study=loops/pelican-swarm-benchmark/hearing-study
python3 "$study/review.py" --story 86 --out "$HOME/pelican-hearing"
python3 "$study/challenge.py"
```

Open **hearing.html** and search for **0086**. The author skipped the
original dispute. Link returned the starting manuscript exactly. The
reader got the same objection and the same story in two fresh calls
and replied NO on the original and YES on Link. Neither call retried.
The family reading ballot advanced Memo, which missed the closing word.
On **0189** the identical readings went from YES to NO. Use **Same
reader input, split grades** to find more cases, including rounds with
unclear judgments on other versions. The [guide](../../loops/pelican-swarm-benchmark/hearing.md)
shows how to send a question and replay two assessments with their
citations and exclusions.

Across 507 debates there were 766 pairs of anonymous readings with
identical initial bytes. Of these 535 pairs agreed, 114 disagreed and
117 had at least one unclear answer. No call in these pairs retried.
The pairs overlap. Of 171 stories with a repeated reading, 57 had at
least one clear reversal. These records rule out a change in the
prepared question or text for those pairs. Provider state, caching,
sampling and what the model actually received are unobserved.

### What the writers saw

The [plan](../../loops/pelican-swarm-benchmark/hearing-study/plan.md)
reopened the 200 crews just before the previous board's matches. Ten
rooms had started with 100 complete stories each. The 100 earlier election
winners and 100 sampled rivals kept their writer, critic, defender,
mediator, reader and discussion. Previous matches and senior advice
stayed outside the branch. The other 800 stories remain inspectable.

A new challenge, defense and memo preceded each lookup. Every author
received the memo, current story and a check of that version. **Push**
added both original arguments. **Memo** left them out. **Link** added
them only on OPEN. The request controlled dispatch. Its wording first
entered the discussion *after* the ballot. All three edits ran in
shuffled order. Each was asked for twelve connected scenes, aiming for
7–10 words each, with a 180-word allowance including explanations.
Median story lengths were 96, 96 and 94 word tokens for Memo, Link and
Push across 1,521 responses. The starting stories in round one had a
median of 41 words.

Each reader saw the objection and one anonymous manuscript in each
of four fresh calls. The separate family ballot got the three revised
texts in random order. The crew saw the ballot, the judgment on the
winning edit and a fresh literal check before responding. Later
rounds followed earlier votes and focused on different issues.

| Selection | Debates | Four clear | Start YES | Memo YES | Link YES | Push YES | Same input as Link, other call YES |
|---|---:|---:|---:|---:|---:|---:|---:|
| First | 200 | 137 | 56 | 68 | 83 | 70 | 72 |
| First, OPEN | 61 | 42 | 16 | 18 | 23 | 22 | 22 |
| First, SKIP | 139 | 95 | 40 | 50 | 60 | 48 | 50 |
| Second | 200 | 154 | 64 | 73 | 76 | 80 | 72 |
| Third | 67 | 51 | 16 | 24 | 24 | 26 | 26 |
| Fourth | 40 | 27 | 13 | 12 | 13 | 12 | 13 |
| All | 507 | 369 | 149 | 177 | 196 | 188 | 183 |
| No rewrite or rating retries | 485 | 352 | 139 | 165 | 186 | 180 | 173 |

The last column uses the recorded Push judgment on OPEN and Memo
otherwise. The [first reviewer](../../loops/pelican-swarm-benchmark/hearing-study/investigator.json)
found four OPEN stories including **0491** where only the two edits
supplied both arguments earned YES. **0544** reversed that pattern.
All four versions passed the literal rule on both stories.
The [second reviewer](../../loops/pelican-swarm-benchmark/hearing-study/independent.json)
examined SKIPs. Among the 95 fully rated ones, Link beat its identical
start 19 times and lost nine. None of those 28 had a rewrite or
judgment retry. The second review used an early projection. The
completed ledger reproduced every first-round request, vote, edit
measurement and grade in it.

Every one of the 188 OPEN requests came from a Luna seat. The first
round had 126 Luna authors and 74 Haiku. Of the 32 starting texts with
a word-rule miss, 24 had an OPEN request. The groups differ before
treatment. Across the whole run the initial Link inputs saved 132,928
bytes against Push. Preparing the lookup itself took 1,568,882 bytes.
This is a cost in client inputs, with no estimate of provider savings.
The next test should repeat independent readings of a fixed text,
then randomize access within model, request and starting check. Compare
several readers on each revision. No default or release policy changed.

### What reached a supervisor?

The workers debated twice before either side could demand more. After
round two, 67 continued, 15 returned two DONE votes and 118 stopped
with an unclear vote. Of the 67, 40 reached the fourth round. At the cap
26 still wanted more debate. A worker then compared each pair of
surviving stories. Of 100 finalists, 43 had lost the earlier election.
Supervisors questioned 84 authors and 16 mediators. They advised YES
on 37 stories, including one literal miss. Seven stories lost a passing
check and 12 repaired a miss between the opening and final versions
across all 200 crews. The word test ignores story quality. Of 631
edits that changed the targeted position, 277 got NO on the objection,
306 YES and 48 unclear grades.

* Both executives independently recommended **0274**, a sampled rival.
  The author opened the arguments twice. Only Push changed the text
  in round one and it alone received YES. All three second edits
  reproduced the winning text. Two workers voted DONE. The second
  ballot advanced Memo despite a NO on that round's objection. The
  supervisor questioned the author and advised YES.
* **0926**, the last board's joint recommendation, still had *ring*
  only in the middle. All four first readings got YES. None of nine
  new revisions over three debates passed the literal rule. Two
  unclear replies ended discussion. The supervisor questioned the
  mediator and advised NO. Panel and executive advice has no publication
  authority.

### What if the worker rules changed?

[Replay](../../loops/pelican-swarm-benchmark/hearing_policy.py) keeps
asking the author, varies what Link receives, then changes the extension
votes and cap. A new Link call stops that path even when Memo or Push
already had the same input. Consensus requires two explicit DONE votes
to stop early. The first missing reply can be a new challenge. Shortened
discussions can require a new worker ballot between rivals.

| Access, extension, cap | Known finals | Pass | New edits | New debates | New ballots | Reusable ballots |
|---|---:|---:|---:|---:|---:|---:|
| Optional, either, 4 | 200 | 173 | 0 | 0 | 0 | 100 |
| Optional, both, 4 | 200 | 173 | 0 | 0 | 54 | 46 |
| Optional, consensus, 4 | 58 | 46 | 0 | 142 | 0 | 9 |
| Always, both, 3 | 34 | 21 | 166 | 0 | 1 | 0 |
| Never, consensus, 3 | 37 | 37 | 109 | 54 | 3 | 1 |

The last line shows how a rule can look perfect on a reduced sample.
All 37 known finals passed. The policy left 163 outcomes unknown. On 0274 alone it would require
a fresh Link reply right at the first lookup.

### Separate routing from what the writer got

Run with the matching release binary on PATH.

```sh
python3 "$study/routes.py"
python3 "$study/scale.py"
```

The [native query](../../engine/python/inference.md#which-paths-depend-on-a-particular-label)
can exclude dependencies by their exact evidence label at every hop.
All 507 Link posts had two routes to the memo, one through the author's
request and one direct. Excluding `dispatch control` removed precisely
the first route. Among 1,521 prepared edits, all had a path to the
objection via the memo. Only the 507 Push and 188 opened Link prompts
had a path around the memo as well. Neither fact establishes influence.

I also used `itl run` to export the earlier Pool history, count it,
then copy the count twice. The second copy added `--uses` on the
original export. The wrapper reported the changed context. Files matched.
Excluding `declared context` removed the second copy's extra route
while retaining both paths through the count. Installed client inventory
`0fca8b1d8099c52d558effc87e631de10498f5fc36a28beeb62a1fddfbc7be50`.

On the [Java record](../../loops/java-formal-verification/pool-status.md),
eight of 66 decisions still reached the plan through status when the
direct registration link was excluded. For 0-1 the first hop changed
to the job that produced the diagnostic. Also excluding the source
field removed all eight such paths. The second agent found a changed
observation under identical inputs in 0-3 and a changed parent
recommendation under identical inputs in 2-4. Of 36 intended lookups,
14 remain incomplete. No proof was retried. The first blocker remains
the malformed Luna lookup on 0-5. Retry only with independent evidence
of reliable bounded choices within 45 seconds under the intended load.

### Measurement and reproduction

* Tested engine and scheduler `d8404a807ccf`. The driver and pre-run
  plan matched SHA-256
  `9a0c16ace76f2e9d1c0679be9187b632a4920f422c4584b2ae603d291cc0f713`
  and `1e164718ea6881a0416ea40f5d0392d42c38bd236340b24d225cf021c843d22f`.
  The live launch read the preceding board verifier from `d98452391b12`.
  Its subsequently factored continuation checks reproduced the same
  parent inventory. The [private verifier](../../loops/pelican-swarm-benchmark/hearing_check.py)
  in study revision `762b9f65f3a7` checks identical reader inputs too and releases
  already verified renderings.
* Seed 851032. All 1,000 logical agents returned answers. One Astra
  and one Fable, four Sol and four Sonnet, 20 Terra and 20 Hydrogen,
  475 Haiku and 475 Luna. Clients were Codex 0.179.0, Claude Code
  2.1.348 and agy 1.6.0 at low effort. Only the Claude client reported
  model identities and prices, $6.72 on 3,492 attempts. Total cost unknown.
* 1,031.25 seconds, 20 CPU quota, 32 GiB cgroup cap, swap disabled.
  Sampled high water mark 11,857,391,616 bytes. Peak summed process
  RSS 47,296,270,336 bytes counts shared pages repeatedly. The run left
  headroom. Peak 288 concurrent clients. First response in 4.45 seconds,
  first three revisions in 109.42 and first set of four readings in 217.84
  from the first call. These clients start fresh with explicit inputs.
  Across the five linked histories a worker contributed up to 104 times.
  One request carried 126 inputs.
* 7,564 posts, 7,591 attempts, 229,932 input and retry links. All
  21 timeouts and six malformed responses recovered within the retry
  allowance. Private completion lock SHA-256
  `70816b683c7c4f6d3cab2d5404507956f2f4c7b4b024ebcd333b5c3cba978a84`.
  Rechecking 44,052 attempts across the five sessions took 21.47 seconds.
  Withholding the first lookup input stopped the check after 600 new
  attempts. Restoring access reproduced the portable table and private
  inventory `3a22bb3b09639393744c622bb41dd64f4027b2fa2ec10e3c3168c9496019e5ae`
  with 223,037 observations, 1,074,672 links, 269,003,037 bytes.
* The [new table](../../loops/pelican-swarm-benchmark/hearing-study/hearing.csv)
  occupies 329,378 bytes, SHA-256
  `808a0d3ef2afa26ce33d1b2f89f608886a99a7bab9d777735220ce0323de79aa`.
  Public inventory `266016a4cdce53e8f0eac6432229e988f3c48dbe6fef45f3fa9a104d742d3241`
  has 125,231 observations and 969,542 links, 87,590,774 bytes. Both
  inventories preserve the previous board history byte for byte as a
  prefix. Original words, arguments and client responses remain private.
  Public inspection trusts the observer's counts and identity checks.
* Public reconstruction with two reviews, policy grid and page took
  5.72 seconds. A clean extraction reproduced both selections, page,
  calculations and history offline. Chromium matched Python for 2,934
  scopes with three comparisons each and exported a verifiable draft.
  The [path check](../../loops/pelican-swarm-benchmark/hearing-study/routes.py)
  took 1.24 seconds to index and answer, then 9.76 ms for 2,028 routes
  or 8.52 ms with the filter. Adding the last rating and updating the
  counts took 241 µs. Story 0938 stayed unresolved because its starting
  grade was unclear. Incremental and full results matched at the same
  revision and the previous answer stayed available.
* [Scale check](../../loops/pelican-swarm-benchmark/hearing-study/scale.py)
  on 16 offset copies of the same history, 2,003,696 observations and
  15,512,672 dependencies. Loading with encoding took 8.30 seconds.
  One million queries per condition in batches of 1,000 had median
  batch times of 1.98 ms unfiltered and 1.95 ms filtered, p95 2.54
  and 2.61 ms. This measures repeated graph queries. The live sample
  remains 507 debates.
* Both changed suites passed, 875 checks on the engine and scheduler
  and 288 on the public study and updated verification. Cost lint passed.
  The offline ZIP with its Python recheck was 6,554,214 bytes, SHA-256
  `3fdcab64496ca6943750de4882c1215f33dcdb6f3145c36bb9a2dc3ba65d8a59`.
  The five tables and reader in the checkout reproduce the work without
  this local copy.

## What disappears when workers hand off a dispute?

**Make the disagreement visible and let the author reopen the original
arguments.** A short memo looks good if the only question is whether
the author kept the defender’s words. That measure also credits an editor
who changes nothing. In most first-round disputes the critic was trying
to get those very words changed.

### Open one case or challenge the whole calculation

Use a new directory and Python 3.11 or later. No model calls.

```sh
study=loops/pelican-swarm-benchmark/board-study
python3 "$study/review.py" --story 618 --out "$HOME/pelican-board"
python3 "$study/challenge.py"
```

Open **board.html** at 0618. In the clinic, Fable had recommended this
story. The new work reopened its earlier election. The workers did
not receive that recommendation or the earlier panel discussion. The
critic asked to change spread 9, the defender to keep it, and the
mediator also picked 9 for protection. **Brief** and **Echo** got the
memo and manuscript. Both retained every spread’s words. **File** got
the two original arguments too and changed only spread 9.

From **Compare two reviewers**, reopen the
[first selection](../../loops/pelican-swarm-benchmark/board-study/investigator.json)
or the [independent challenge](../../loops/pelican-swarm-benchmark/board-study/independent.json).
The [guide](../../loops/pelican-swarm-benchmark/board.md) shows how to
share one question and compare a new assessment with either return.

### How often could the author meet both demands?

The [plan](../../loops/pelican-swarm-benchmark/board-study/plan.md) took
each of 100 worker election winners and one randomly sampled rival from
the same ballot. This kept the ten rooms’ full inventory of 1,000 stories.
The other 800 appear outside this selection. Each selected crew had a
returning author, a critic, a defender, a mediator and a blind reader.
The first round concerned the payoff. Every round requested three
complete twelve-spread revisions under the same edition rules. Brief
and Echo repeated the initial client input exactly. File put both
opposing arguments before the memo. All three went out in shuffled
order. Echo stayed off the ballot.

Of 200 first rounds, 193 had a readable defense and comparable starting
and edited texts. On 27 both controls kept the defended words and File
changed them. On nine only File kept them. The identical starts disagreed
22 times. Seven more stories had an unclear target. Here are the 186
where both positions and all four versions could be compared.

| Round one | Stories | Brief | Echo | File |
|---|---:|---:|---:|---:|
| Same spread, kept it | 135 | 107 | 105 | 84 |
| Same spread, changed it | 135 | 28 | 30 | 51 |
| Same spread, all twelve positions unchanged | 135 | 67 | 71 | 53 |
| Different spreads, kept the defense | 51 | 41 | 42 | 42 |
| Different spreads, changed the target and kept the defense | 51 | 12 | 11 | 14 |

The large retention difference concentrates in the conflict cases. On
**0883** the two memo edits worked around a disputed ending. On **0073**
both changed the disputed fourth spread and File kept everything.
On **0648** only File met both requests. On **0147** both controls did
and File left the whole story unchanged. The second reviewer examined
a provisional projection of the first round, restricted it to mediators
who repeated the defender’s number and challenged optimizing for
preservation. Rebuilding the completed history reproduced all 600 edit
measurements in that projection.

A position counts as kept when its case-folded word tokens match.
A different sequence counts as a change even if the author did something
the critic disliked. The mediator and defender can name the same spread
for different reasons. A blind preference does not measure how much a
child enjoyed the book. The next experiment would offer a link to the
dispute alongside the memo, record which authors opened it, and have
independent readers judge the original objection against the resulting
versions, including an unchanged control. No interface change was adopted.

### What the longer discussion revealed

Two rounds were mandatory. Then either worker could demand another
one, up to five. The number of stories in successive rounds was 200,
200, 140, 111 and 88. At the cap 67 still had a request for more.
In round two only 16 crews gave two explicit DONE votes. Another 44
stopped with at least one unclear vote. Stopping cannot be read as agreement.

Across 739 disputes and 2,217 whole edit attempts that returned a
manuscript, 699 disputes allowed the three-way retention comparison.
An unclear defense or a text without twelve nonempty spreads left 40
unresolved. The critic’s position was also known for 682 of the 699.
Of those, 478 involved incompatible demands and 204 involved different
positions.

| Different positions | Disputes | Brief met both | Echo met both | File met both |
|---|---:|---:|---:|---:|
| Payoff | 51 | 12 | 11 | 14 |
| Rider and bicycle continuity | 63 | 14 | 18 | 32 |
| Rhythm | 38 | 7 | 5 | 15 |
| Illustration | 31 | 6 | 3 | 16 |
| Rereading | 21 | 6 | 5 | 8 |
| Total | 204 | 45 | 42 | 85 |
| Excluding edit triples with retries | 191 | 38 | 35 | 76 |

This is the reason to keep access to the dispute. File often changed
the target without losing the defended words. Of 54 ballots where File
alone among the two candidates met both demands, the reader chose it
35 times. In the converse 14 the reader chose Brief seven times.
The different topics, previous votes, repeated stories and selective
continuation make these poor estimates of an effect of debate length.
Provider state, timing and caches were uncontrolled. The workers are
persistent roles with explicit history supplied to fresh clients. The
studio’s 50-word instruction still limits each contribution.

A worker selected a winner from each pair. Of the new finalists 38
had lost the earlier election. Supervisors questioned 82 authors,
11 mediators, four readers, two critics and one defender. They advised
YES on 72, including 15 literal misses. Both executives chose **0926**,
a night ride. Its starting text lacked *ring*. The first File edit
introduced it in the middle. The reader picked an eleven-spread version
in round three. The final version had twelve spreads and *ring* only
in the middle. All 15 proposed edits missed the rule. Giving preference
to a passing edit on this ballot could never repair the story. A new
revision or a decision to withhold it would require a separate step.
The new literal counts were calculated offline. The executive prompts
carried the manuscripts and department exchanges. This was advice only.

### Replay without inventing a winner

Open **Replay the worker rules**. Keep a blind choice on ties or
unknowns. Overriding a pick would change two worker reactions. A shorter
debate can change the final input to a match even if it saves no calls on
the other story. Reuse a match only with both recorded final versions.
The [calculation](../../loops/pelican-swarm-benchmark/board_policy.py)
lists the first unsupported replies per branch.

| Selection, extension, cap | Known final texts | Passes among known | Fresh reactions | Fresh match votes | Reusable matches |
|---|---:|---:|---:|---:|---:|
| Reader, either, 5 as run | 200 | 168 | 0 | 0 | 100 |
| Reader, both, 5 | 200 | 171 | 0 | 81 | 19 |
| Reader, either, 2 | 200 | 173 | 0 | 95 | 5 |
| Prefer pass, either, 5 | 183 | 166 | 34 | 0 | 84 |
| Prefer kept, both, 3 | 156 | 136 | 88 | 56 | 6 |

### Which paths could carry an idea?

With an up-to-date `itl` executable on PATH run
`python3 "$study/routes.py"`. The [batch query](../../engine/python/inference.md#which-sources-can-bypass-a-handoff)
checked 4,434 argument, memo and request combinations. Each of the
1,478 File paths also existed outside the memo. The other 2,956 had
only the route through the memo. Inspecting the **assessment** of Brief
instead of the **request** gives another answer. Its evaluator needed
the original demand to measure compliance. This is an easy way to
mistake an evaluator's knowledge for the writer's.

In an ordinary local journal I exported the existing Pool history,
counted its lines, copied that result and independently checked the
count against the original file before copying it again. The installed
reader found two equal outputs and an extra declared file producer for
the second. Only that copy had both routes to the export. Inventory
`6d94c40c196ec09129b0521bb0471960dd3fc2bf8f5792bee1cee2c5fa02dfb1`.
This observation stops at the wrapper.

For the [Java transfer](../../loops/java-formal-verification/pool-status.md)
all 66 recorded decisions had a path to the registration outside the
status message. Holding the highlighted records fixed cut that path on
all 21 replay decisions. Seven retained a route through the status
message. Batch and individual queries agreed. The independent reviewer
found six comparisons where all readings agreed with the highlighted
observation and both controls gave the same parent disposition. Adding
status gained agreement on the parent in three, lost it in two and
left agreement unchanged in one. In **0-1** the extra information
changed refuted to open. In **3-2** it changed open to established.
Fourteen lookups remain incomplete. No Java proof was retried. The first
blocker remains Luna's invalid lookup on **0-5**. Reconsider after separate
evidence of reliable bounded choices within 45 seconds at the intended load.

### Reproduction and limits

* Tested revision `56c473c025d5` with the installed CLI, engine and
  live scheduler. The driver and plan matched their pre-run SHA-256
  digests `3efa0970424d6f6a58072bff2b8d99fc56b089bf0d17d1436434757dd1feae9a`
  and `76ecaeead5fcacba3b1d1dfab37b6ed8d906bfaa1cae5e3dd038a944e8f07fe7`.
  After rebuilding the stale local release, the combined changed suite
  passed 855 executions. The guide, conflict filter and live evidence
  accompany this record.
* Seed 493651. All 1,000 roles participated. One Astra and one Fable,
  four Sol and four Sonnet, 20 Terra and 20 Hydrogen, 475 Haiku and
  475 Luna. Low effort, Codex CLI 0.179.0, Claude Code 2.1.348 and
  agy 1.6.0. Only the Claude client reported model identities and
  prices, $5.33 on 3,221 calls. Total cost is unknown.
* 1,020.93 seconds for the live session, 20 CPU quota, 32 GiB cgroup
  limit, no swap. Peak 320 simultaneous calls, memory high water mark
  13,381,132,288 bytes. The sum of process RSS peaked at 52,879,167,488
  bytes and counts shared pages repeatedly. There was memory headroom.
  First response in 5.24 seconds and first full comparison in 92.55.
  Initial client inputs for Brief, Echo and File totaled 2,205,271,
  2,205,271 and 2,522,208 bytes respectively.
* 7,151 client calls produced 7,117 posts with 169,930 input and retry
  links. All 33 timeouts and one malformed answer succeeded on the
  second attempt. Retries added a corrective instruction on 32 edits
  in 28 second-round comparisons, one defender reaction and one match.
  Across four histories a worker supplied up to 89 replies. The longest
  prepared input list had 73 entries. The private lock digest is
  `8284b15380fc8b73158937e211a990343df0eb4d19a2f245ba0d1cdd713d7ae2`.
* The [verifier](../../loops/pelican-swarm-benchmark/board_check.py)
  replayed all 36,461 attempts in 15.00 to 21.32 seconds. Withholding
  the first File input stopped verification after 600 new calls.
  Restoring it reproduced the portable table and the private inventory
  `d6407725bda641663f573de256c66d50cfc64ec3d4cf7f8c9f8088cae9321263`,
  184,455 observations, 685,965 links, 189,494,739 bytes. Earlier private
  and public histories remain byte-for-byte prefixes.
* New [table](../../loops/pelican-swarm-benchmark/board-study/board.csv)
  280,449 bytes, SHA-256 `daf6d427abf5a4e212e5e4b26934bdb90cf8eeaf5a53148ecba1153c4f8d5533`.
  The public reader rebuilt the page and 107,368 observations with
  605,708 links in 2.38 seconds. Public inventory
  `4a789baf84d21dd84979f44ad458df6c85f80b9de7eddb5e1271bac63f679430`.
  Counts rely on the private observer. Original texts and provider
  delivery are unavailable to the public reader.
* Index and first comparison 614 ms. All argument routes took 9.44 ms.
  Appending the final File assessment and recounting took 217 µs and
  reduced unresolved triples from 41 to 40. A fresh replay agreed and
  the earlier answer stayed intact. The [scale check](../../loops/pelican-swarm-benchmark/board-study/scale.py)
  replicated the graph 40 times to 4,294,720 records and 24,228,320
  links in 8.01 seconds. A million handoff comparisons in batches of
  1,000 took median 0.784 ms and p95 0.914 ms per batch including
  transport and decoding. Peak native RSS 405,408 KiB. Repeated data
  tests throughput and supplies no fresh behavioral observations.
* Chromium matched 3,983 nonempty scopes, 64 complete rule replays and
  all 23 reviewer citation links. A fresh offline recipient verified
  the page, histories, assessments, Java comparison and all policy
  results from a 4,634,765 byte ZIP with SHA-256
  `4df3d1291b29bf0d63db26edd6dc2ba4f3eb6ddff7a9e24be38ce68e6758ecbd`.

## Should a check interrupt a creative debate?

**Give the author the check, recheck the selected manuscript and preserve the
last passing alternative for comparison.** A result on yesterday’s draft
can prompt an effective repair. It can also draw attention away from a
requirement that was already satisfied. A worker vote and a literal check
answer different questions.

### Inspect the decision

From the repository root with Python 3.11 or later, use a fresh directory.

```sh
study=loops/pelican-swarm-benchmark/clinic-study
python3 "$study/review.py" --out "$HOME/pelican-clinic"
python3 "$study/review.py" --story 690
python3 "$study/challenge.py"
python3 "$study/appeals.py"
```

Open **clinic.html**. Start with **0690**, the previous executives’
recommendation. Both controls missed *ring* at both ends. Report restored
the ending alone. The reader chose Quiet, then saw the result on that
version and asked for another debate. The next revision had *ring* twice
at each end and nowhere inside. That passes the stated rule, which says
nothing about whether four occurrences sound right to a child.

**Compare two reviewers** lets a reader follow the evidence and reopen
either selection. The [first reading](../../loops/pelican-swarm-benchmark/clinic-study/investigator.json)
and [independent challenge](../../loops/pelican-swarm-benchmark/clinic-study/independent.json)
are pinned separately from the observations. **Ask a reviewer** saves
a question or an assessment. The [guide](../../loops/pelican-swarm-benchmark/clinic.md)
shows how to verify two new drafts and view their disagreement offline.

### The same story and debate, with one more piece of information

Reopen all 1,000 council stories at the forward vote. This keeps 100
complete manuscripts per room and three earlier edits per story. Leave
the old elections and later discussions outside the workers’ inputs.
A critic disputed the choice and asked for a check on 931 stories,
declined on 37 and gave an unclear response on 32. A defender answered
before the new edits. The [plan](../../loops/pelican-swarm-benchmark/clinic-study/plan.md)
kept three alternatives regardless of the critic’s preference.

| Before revision | Stories | Quiet passes | Twin passes | Report passes |
|---|---:|---:|---:|---:|
| Pass | 801 | 782 | 780 | 784 |
| Miss | 199 | 32 | 31 | 68 |
| All | 1,000 | 814 | 811 | 852 |

Quiet and Twin started with identical prepared inputs and disagreed on
35 results. Report appended counts on the starting manuscript. On 41
stories Report alone passed. On 11 it alone missed. The assignment,
argument and edition rules were shared across edits. The critic could
already have identified a problem. Clients ran concurrently with uncontrolled
timing and caches. There is no evidence about a reader’s enjoyment.

A second agent independently analyzed a provisional export before the
election. The final reconstruction matched all 3,000 measurements.
Among the 179 starting misses where a critic explicitly requested a check,
the three edits passed 30, 28 and 63 times respectively. On 99 missing
only the two end words they passed 9, 4 and 32 times. On 16 with just an
extra interior occurrence they passed 6, 6 and 4 times. All 16 used Luna.
This small subgroup was identified after seeing outcomes. On **0839** the
Report edit fixed the middle and lost the opening while both controls
passed. On **0289** only Report passed. This argues for measuring new
errors alongside repairs and testing timing on fresh cases by defect and
author model.

### What happened after the blind choice?

The reader got the two manuscripts in randomized order, without their
reasons or scores. Twin stayed off the ballot. A single version passed
on 68 stories. The reader chose that version on 34. Report advanced on
29 of the 53 occasions when it alone passed on the ballot. Quiet advanced
on five of the 15 with the opposite result. The vote advanced 833 passes.

The same reader now received the result on the actual winner. Reopen on
a literal miss or an explicit FIX. Each of 403 reopened stories got
another challenge, defense and whole revision before the election.

| Worker request | Newly passing | Still missing | Lost a pass | Still passing |
|---|---:|---:|---:|---:|
| FIX | 50 | 71 | 12 | 224 |
| KEEP | 1 | 2 | 0 | 0 |
| Unclear | 17 | 26 | 0 | 0 |

The check reopened 46 misses without a clear request, recovering 18.
On **0034** the reader even said KEEP. Among 236 passing stories the
reader wanted reopened, 12 lost a pass, including **0130**. Taken together,
889 passes entered the election. Both the request and the rule mattered.
Of 244 unclear requests, 107 began with FIX. Accepting a leading word
would reopen 68 more passing stories. The [alternate count](../../loops/pelican-swarm-benchmark/clinic-study/appeals.py)
names the missing turns. A first word cannot tell us whether the rest of
the answer qualified it.

### How much history survives another rule?

Every elected crew went through at least two further objections, defenses,
edits and votes. Seven crews chose a third and three went through all five.
Two still wanted another at the cap. Including the original drafts and
optional appeal, two stories reached ten rounds of revision. Each new
client received its assigned history. One supervisor assessment had 44
inputs. These are continuing worker identities with reconstructed context.

At the second vote 55 workers said SEND, seven said AGAIN and 38 responses
were unclear. Only AGAIN extended the discussion. Reading just the first
word would find nine AGAIN votes and leave 22 unclear. The supervisor
question went to 39 authors, 32 critics, 21 readers and eight defenders.
Supervisors recommended 81 texts, including nine misses, and declined
ten of the 82 passes. Each had to nominate someone. Of the 40 nominees,
four had received NO. Astra advised **0736** and Fable **0618**. Both pass.
The exercise stopped at advice. There is no new rendered book or publication.

Open **Replay the worker rules**. The [policy calculation](../../loops/pelican-swarm-benchmark/clinic-study/policies.py)
holds the recorded replies fixed up to each first missing input.

| Appeal rule with two required finalist debates | Reopenings | Passes entering election | Elections requiring new votes | Known final texts |
|---|---:|---:|---:|---:|
| Miss or FIX as run | 403 | 889 | 0 | 100 |
| Same, protect an earlier pass | 403 | 901 | 12 | 88 |
| Miss alone | 167 | 901 | 87 | 13 |
| FIX alone | 357 | 871 | 30 | 68 |
| Both required | 121 | 883 | 91 | 9 |
| Never | 0 | 833 | 97 | 3 |

Two routes deliver 901 passes. Suppressing all requests on passing texts
would save 236 debates and change 187 election texts. Protecting the last
pass instead would leave 175 of those changes in contention. We have no
evidence whether they improved the stories. Under FIX alone two winners
still have identical ballot texts but lose part of their debate. Their
next objection needs a new call even where their election can be reused.
A minimum of three instead of two with the recorded appeal rule leaves
93 crews needing new replies. The policies make that uncertainty visible.

### Where the evidence stops

The new [consumers query](../../engine/python/inference.md#which-decisions-would-need-new-evidence)
takes several independent changes through calculated inputs to the first
records needing new evidence. Its bit sets share routes in batches of 64.
The [route checks](../../loops/pelican-swarm-benchmark/clinic-study/routes.py)
matched all 2,260 distinct report inputs against the schedule. Each report
on the starting text reached only the Report edit. The one on the chosen
text could reach the reader and a later author, and also control dispatch
without being sent. Holding one election leaves other routes intact.

On the existing [Pool history](../../loops/java-formal-verification/pool-status.md),
22 choices led to three subsequent calls each, and 14 stopped at a missing
choice. The successful lookup **2-4-ask** has three consumers. Its later
summary **choice/2-4-ask** has none requiring new evidence. The distinction
also matters for the content of the reply. Of eight complete lookups where
status added information, four matched both recorded fields where both
controls missed one. Two lost agreement on the parent while retaining the
highlighted observation. The [independent script](../../loops/pelican-swarm-benchmark/clinic-study/challenge.py)
prints all eight. This is a comparison of existing evidence. No new Java
proof was attempted. The first blocker remains Luna’s unreadable lookup
on **0-5**. Resume only with separate evidence of reliable choices within
45 seconds at the intended load.

I used an installed client and a fresh local journal to run the Pool export
and two identical consumer queries reading that file. Only the second
declared the first as context. `itl inference` identified the changed
predecessor with identical outputs. The producer reaches both readers
while the earlier reader reaches only the later one. Local inventory
`fe157d33ede4d96cbe1936d18c5ec499a58c21f16d9ea7be5813308c7d11d30a`.
The wrapper does not establish what a provider received.

### Reproduction and limits

* Tested local revisions `87c02b0e102a` (engine, installed reader and bridge),
  `76a2a7287807` (dispatch and verification), `f80647d8a8be` (policy replay).
  Changed checks passed 845, 271 and 11 executions respectively. The
  [driver](../../loops/pelican-swarm-benchmark/clinic.py) at dispatch had
  SHA-256 `bc535cd099f41933a498be14d659ea0341aa71f6d7532919678035c85d790269`.
  The plan had `005c9a09ba9cc5007a267416777f47a751d952c8a4a86aeb6c591b578ee7b001`.
  Both were unchanged after the run.
* Seed 227417. All 1,000 roles made calls. One Astra and one Fable, four
  Sol and four Sonnet, 20 Terra and 20 Hydrogen, 475 Haiku and 475 Luna.
  Low effort with Codex CLI 0.179.0, Claude Code 2.1.348 and agy 1.6.0.
  Requested models are known. Only the Claude client supplied model
  identities and dollar amounts, totaling $6.37 for 4,514 calls. There is
  no reliable total spend figure.
* The run took 1,325.90 seconds, peaked at 192 concurrent calls and used
  8,391,778,304 bytes at the cgroup high water mark under a 32 GiB cap,
  no swap and an 18 CPU quota. Summed process RSS reached 31,901,560,832
  bytes and double counts shared pages. This run left memory headroom.
  Two invalid Haiku ballots succeeded on retry. The 9,529 new calls
  produced 9,527 posts with 137,055 input and retry links. First response
  at 4.71 seconds. First complete triple at 258.19 seconds. The Quiet
  and Twin requests each totaled 6,346,391 bytes, Report 6,501,119.
* The completion digest
  `23bed3aa3b24e735991eeebdc161469e7b81d54d69d72e034ed1814856d49883`
  binds both earlier runs. The [private verifier](../../loops/pelican-swarm-benchmark/clinic_check.py)
  checked 29,310 calls across the three histories in 17.19 seconds and
  produced 148,801 observations with 430,835 links. Withholding the first
  Report input stopped verification after 2,000 new calls. Restoring it
  reproduced the table and private inventory
  `f1b2411560e55c2e17592374a0e89e4358d1a22260af5aa5ae4437446012f813`.
* The [351,832 byte table](../../loops/pelican-swarm-benchmark/clinic-study/clinic.csv)
  has SHA-256 `0f954382f799bb36dfa82613ec03781550099cea0d56136d1a034c87edcd59e9`.
  With both parent tables the reader rebuilt 90,178 records and the
  unannotated page in 1.65 seconds. Public inventory
  `1483b4324c2b5df8d5d83af390ff28f0d9f02ef86395287013027ebd8097f6e8`.
  Both prior inventories remain byte-for-byte prefixes in their respective
  histories. Only the private files allow checking the original writing.
* Index load and first query took 505 ms, all report routes 4.37 ms.
  Adding the last Report to the incremental comparison took 307 µs and
  resolved the final incomplete triple. The earlier answer stayed intact
  and a fresh calculation matched. The [scale check](../../loops/pelican-swarm-benchmark/clinic-study/scale.py)
  replicated the graph 50 times to 4,508,900 nodes and 18,515,400 links
  in 6.85 seconds. One million source queries in batches of 1,000 took a
  median 0.395 ms and 95th percentile 0.516 ms per batch including
  transport and decoding. Native peak RSS was 292,444 KiB. Repetition
  tests query cost without adding behavioral evidence.
* Chromium matched 1,188 comparisons, 50 complete policies with all 1,000
  decisions apiece, both reviewer scopes and citation links. A fresh
  browser draft rechecked and reopened alongside the original. An offline
  recipient reconstructed the evidence, assessments and page from the
  small tables and reader alone.

## Should a writer look back before the next edit?

**Keep earlier debates available on demand. Give the author a short default
view and test the literal constraints before the worker election.** I would
show both manuscripts when preserving the wording and resolving a story
problem pull in different directions. A single blind preference proved
sensitive to the order of the options.

### Ask another reviewer

From the repository root with Python 3.11 or later, use a new output path.

```sh
study=loops/pelican-swarm-benchmark/council-study
python3 "$study/review.py" --out "$HOME/pelican-council"
python3 "$study/readings.py"
python3 "$study/challenge.py"
```

Open **council.html**. Select **Switched only on reversal** or **Asked to
clarify** and follow the selected turn to its inputs. **Ask a reviewer**
saves a question and a link to the same evidence. The [guide](../../loops/pelican-swarm-benchmark/council.md)
explains the two histories, the editable policies and how to return an
assessment. The [original reading](../../loops/pelican-swarm-benchmark/council-study/investigator.json)
and [independent reading](../../loops/pelican-swarm-benchmark/council-study/independent.json)
are separate from the observations. Both recheck against the same ledger.

### A different continuation of the same 1,000 stories

The [plan](../../loops/pelican-swarm-benchmark/council-study/plan.md)
predates the new calls. Reopen the previous ten rooms immediately after
each story's second edit and blind vote. This recovers all 100 stories per
room. No new author sees the old election or a supervisor's reaction.
The author decides which early argument to see before learning this
edition's word. In each room 50 stories keep their word and 50 change it.
In the second group the old word is now forbidden.

**Bare** gets the selected manuscript and its reason. **Copy** repeats
those exact starting bytes. **Recall** adds the requested objection
and defense before the same material. Of 1,000 requests, 518 were for story
logic and 452 for rhythm. The 22 explicit skips and eight unclear answers
got the short prompt all three times. All edits and later blind comparisons
were interleaved within their respective stages.

| Required word | Stories | Bare passes | Copy passes | Recall passes |
|---|---:|---:|---:|---:|
| Unchanged | 500 | 406 | 403 | 387 |
| Replaced | 500 | 416 | 418 | 395 |
| Total | 1,000 | 822 | 821 | 782 |

Each pass means twelve nonempty spreads, the required word at both ends
and nowhere else, and no forbidden word. The short attempts disagreed on
67 stories despite the one-pass difference in totals. Both short attempts
passed where Recall missed on 58 stories. The reverse occurred on 18.
These measurements cannot settle which story is better.

**Did the earlier debate bring back the forbidden word?** All seven Recall
texts containing it came from manuscripts that already contained it.
All seven also missed the new opening word. On **0097** the worker even
skipped retrieval. Removing the forbidden-word check repairs zero of these
scores. A more general problem was the opening, missing on 179 Recall edits
and 140 Bare edits across both editions.

An [independent reviewer](../../loops/pelican-swarm-benchmark/council-study/challenge.md)
examined a tempting policy of reopening only after an earlier loss. On
**0175** the selected second edit lost the end word, which both short
revisions restored. Recall missed. On **0503** the previous edit still
passed and only Recall preserved the ending. Across the 171 explicit
requests where Bare missed, Copy repaired 33 and Recall repaired 36.
Only 18 repairs overlapped. Try randomizing the next step on actual
failures. The current authors never saw these checks.

### How stable is a worker vote?

Readers compared Bare and Recall three times, with no reasons or source
labels. Copy stayed off the ballot. Each story kept the same reader.
On 135 identical text pairs the original vote always chose position one.
On the other 865 pairs reversing the order switched the chosen manuscript
on 311 of 864 readable comparisons. Repeating the original order switched
it on 149 of 865. One reversed ballot was unclear.

Among 864 complete triples, 475 picked a consistent manuscript and 240
picked a consistent position. Of the latter, 183 always chose the first
position and 57 always chose the second. **0002** switched only when the
order changed. **0001** switched even on the unchanged repeat. A
consistent position alone cannot tell us why the reader chose it.

The original votes advanced 801 passes. Keeping the passing alternative
whenever the chosen version missed would have advanced 858, changing
57 manuscripts in 44 elections. Reversing the order alone changed 446
source selections, including the 135 identical pairs. The 311 actual
changes of text span 97 elections. The [72 policies](../../loops/pelican-swarm-benchmark/council_policy.py)
hold recorded replies fixed and stop before the election. They cannot
supply new worker preferences or executive recommendations.

### Where did the supervisor enter?

The workers elected one manuscript from each group of ten. On those 100
threads the critic had both alternatives, all three readings, the selected
manuscript and the seven earlier entries. The defender had the objection
as well. The author had both arguments. Each worker vote followed a whole
new manuscript. The reader could extend the discussion after revision five.

There were 100 fourth and fifth revisions, twelve sixth, six seventh,
three eighth and two ninth. Both ninth votes asked for another debate
at the cap. Eleven ambiguous decisions triggered a clarification turn.
Six clarified to SEND, five remained unresolved and none extended debate.
That separates a confirmed preference from a fallback even where dispatch
did not change. This was a fresh branch, so it cannot resolve the nineteen
qualified votes in the earlier run.

Only after the workers finished did 40 supervisors see the candidates.
They asked 93 authors and seven defenders a question, then judged 64
ready and 36 unready. Each desk still nominated one. The eight heads
selected from the nominations, challenged another department and
answered the challenge to their own choice. Executives made two separate
recommendations. These are editorial decisions on short manuscripts.
There is no new illustrated book or evaluation by families.

On **0244** the fourth edit lost the closing *hush*. The fifth restored
it. The worker requested another debate on every vote, even after the
ninth edit. The supervisor questioned the author, judged the story ready
and nominated it. **0441** also went through repeated debate, yet no
spread's case-folded word sequence changed from the fourth through the
seventh revision relative to its predecessor. A clarification stayed
unresolved, the supervisor questioned the defender and judged it ready.

Both executives recommended **0690**. The author asked to reopen the
argument about story logic. All three readings picked Bare. The two
later edits each changed one spread position. A clarification confirmed
SEND. The supervisor accepted the author's response. No recorded
manuscript in this branch had *ring* at either end. Even a policy protecting
the only passing alternative would miss this case. It needs a fresh edit.

Of 64 judgments of readiness, 25 still missed the echo. Seven of the 36
unready stories reached department heads and **0193** went to the executives.
Workers changed at least one spread position on 77 fourth edits and 76 fifth
edits. Of the 23 edits after that, 15 changed positions but none changed
the pass flag. Neither an unchanged check nor agreement between executives
settles what the debate achieved.

### What traveled with the decision?

Use the matching `itl` on PATH.

```sh
python3 "$study/inputs.py"
python3 "$study/scale.py" itl
```

The [Rust alignment](../../engine/src/inference.rs) preserves each occurrence
of a direct dependency. Even the second copy of a chosen manuscript in a
critic's prompt matched a separate position on the supervisor's side in all
100 cases. Reversing order moved both source IDs in every blind comparison,
even on the 135 pairs where the actual prepared bytes stayed identical.
An ID, a position and a string answer different questions.

The [Python reader](../../engine/python/inference.md#compare-a-change-with-an-unchanged-repeat)
counts all three readings on an explicit key. On the [existing Commons Pool
history](../../loops/java-formal-verification/pool-status.md), 16 verdict
recommendations matched across all conditions, six differed and 14 stayed
unresolved. On **2-4** the selected record gave refuted, a repeat gave open
and the extra status information also gave open. Alignment puts the new
status record at position two, counting from zero. The repeat already
showed the changed answer. No new Java proof was attempted. The original
blocker remains an unreadable Luna lookup on **0-5**. Retry only after
independent evidence of reliable choices within 45 seconds at the target load.

In an ordinary session I used `itl run` to record the Pool export and two
identical alignment commands reading it. Only the second command declared
the first as its conversation predecessor. `itl inference` reported the
changed context and identical output. The new command aligned the file
producer from position zero to one and showed the added predecessor at zero.
The local export hash was
`0f882a1ec023da9b91d6bfc85a9ae6b7ff5e77078a49b95e4e36086c7ad26937`.
The wrapper cannot infer the provider prompt.

### Measurements and evidence

* Tested local revisions `af5d9b4099c8` for the engine and installed client,
  `d9313679ffdf` for the studio and verifier and `b153091271f4` for
  interactive replay. Changed checks passed 838, 275 and five executions
  respectively. Seed 731625. The driver digest at dispatch and after commit
  was `1c22caa9eb507d21bb69877bb7d1ca28155582bae611664657654301f6cc85a8`.
* All 1,000 seats made calls. The requested models were 475 Haiku and 475
  Luna workers, 20 Terra and 20 Hydrogen supervisors, four Sol and four
  Sonnet heads and one Astra and one Fable executive. Low effort, Codex CLI
  0.179.0, Claude Code 2.1.348 and agy 1.6.0. A seat means an assigned role
  with history supplied anew on each turn. Model identity is client-reported
  only where available. No claim of provider isolation or receipt.
* The continuation took 1,189.66 seconds with a 32 GiB limit, zero swap,
  18 CPU quota and 192 peak simultaneous calls. The cgroup reached
  7,759,003,648 bytes. Summing process RSS gave 31,730,429,952 bytes and
  counts shared pages repeatedly. The machine did not approach its memory
  limit. One Haiku election response failed to parse and the scheduled
  retry succeeded. In total 8,370 new calls yielded 8,369 posts with
  36,021 input and retry links. The longest assessment had 39 inputs.
  Only 4,030 calls reported dollar amounts. Their sum of $3.73 cannot
  estimate the cost of the other providers.
* First response at about 4.55 seconds, first complete set of three edits
  at 135.92 seconds from first dispatch. Each set of 1,000 short starting
  prompts took 2,657,946 bytes, Recall 3,184,971. The completion lock
  `ecee404da72e77e0aae605b5dc8a8bd64394f1aa03511a267ad9361cd1cd2f2d`
  binds the parent. The [verifier](../../loops/pelican-swarm-benchmark/council_check.py)
  checked both runs in 11.26 seconds and produced a combined history of
  98,901 observations and 214,384 links, hash
  `496cece20bcc1366a30a93f5cf5b01b69314980d7b1e7b640ee5f73ecf9f37da`.
  Withholding a Recall client file at the read boundary stopped verification
  after 1,008 new events. Restoring access reproduced the hash and table.
* The [new table](../../loops/pelican-swarm-benchmark/council-study/council.csv)
  is 273,892 bytes with digest
  `1a6c45ea459faf991563d56d6c9a9528e07e45128d0f045503a46715d4703d36`.
  It pins the [first table](../../loops/pelican-swarm-benchmark/room-study/posts.csv).
  Rebuilding the 59,337 public records and page took 0.87 seconds in the reader.
  Inventory `17775574117915d27307493ff3abded36bc17f00faf1337c9f8f06c8f4558f98`.
  Only the private verifier can check the text. All 3,000 rows of the
  independent reviewer's early edit projection matched the final measurements.
* Loading the native index and answering the first comparison took 252 ms.
  Adding the final ballot and updating the joint counts took 175 µs,
  reducing unresolved triples from two to one. The earlier answer remained
  unchanged and the final answer matched a fresh pass. A separate scale
  check repeated the graph 80 times. Loading 4,746,960 nodes and 14,350,960
  links took 5.34 seconds including encoding. One million comparisons in
  batches of 1,000 took a median 0.96 ms and a 95th percentile 1.65 ms per
  batch including transport and decoding. Native peak RSS was 219,936 KiB.
  Graph copies add no model observations.
* Chromium matched 495 filtered comparisons and all 72 policy totals
  against Python. The selected 1,000 sources, affected elections, navigation,
  small screens and an exported assessment also checked out. An isolated
  recipient with no accounts rechecked the tables, assessments, policy
  replay, page and ledger. The local text-free archive is 1,997,970 bytes,
  SHA-256 `c509ea45bcf94ab3d3b91d2b4afc292a452feb21f727c3a385586cb41a69547c`.

## Where did the writing room stop debating?

**Keep the full debate available. Give the next editor a short working view and
a way to call back an earlier objection.** Test that retrieval option before
adopting it. Keep a passing first edit available when a later version breaks
a requirement. A worker vote is evidence about a worker’s preference. It is
a poor substitute for enforcing a literal condition.

### Try the decision

From the repository root with Python 3.11 or later and a fresh output folder, run

```sh
study=loops/pelican-swarm-benchmark/room-study
python3 "$study/review.py" --out "$HOME/pelican-rooms"
python3 "$study/challenge.py"
```

Open **room.html** locally. The [guide](../../loops/pelican-swarm-benchmark/rooms.md)
walks through a debate, a changed filter, a policy replay and a question to a
reviewer. Choose **Ask a reviewer** to save a link fragment or draft an assessment
for the pinned inventory. The 900 stories that went no further are still available.
All pages work without account access. The portable copy withholds the writing.
The private page also shows the story at each step and the competing arguments.

### Ten rooms, 100 stories each

The [schedule](../../loops/pelican-swarm-benchmark/rooms.py) gave each room a
different theme. Each author drafted a complete twelve-spread text with an assigned
word to appear on the first and last spreads only. Each thread had a challenger,
a defender and its original author. They argued over story logic before the first
edit and rhythm before the second. A fourth worker saw the three second edits
in a randomized order, with the explanations removed. Worker editors then picked
ten of the 100 stories in each room.

All 100 shortlisted stories went through two more debates on drawable action and
emotional payoff. The workers kept 24 for a fifth debate on predictability and
12 for a sixth on the relationship between opening and ending. Seven still asked
to continue at the limit. Only after all those choices did supervisors receive
candidate histories. They questioned one participant per story and assessed
readiness before nomination. Heads challenged one another's choices. Executives
made separate recommendations from the same eight stories.

Each invocation starts fresh, with the ordered fields the studio selects from
the thread. There is no persistent provider conversation in the protocol.
A seat is a role with explicit, branch-specific history. An earlier placement,
cached tokens, provider isolation and exactly what reached the model remain
outside the evidence. The experiment produced manuscript candidates. It measured
neither illustration quality nor caregiver preferences.

### Did a shorter exchange work?

The [measurement plan](../../loops/pelican-swarm-benchmark/room-study/plan.md)
was recorded during round one before counting results. Compare second edits
within each story. Full sees the initial manuscript, first objection, defense,
first edit, new objection and new defense. Short sees only the last three.
Repeat starts with the exact same prepared bytes as Full. All three carry the
same assignment and echo instruction. Their dispatch order was shuffled.

| Author | Stories | Draft | First edit | Full | Short | Repeat |
|---|---:|---:|---:|---:|---:|---:|
| Haiku | 497 | 459 | 463 | 463 | 467 | 461 |
| Luna | 503 | 238 | 309 | 298 | 328 | 304 |
| Total | 1,000 | 697 | 772 | 761 | 795 | 765 |

The entries count passes on the twelve-spread echo check. Five authors took a
second story in each room. The 475 seats of each model therefore wrote different
numbers of drafts. Short alone passed against Full in 43 cases and lost in nine.
Both full attempts missed while Short passed in 32 cases. The reverse happened
in nine. Full and Repeat disagreed 24 times, ten passes exclusive to Full and
fourteen exclusive to Repeat. The service and timing were uncontrolled.
No single flip identifies its cause.

### Read one actual thread

Search for **0637**. Its author had missed *ring* on the first draft and every
edit before selection. Round three changed three spread positions and restored
the echo. The fourth vote requested another round. A supervisor questioned the
critic and approved the fifth revision. Fable chose this manuscript. Astra chose
**0356**, where the opening still lacked *roll* despite changing eight positions
in the fourth round. Both had been marked ready.

On **0173** the worker asked for more even on the sixth round. That edit left
every spread's word sequence intact. The supervisor questioned the author and
voted NO. Across the 100 finalists, round three changed at least one position
on 69 stories and round four on 74. The fifth and sixth rounds changed 22 of 24
and nine of twelve respectively. The checker compares case-folded word sequences
in corresponding positions. A single insertion can shift many positions.

The 40 supervisors questioned 87 challengers, twelve authors and one defender.
Of 67 final SEND votes, supervisors marked 32 unready. All seven final AGAIN
votes at the six-round limit received NO. Of the 46 ready stories, 14 still
missed the echo check. These decisions have different criteria. Nine unready
stories nevertheless advanced to department review and one, **0908**, to the
executives. Each desk had to nominate one story.

### Two decisions we could change

**How does a worker request another round?** In rounds four and five, 24 and
twelve exact AGAIN votes respectively extended the debate. Another 17 and two
began with AGAIN but contained other text. They fell through to supervision.
On **0085** the worker’s fourth vote began that way. The supervisor questioned
the author, voted NO and still nominated the manuscript. On **0829** a similar
fifth vote preceded YES on a 13-spread story that reached the executives.
Select **AGAIN with extra text ended debate**. A different parser would schedule
19 new challenges. We cannot answer them from this history. Test a clarification
turn before giving any initial word the force of a decision.

**What should we freeze?** The worker ballot and the first edit each produced
772 passes. Following the vote fixed 18 misses and lost 18 passes. The
[independent reviewer](../../loops/pelican-swarm-benchmark/room-study/independent.json)
[specified a different selection](../../loops/pelican-swarm-benchmark/room-study/challenge.md)
before seeing the edits. Of 78 first edits that fixed misses, the vote lost
eleven repairs. Nine of those ballots included a passing alternative. On **0013**
Full dropped the opening *hop*, Repeat preserved it on the same prompt and
the worker chose Full. On **0107** Short lost an entire spread.

The vote asked which book a family might want to reread. Across all three options
the workers picked a miss over an available pass 35 times. Workers chose the first
option 497 times. All 137 triples of identical stories went to the first position.
When all three texts differed, it won 243 of 635. Counterbalance a fresh ballot
on distinct texts before drawing conclusions about preference.

| Observed paths reused through the second edit | Passes | Calls | Earlier messages |
|---|---:|---:|---:|
| Always take the blind choice | 772 | 10,001 | 33,005 |
| Always use Short | 795 | 7,001 | 18,005 |
| Keep a passing first edit, use the ballot on misses | 790 | 5,368 | 12,156 |
| Keep a passing first edit, use Short on misses | 810 | 4,684 | 8,736 |
| Also stop at a passing draft, use Short for remaining misses after revision | 812 | 2,584 | 4,518 |

**Replay a policy** recombines recorded replies and counts repeated inputs and
retries. It assumes the same answers would be available in isolation. None of the
40 policies simulates an election on a changed selection. I would keep later
creative work alongside the last passing version and offer reviewers the choice.
Ask independent readers to compare continuity and appeal before taking an early
stop for two additional literal passes.

### What reached a worker and what reached the checker?

On **0055** Short restored *hop* at the opening and changed all twelve spread
positions. It also used a pair of words from the first debate, absent from the
initial draft and all three messages it received. The blind reader chose Full,
which still missed the opening. The [investigator](../../loops/pelican-swarm-benchmark/room-study/investigator.json)
wants to keep the arguments retrievable even on the shorter path.

With the matching binary on PATH, run these two checks.

```sh
python3 "$study/frontier.py"
python3 "$study/scale.py" itl
```

The new [input query](../../engine/python/inference.md#which-earlier-results-fed-each-request)
walks backward through calculations to the nearest worker result or other
boundary. It checks up to 64 targets together. On story 0055, compare
`prompt/short-54` with `short-54`. The first objection reaches the second
record through an offline count. Only the previous edit, current objection
and reply appear as message sources on the short prompt. Counting matches
without checking this boundary could turn a coincidence into apparent access.
Of 34 stories with a match in Short, twelve matched only across a spread
break. In Full 45 matched, 34 within a spread, and in Repeat 41 and 30.
A match cannot show that the earlier idea survived.

The same script reopens the [Commons Pool trial](../../loops/java-formal-verification/pool-status.md).
Of 108 decision slots, 42 stay gaps. In fourteen of 22 complete triples the
selected path already had a route to registration without another model
decision. Eight gained one through the status projection. Holding that
projection cuts the new route on all eight. On **0-1** the two refuted
readings became open when status was added. On **3-2** the two open readings
became established, an unjustified strengthening. An additional input can
invite either move. This uses the saved partial history and leaves the earlier
Java proof blocked. No retry was made.

For an ordinary local comparison I recorded a Pool export and two queries
against its verified file with `itl run`. Only the second query also named
the first as its conversation predecessor. `itl inference` reported a shared
file producer, a changed predecessor and identical output bytes. The Python
frontier on the two wrapper records returned one and two inputs respectively.
The exported history digest is
`e063706ac30411ca37355b0b8ec0c256c5fbc2c7a6b2ef25c1f8b3f875c6fc38`.

### Evidence and limits

* Tested local revisions `ae0d306a03de` (native and installed reader),
  `53e8d7c4d09d` (studio and verifier), `4b7c6665de4b` (changes and replay),
  `6db0f0c51b1d` (ballot identities) and `94a358b21901` (vote interpretation).
  The live schedule was hashed at dispatch and matches the committed file
  `85d82c8c5eb3d2231e3a1b2b9127311b03de4e0e85c6b7721dcc3da3c569d91d`.
  Changed runs passed 828, 269, five, six and seven checks respectively.
* Seed 315879, 1,000 active seats, 475 Haiku and 475 Luna workers,
  20 Terra and 20 Hydrogen supervisors, four Sol and four Sonnet heads,
  one Astra and one Fable executive. Requested models, low effort, Codex CLI
  0.179.0, Claude Code 2.1.348 and agy 1.6.0. One Luna timeout on the second
  defense of story 0981 recovered on the scheduled retry. All 11,410 posts
  completed in 11,411 attempts. Of those attempts 11,045 preceded any supervisor.
  The longest worker assignment had 27 posts. Prepared inputs carried 50,549
  earlier contributions, up to 25 per request, plus one retry link.
* Elapsed 1,479.46 seconds. The first reply completed 5.82 seconds after the
  first start. The Linux scope limited memory to 32 GiB, swap to zero and CPU to
  18 cores. Peak concurrent calls 192. The highest observed cgroup memory peak
  was 7,741,513,728 bytes (7.21 GiB). Summing process RSS reached 31,527,161,856
  bytes and can count shared pages repeatedly. The run did not exhaust memory.
  The launcher shell exited during the first test run. The original scoped driver
  continued to completion. The interrupted test run was repeated in isolation.
* Client usage covered 11,410 replies. Reported totals were 11,585,717 input,
  56,542,532 cached and 8,994,673 output tokens in the adapter's separate fields.
  USD coverage was 5,513 calls, so no full price is inferred. The event log used
  16,748,233 bytes. The saved input and answer files used 44,143,139 bytes.
  The private completion pin is
  `6adb01fe2541ee1e08f5163940813e2ac51d94077d68b5d3fb1ca997f952704f`.
* Checking all attempts and extracting counts took 5.29 seconds. Withholding
  the first objection input stopped checking after 1,000 drafts. Restoring
  access reproduced 57,053 private observations and 120,820 links at
  `7c577386f60829ba5917f33854aead6da86da064ebf6eaed9dfb0d397605dc95`.
  The live reader kept two possibly clipped drafts unresolved. The full
  responses showed both missed and 958 drafts had twelve nonempty spreads.
* [Public table](../../loops/pelican-swarm-benchmark/room-study/posts.csv)
  `dcedf76220d8867d20afbb283d949da578264b355c04950169f4a16a23533f5a`
  is 475,602 bytes. Rebuilding the page and inventory took 0.47 seconds
  in process. The 34,230 observations and 99,880 links occupy 15,793,328 bytes
  at `e382f67e32970f39dee6d0a5d925df92d64f44eea5e852598fee33195d053494`.
  The two assessments replay against this inventory.
  Neither reviewer authorized a policy. A clean extracted copy reproduced
  both returns, page, history and 40 policies. Chromium matched Python on
  198 comparisons, all policy totals and both full policy exports tested.
* Building the native index from the public inventory and requesting the first
  answer took 115 ms. Checking all 11,410 prepared source lists took 18.55 ms
  for the batch query. Appending the last Short measurement to the running
  comparison and updating counts took 149 microseconds. The answer matched
  full recalculation and the prior answer retained one unresolved case.
  Changing three early contributions on story 0001 stopped at the next objection,
  reply and all three second edits.
* The scale check repeated the graph 180 times. Loading 6,161,400 observations
  and 17,978,400 edges including encoding took 6.50 seconds. Over 180,000
  requests in batches of 1,000, median query time per batch was 1.67 ms
  and p95 was 3.25 ms including transport. Peak native RSS 272,112 KiB.
  The copies contributed no new model observations.

## Is a peer enough when a rule changes?

**Hand the writer the current rule.** Retain the option to check a line and ask for
a revision. Treat old guidance as historical context. This recommendation concerns
one literal production requirement. The experiment never scored the story.

An earlier sample from the same roundtable elicited [opposite readings of identical prompts](#does-it-matter-when-you-offer-evidence).
Here the required and forbidden words were known before dispatch. A reviewer could
change the stage, sample or handoff while keeping a check independent of the agents'
opinions. Half the rules stayed the same. Half exchanged the two words.

### Open this investigation

From the repository root with Python 3.11+ and a fresh output directory, run

```sh
study=loops/pelican-swarm-benchmark/edition-study
python3 "$study/review.py" --out "$HOME/pelican-editions"
python3 "$study/challenge.py" --changed fresh --stable carry --stop draft
python3 "$study/java.py"
```

Open `edition.html` locally. Use **Ask a reviewer** to save a question, link to the
same comparison or prepare a draft for the [reviewer return](../../engine/python/inference.md#compare-two-reviewers).
The first command checks both submitted readings and writes the inventory, discussion,
page and policy counts. Choose **Pitches outside the sample** to see all 760 omitted pitches.

### A claim with a check

[Seed 912631](../../loops/pelican-swarm-benchmark/edition-study/plan.md) sampled 190 distinct
pitches from the roundtable. For each pitch, a new Haiku and a new Luna writer tried each
of five handoffs. The two optional offers differ only in the record label.
Each lookup took a separate turn. The author of the draft received the same starting
prompt as **Both cards** on a read, **Old only** on a skip. The lookup answer never
entered that prompt. Scope includes all 1,900 drafted lines.

| Writer | Read “file 2” | Read named card |
|---|---:|---:|
| Haiku | 0/190 | 12/190 |
| Luna | 20/190 | 55/190 |

| Rule and writer | Old only | Offer file 2 | Offer named card | Both cards | Current only |
|---|---:|---:|---:|---:|---:|
| Swapped · Haiku | 0 | 0 | 8 | 95 | 94 |
| Swapped · Luna | 0 | 10 | 23 | 85 | 88 |
| Unchanged · Haiku | 92 | 95 | 93 | 93 | 94 |
| Unchanged · Luna | 53 | 53 | 63 | 87 | 84 |

Each cell counts first lines passing the whole-word check out of 95. A pass needs at least
one required word and zero forbidden words in the choice alone. A peer of the opposite
model checked each line with the current rule and no author justification. RETURN sent
one task with the draft, both original inputs, the current rule and peer feedback.
The peer returned 685 misses and accepted five. Repairs fixed 663. All 121 already
compliant lines sent back still passed. The total went from 1,210 to 1,873 passes.

### See what the totals hide

Start with **Luna on pitch-031**. The word *zip* stayed in force. A reader opened
the named record and the draft omitted the word. Automatic delivery prepared the
same drafting prompt and the word appeared. The peer asked for a correction on the
first path and both final lines passed. Across the 380 named offers, a fixed reading
with the same prepared prompt had a different initial result 33 times. Nine involved
an actual read. For “file 2” the corresponding overall count was 37. A name made
the option much more likely to be opened in this sample. The cases do not establish
that opening it improved any individual line.

Among 95 unchanged cases, Luna omitted **both** words 42 times on the old rule alone.
It passed 53 times on that path, 87 with both rules and 84 with only the current
rule. Even a fact that stays true can become harder to use when labeled as old.
The label, prompt length and repetition are confounded. Repeat the unchanged task
with just the edition label varied and retain an exact repeat.

| Handoff | First passes | Revisions | Final passes | Calls through repair |
|---|---:|---:|---:|---:|
| Old only | 145 | 256 | 372 | 1,016 |
| Offer file 2 | 158 | 235 | 376 | 1,375 |
| Offer named card | 187 | 214 | 372 | 1,354 |
| Both cards | 360 | 51 | 376 | 811 |
| Current only | 360 | 50 | 377 | 810 |

One recommendation from the [initial reading](../../loops/pelican-swarm-benchmark/edition-study/investigator.json)
was to supply current wording at drafting time. An [independent reviewer](../../loops/pelican-swarm-benchmark/edition-study/independent.json)
froze a [different selection](../../loops/pelican-swarm-benchmark/edition-study/challenge.md) before
opening results. Old advice followed by peer review beat automatic delivery of both rules
without review in 19 cases and lost in seven. In the browser choose **Old only** and
**Both cards** and select **A final pass · B draft miss**. On **228** Luna repaired
the old-only line. The line with both rules still omitted *roll* after revision.
On **222** Luna's repair of the old-only draft missed *swish* and the both-card line
passed on the first try.

**Replay a handoff policy** starts with the independent reader's proposed switch.
Keep the old handoff when the words stay the same and supply just the current card
when they swap. With peer review this yields 375 passes in 849 calls. Using only
the current card everywhere yields 377 in 810 calls. The second reader dropped the
switch. A difference of two passes needs more trials. The simpler baseline also
removes the need to recognize a change. All 50 combinations select complete observed
paths through the chosen stop. They omit the effect on later desk and executive work.

Of 50 returns under current-only delivery, 31 already passed the literal test.
Try a deterministic word check beside a peer on new material and randomize which
one can request a revision. Give both the same repair budget. Include an independent
continuity check that a literal rule cannot settle. Keep a path for disagreement.
No factory dispatch, book or publication policy changed here.

### Follow the same input on different paths

The [native handoff query](../../engine/python/inference.md#could-this-information-also-arrive-another-way)
keeps one shortest path through a handoff and one around it, when both exist.
The comparison of ordinary journal attempts now shows an example of a changed route
even when every input ID is shared. In a separate local recording I wrapped the same
offline Java comparison twice, declaring the same prior invocation with `--context-from`
then `--uses`. The reports had identical bytes. `itl inference` distinguished conversation
and independent context. The wrapper could not observe what influenced either attempt.

With a matching `itl` on PATH, run

```sh
python3 "$study/routes.py"
python3 "$study/scale.py"
```

In the Pelican check the peer always received the current card. It was also a recorded
dependency of the draft on 847 occasions. The other 1,053 reached the check only around
the draft. Treating every ancestor of a check as an input to the writer would hide the
difference. The public links follow the experiment protocol and checked counts. The
private reader also compares the task hash and exact handoffs against each client input.

For Commons Pool, follow `0-2-status` through `0-2-ask`. Diagnostic 26 is upstream both
through the menu and separately. The status extract reaches the decision only around
that lookup. It is absent from the original reading and its repeat. Both earlier readings
matched the observation and the open parent. With status the parent answer no longer
matched. On `0-1-ask` the additional information coincided with a correction.

The [alternative Java selection](../../loops/pelican-swarm-benchmark/edition-study/java.py)
uses the status reading only for diagnostics where the worker asked for replay.
Five attachments gave 21 of 22 usable readings matching both recorded fields, compared
with 18 on the selected source, 16 on its exact repeat and 19 with eight attachments.
This selector was fitted to the same cases. Test it on a different family before
adopting it. All 14 gaps in the [earlier incomplete comparison](../../loops/java-formal-verification/pool-status.md)
remain. No live Java retry was made.

### Run and verification record

- Tested native and installed client at `eaa11e13b238cc0037146664c4871c3c42d750d8`.
  All 820 checks across 50 changed targets passed. The schedule and verifier at
  `0db337b7b85865d8c1c2c43fe75e01721c8169a9` passed 266 checks across nine targets.
  The eight source digests in the live contract matched the checkout. The final
  review and policy replay passed 12 checks across three targets. See the
  [commands](../../loops/pelican-swarm-benchmark/edition.md) for the new study.
- Live 18 December 2026. Two Astra and two Fable executives, eight Sol and eight
  Sonnet heads, 40 Terra and 40 Hydrogen supervisors, 950 Haiku and 950 Luna workers.
  2,000 logical participants, 5,722 successful calls without retries, 13,900 ordered
  handoffs. All 80 supervisors asked a question and received an answer, 47 from writers
  and 33 from peers. They inspected 24 of the 27 final misses. Four of those misses
  received a closing yes and two an unclear mark. Each executive made 25 turns with
  case notes, objections and another executive's proposals. CLI invocations started
  fresh each time. Agents shared accounts and services. Provider-side isolation,
  exact requests and all effective model versions remain unobserved.
- 899.20 seconds under a 64 GiB cgroup ceiling, no swap, 18 CPU equivalents,
  192 concurrent workers at peak. Observed cgroup peak 7,814,496,256 bytes
  (7.28 GiB). Summing process resident sizes reached 31,793,168,384 bytes and
  counts shared pages repeatedly. This run left memory headroom. No saturation
  claim. Recorded input and output counters summed to 5,078,608 and 2,212,107
  across clients with different cache accounting. Only 2,773 calls reported
  dollars, so total cost remains unknown.
- Private completion SHA-256 `70799e11855f9fc9156e9eafa3d1d82485c261a00179359d4f6784b1522497b2`
  over the original roundtable lock `578a6162a7c04ba55192db94fb0e0cfe4db0af03437d8af108504502b5c799bf`.
  Private history `b3c719669c7a9c854ec9f0a3f774c7b0c85467066db4a05766ded721d2bd00de`
  contains 80,610 observations, 167,682 links and 53,125,629 bytes. Verification
  including the counts export took 4.83 seconds. Withholding the Luna repair input
  for pitch 586 on the old-only path from a spare copy blocked export. Restoring it
  reproduced the counts, private history and page byte for byte.
- The [55,274-byte table](../../loops/pelican-swarm-benchmark/edition-study/lines.csv)
  SHA-256 `c6f7f8f2eefbbe2f45c0b52a23cb0c39aabd0e1d989eb3adcdf0e117a5e9e9dd`
  produced 13,506 observations, 27,475 links and 6,446,571 bytes in 0.12 seconds.
  Inventory `6b2d2dbebd35f6c07fa555cd15aa08e11615f20fb5f876ae317d7328de0a610f`.
  The shareable review is limited to counts, categories and inferred schedule links.
  The two verified reviewer returns are `cc04b258c123e212ca662467c7c0f5c1d116b14f0de31697875a59827db838a7`
  and `6794112f792bb36a6854a992ce26c736288d706d392a0c6054bad821eb55fc2d`.
  A fresh extraction with an empty home and isolated Python repeated both analyses,
  the Java transfer and all four generated outputs. Chromium matched the Python
  reader on 40 ordered comparisons, 50 policy totals and 380 exported default choices.
  A full draft, a filtered draft and a citation to an omission verified.
- Streaming the public inventory produced the first resolved named versus push
  comparison at row 6,097 in 55 ms. On 1,900 outcome rows, append and direction
  counts took 31 µs median and 69 µs p95. Reopening before the last push reading
  left one unresolved pair. Adding it and the remaining observations matched a full
  calculation at the same head with the earlier answer unchanged. The new route
  query checked every peer against its own draft in both inventories. Private
  first sync and query took 319 ms and p95 across 1,900 queries was 77 µs.
- [Capacity check](../../loops/pelican-swarm-benchmark/edition-study/scale.py) under 1 GiB.
  Append 800 independently numbered copies of the public dependency graph, preserving
  its links. First graph and answer 9.4 ms, 10,804,800 observations and 17,572,000
  dependency links loaded in 4.50 seconds including encoding. The earlier head still
  matched. 9,500 checked queries at full size took 30 µs median and 38 µs p95
  including transport and decoding. Native peak 305,732 KiB. Repeated observations
  test the index only. They supply no additional evidence about model behavior.

## Does it matter when you offer evidence?

**Try Luna on pitch 161.** The reviewer asked for the peer's reason. It found the action
in the rewrite but said a condition was lost. Another Luna reader received the same scoring
prompt automatically and said the condition survived. On **165** the automatic and requested
author readings agreed on yes, while the combined offer and no-reason readings both said no.
On **009** the decision changed even though nobody requested anything.

**Make the choice explicit when studying what a worker seeks.** Keep a one-step scoring
path available. Asking first doubled the number of calls and produced 101 requests where
a combined offer elicited zero. Of 117 opposite verdicts between the policies, 91 involved
no extra reason on either side. No independent check establishes which readings were right.

### Open a saved review

Use Python 3.11+ in the repository root. The first command below that runs Python checks
the two score tables, replays both reviewer returns and writes a self-contained browser
page, a ledger, a discussion and the eight panel selections. All work offline.

```sh
study=loops/pelican-swarm-benchmark/access-study
python3 "$study/reselect.py" --out "$HOME/pelican-access-review"
python3 "$study/challenge.py"
python3 loops/java-formal-verification/pool_status.py
```

Use a fresh output directory. Open `access.html` there. Choose **Luna**, find `pitch-161`
and click **Compare with Always peer**. Reset and try **Verdict differs on matched prompt**.
Select **Outside sample** to see all 570 omitted pitches. **Ask about this case** saves a
question with the case reference or a draft another reader can check. See the
[review guide](../../loops/pelican-swarm-benchmark/access.md) for the codebook and the
[origin comparison](../../engine/python/inference.md#which-inputs-differ) for the paths.

The [investigator](../../loops/pelican-swarm-benchmark/access-study/investigator.json) asks
which reason reached the scoring step. An [independent reader](../../loops/pelican-swarm-benchmark/access-study/independent.json)
asks what a simpler policy could uncover. The reader froze a [challenge](../../loops/pelican-swarm-benchmark/access-study/challenge.md)
before seeing any scores. Both drafts name the same inventory. Its public source is a table
of choices and scores. The private prompts and returned explanations stay with the operator.
A different inventory now rejects these drafts even if every case ID still exists.

### What the 4,000 agents did

[Seed 594782](../../loops/pelican-swarm-benchmark/access-study/plan.md) selected 380 of 950
roundtable rewrites without replacement. Each had one fresh reader per policy and requested
model. The roster comprised 4 Astra and 4 Fable executives, 16 Sol and 16 Sonnet heads,
80 Terra and 80 Hydrogen supervisors, 1,900 Haiku and 1,900 Luna workers. All 160 supervisors
routed a question to a reader and received an answer. They questioned 78 combined-offer
readings and 82 separate-choice readings. Three closing judgments remained unclear. Each
executive had 25 turns with shared notes, department objections and other executives' proposals.

| Reader | Offered while scoring | Separate peer | Separate author | Separate skip | Unrecognized choice |
|---|---:|---:|---:|---:|---:|
| Haiku | 380 direct ratings | 0 | 6 | 347 | 27 |
| Luna | 380 direct ratings | 62 | 33 | 285 | 0 |

Each menu order appeared 190 times per model per policy. Of Luna's 62 peer requests,
51 came when peer was second. Position varied across pitches, so a repeat should reverse
the order on each pitch. The separate arm used 1,520 calls for 760 scores. Each other arm
used 760. Unrecognized separate choices proceeded without an additional reason.
The comparison also changed instructions, number of turns and timing. Shared accounts,
caches and service-side state could affect separate invocations.

| First reading → second reading | Both yes | Both no | Yes to no | No to yes | Unresolved |
|---|---:|---:|---:|---:|---:|
| Offer while rating → ask first | 530 | 66 | 34 | 83 | 47 |
| No reason → always peer | 608 | 41 | 24 | 48 | 39 |
| No reason → always author | 577 | 59 | 45 | 33 | 46 |
| Always peer → always author | 593 | 44 | 53 | 23 | 47 |
| Matching preset → ask first | 583 | 61 | 44 | 36 | 36 |

In the last row each choice selects the fixed arm with the same initial scoring input.
**80 opposite verdicts on identical bytes** include 18 where the reader explicitly chose a
reason. The same comparison had 68 pairs where the condition mark changed between resolved
values while the overall verdict stayed the same. The two models share the same underlying
pitches. Counts describe this trial and give no estimate of a causal effect.

### Challenge the review queue

On 74 pitch-model pairs, all fixed verdicts resolved and just one of the two reasons had a
verdict opposite the no-reason verdict. The separate choice reached that reason in **10**
pairs, always peer would cover **33**, and always author **41**. Only four of the ten
selections reproduced the opposite verdict. Selecting a source of disagreement and
reproducing that disagreement are different objectives. The [independent calculation](../../loops/pelican-swarm-benchmark/access-study/challenge.py)
also keeps the 56 unresolved triples, 596 unanimous triples and 34 where both disagreed.

Only **50 of 117** opposite verdicts reached a supervisor. Desk 159 advanced pitch 322 and
omitted the Luna split on 009. Supervisors also saw 32 pairs with a stable resolved verdict
but different marks. Haiku on 037 switched from condition met to no condition.
The [replay](../../loops/pelican-swarm-benchmark/access-study/reselect.py) changes three
priorities independently while preserving the desk, reviewer model, candidate order and
first-candidate fallback. Focus on the combined verdict, require resolved verdicts for
priority and prefer an actual request among disagreements. Applying all three changes
brings 57 opposites and 18 requests to review, compared with 50 and 14. It replaces 29
of 160 assignments. In `policies.json`, each decision names both readings and marks
`stops` where a new supervisor call is required. The unchanged policy reproduced every desk.

**Next decision.** A team studying discovery has a reason to expose a deliberate lookup.
A team trying to surface alternative readings can challenge that choice with the cheaper
fixed policy. Record the choice, randomize which reason reaches the worker, hold turns
and time comparable and check the applicable conditions before showing any rewrites.
No book, dispatch rule or publication decision changed.

### Transfer to the Java factory

The [Pool status trial](../../loops/java-formal-verification/pool-status.md) asked which
record to retrieve. It compared that projection, an unchanged repeat and a reading with
the source and governing rule supplied if missing. Only 8 of 36 planned lookups received
new information. Fourteen already chose the plan. Fourteen yielded no usable choice.
All three replay lookups on diagnostic 54 changed from refuted on both unchanged readings
to open on the third. On diagnostic 26 a reader proposed establishing the claim despite
incomplete coverage. On the later primary case one shift to open happened on an identical
repeat too. The source comparison on `0-1-selected` and `0-1-status` isolates
`status/diagnostic-54`. Comparing with `0-1-repeat` adds no inputs.

**Incomplete live comparison.** The first blocker was Luna's unparseable `0-5-ask`.
Two malformed choices and twelve 45-second timeouts left 42 decisions undispatched.
The receipt check preserved all 36 lookups, 66 observed decisions and the gaps. Both
readers reproduced 345 observations. Retry only after demonstrating reliable bounded
choices within the window at the intended concurrent load. Use a new balanced plan.
The Java trial overlapped the Pelican run. The reason for the timeouts is unknown.

### Verification and scale

Source revision `2e49838205b7` matches every pinned Pelican driver file.
The private completion SHA-256 is `c195defae8441c3aea2e340acd1b22661fbf30eb9a28605e84668ccc7ef785ec`.
The verified ledger extends the original roundtable byte for byte. Its SHA-256 is
`d504097618bddaf7b0cf4b2336af3feceaa757202ff318beb9750c0eb7e9dff0`.

- The 64 GiB scope had no swap, an 18-CPU quota and at most 192 concurrent clients.
  It ran for 825.03 metered seconds. Peak observed cgroup memory was 7,640,334,336 bytes
  (7.12 GiB). Memory did not saturate. There were 5,272 successful calls, 22,059 handoffs
  and no client retries. Only 2,476 Claude calls reported prices and model IDs, totaling
  $8.09341007 on those calls. The client boundary cannot establish provider receipt.
- Private verification took 5.84 seconds for 76,034 observations, 153,417 links and
  51,542,814 inventory bytes. Withholding 161's scoring prompt on a copy prevented export.
  Restoring it reproduced the history, CSV and page byte for byte in 2.73 seconds.
  Reopening the 46,216-byte [ratings](../../loops/pelican-swarm-benchmark/access-study/ratings.csv)
  with the original scorecard took 86 ms for 9,820 public observations in 4,370,402 bytes.
  SHA-256 `3baf79ad37174736c23233386c3be69f1748b8beceaf1f1318ce26d4f4f0a441`.
- Live updates began after 1,938 initial readings. Offline replay reproduced all 232
  snapshots and the final cold query. From the saved log a first matched lookup appeared
  at event 111 in 2.77 ms. Reading an event and updating the comparison took 30 µs median
  and 78 µs p95. Chromium agreed with Python on 60 ordered policy and score comparisons.
  Three exported drafts verified, including a citation to an omitted pitch.
- The native index loaded the private ledger and compared 161's Luna readings in 306 ms.
  Their 15 shared upstream records include the peer reason. The separate branch adds a
  lookup decision outside the scoring prompt. Repeating the query took 57 µs median and
  72 µs p95 over 1,000 calls. Editing pitch fields 009, 161 and 165 together reached 71
  calculations and 59 first stops, including 41 access calls. Holding the calculations
  fixed cut those paths.
- The [native benchmark](../../loops/pelican-swarm-benchmark/access-study/scale.py)
  indexed 10,240,000 synthetic observations in 2.83 seconds, returning the first comparison
  after 4,096 rows in 3.45 ms. Across 10,000 sessions it checked every next hop to two
  targets and repeated an earlier query at the old head. Median 330 µs, p95 478 µs
  including Python decoding, native peak 330,884 KiB. This measures indexing on independent
  chains with a shared assignment per chain. The earlier [stochastic replay](#replaying-three-settings-over-ten-million-turns)
  measures a different workload. The changed suite passed 817 checks across 50 targets.
  The reviewer returns and new desk regression were checked separately.

## Can a second reader tell what survived?

**Start at pitch 025.** Two fresh Luna readers saw exactly the same masked rewrite.
Both said the action was taken. One said its conditions survived and the other said they did
not. That alone reversed the verdict. Of 149 opposite verdicts on identical text, 117 had this
pattern of agreement on the action and disagreement on its conditions.

**Keep the reason available and ask about the conditions separately.** A good case exists for
displaying the reason automatically when the goal is to adopt a proposed edit. An independent
reviewer favors making it available on demand. No dispatch rule, book or publication decision changed.

### Open both experiments offline

Use Python 3.11+ and gzip from the repository root. The [jury guide](../../loops/pelican-swarm-benchmark/jury.md)
explains the measurements. This command uses the two text-free tables and a compressed copy of the
simulation report. It checks the panel sample and both reviewer returns. No signing in or model calls.

```sh
set -eu
umask 077
loop=loops/pelican-swarm-benchmark
study=$loop/jury-study
out=$(mktemp -d "$HOME/pelican-jury.XXXXXXXX")
votes=deb72083687e0d64885eca3386314b7c59c16e4bc2a3dba312c408237e31c469
python3 "$loop/jury_card.py" "$study/votes.csv" --pin "$votes" \
  --scores "$loop/roundtable-study/scores.csv" --history "$out/history.jsonl" --browse "$out/jury.html"
echo "$out/jury.html"
PYTHONPATH="$loop" python3 - "$study/votes.csv" "$loop/roundtable-study/scores.csv" <<'PY'
from pathlib import Path
import sys, jury_card, jury_review
h, data = jury_card.decode_rows(*(Path(p).read_bytes() for p in sys.argv[1:]))
print(jury_review.check_selection(data["cases"], 833721), "panels")
PY
reader=engine/python/itl_inference.py
head=713c317307b59919835e29a7b167187a53594a564e81f8e69bcaca6c8c41a898
a=$(python3 "$reader" "$out/history.jsonl" --pin "$head" --review "$study/investigator.json" "$out/first.json")
b=$(python3 "$reader" "$out/history.jsonl" --pin "$head" --review "$study/independent.json" "$out/second.json")
python3 "$reader" "$out/history.jsonl" --pin "$head" --discuss \
  "$out/first.json" "$a" "$out/second.json" "$b" > "$out/discussion.json"
echo "$a" "$b"
gzip -dc "$study/ballots.json.gz" > "$out/results.json"
python3 "$loop/dialogue.py" --ballots "$out/results.json" \
  --pin aecfecb1fbdfa2a908ee1dee27651c6a812431c8b80793902d71621175625758 --browse "$out/ballot.html"
```

Open `jury.html` in the printed folder, choose **Luna** and find `pitch-025`. Try **Conditions met**
on `pitch-011`. Both models changed from no condition to condition met without changing their yes
verdicts. This type of switch between no condition and a definite assessment occurred in 254
pitch-model pairs on identical text. In 205 the resolved overall verdict stayed the same.
Reset, select **Remove reason** and compare `pitch-365` with `pitch-026`.
Choose **Ask about this case** to capture a question, citation or another review draft.

Open `ballot.html` to change the review window, support threshold and peer requirement on fixed
simulated drafts. Click a spread to see the votes and first supporting observation. A link fragment
on either page identifies the inventory or report, so a colleague can reopen the same selection.

### Separate reader variation from author variation

The [live experiment](../../loops/pelican-swarm-benchmark/jury.py) reopened all 950 pitches of
the earlier workshop. For each rewrite one Haiku and one Luna worker saw the pitch, the proposed
edit and a single rewrite. Each model also judged a hidden duplicate of the rewrite made with the
peer's reason. The order was shuffled. Initial client inputs on the duplicate were byte-identical
to the corresponding first reading. No retries were needed. The earlier supervisors had seen
four rewrites side by side, often with calibration notes. Their verdicts did not enter the new
requests. The models, rubric and presentation changed together.

There are 1,900 matched pitch-model pairs in each row. The first verdict always concerns the
rewrite with the real reason. An opposite verdict counts only when both are resolved.
All four rows share the first readings. The two readers of a pitch share the same underlying text.

| Other reading | Both yes | Both no | Yes to no | No to yes | Unresolved | Net yes bounds for real |
|---|---:|---:|---:|---:|---:|---:|
| Identical text | 1,437 | 193 | 64 | 85 | 121 | −95 to +48 |
| Fresh rewrite, same request | 1,335 | 101 | 166 | 175 | 123 | −90 to +44 |
| Same-length filler | 1,175 | 138 | 292 | 149 | 146 | +82 to +234 |
| Empty reason | 1,276 | 127 | 218 | 156 | 123 | −6 to +131 |

An action alone tells a different story. Against an empty reason, 123 changed from yes to no
and 61 from no to yes. The net yes difference on action ranges from +32 to +110, including
every possible assignment of missing scores. The overall verdict can reverse under that same
sensitivity check. These are arithmetic bounds, without a claim about sampling uncertainty.
Using the hidden duplicate instead as the reference changes the overall bounds against empty
to +16 through +156. A single fixed judgment can alter a recommendation.

Across 9,500 readings, 909 reported action yes and condition no on 457 distinct pitches.
This included 701 Haiku and 208 Luna readings. N on either question makes the combined verdict
negative. Otherwise an unknown stays open. Nineteen replies were outside the two-character
format and contributed two unknowns each. An X means the reader saw no condition.
No gold labels establish whether an action was desirable or a condition really existed.

### The challenge that the panel missed

The [independent plan](../../loops/pelican-swarm-benchmark/jury-study/before-jury.md)
was frozen before that reviewer received the new scores. The reviewer received the two
score tables, public interface and question. Both models rejected the original rewrite,
its duplicate and the same-request rewrite while accepting the empty-field alternative
on **365 and 548**. Neither reached a panel. The reverse happened on 18 pitches, starting
with 026. Twelve of those also had no panel. The opposite outcomes remain visible in the
[review](../../loops/pelican-swarm-benchmark/jury-study/independent.json) and
[alternative](../../loops/pelican-swarm-benchmark/jury-study/investigator.json).
The respective bound assessment pins are
`c317075b359853da307f1e45cf540839851006c6474a7998f95b4785c80a3f8f` and
`d678d80b0b154612027fcb51d821540d9ebcc001cdd34271b452f085914b13ec`.

| Trigger | Cases | Panel yes | Panel no | Panel unresolved |
|---|---:|---:|---:|---:|
| Opposite fresh verdicts | 261 | 62 | 193 | 6 |
| At least one unknown | 26 | 7 | 13 | 6 |
| Agreement | 113 | 97 | 13 | 3 |

Every fifth supervisor preferred an agreement. The others preferred a split and then uncertainty.
The panels selected 203 real, 82 repeat, 51 filler, 41 empty and 23 duplicate readings.
The search order favors the first eligible rewrite. The result describes those cases only.
None of the 400 chairs used the optional ASK route, even among the 15 unresolved decisions.
The two-round follow-up path was exercised with invented responses. Live use remains open.
A next trial could offer a separate request for evidence before the chair commits to a verdict.
Give a third reader only the edit first and ask which conditions apply. Compare optional retrieval
of reasons with automatic delivery and omission on an unscreened sample.

The same [direction count](../../engine/python/inference.md#compare-matched-cases) on the
[Java trial](../../loops/java-formal-verification/pool-trial.md) found four switches from
plan to replay and two unchanged plan lookups, with 12 excluded attempts and two unknown.
Checking the verdict alone can hide a wrongly classified observation. The earlier diagnostic
26 includes an allowed outcome that an outside-only filter misses. Make the eligibility
check independently inspectable even on a matching verdict.

### Capture and verification

The trial ran with seed 833721, 20 executives, 80 heads, 400 supervisors and 9,500 workers.
Each role split evenly across its requested model pair. The 10,000 logical agents made
10,480 successful calls with 40,580 ordered handoffs. Each executive had 25 turns with
explicit notes and cross-department objections. A logical agent may make several fresh client calls.
The runner saw 192 simultaneous calls at peak. A single 64 GiB scope with swap disabled
covered the live driver and its clients for 1,442.14 seconds of metered work. The highest
observed cgroup memory peak was 7,757,901,824 bytes (7.23 GiB). The sum of sampled process
RSS peaked at 31,719,563,264 bytes and counts shared pages repeatedly. The run did not
saturate memory. Luna median client latency was 44.52 seconds and Haiku 7.02 seconds.
Only 5,040 calls reported prices, totaling $20.44579405 on those calls. Only these calls
reported model IDs. Client-side preparation cannot establish provider delivery, hidden state
or the reason for any difference.

The private verifier reconstructed the parent table, prompts, replies, choices, roles,
routing and output fields in 9.10 seconds on the first pass. In a second directory
withholding a required input stopped export. Restoring it reproduced the votes, history
and page byte for byte in a 6.50-second check. The vote CSV is 43,663 bytes. Its portable
inventory extends the earlier 4,750 rows to 15,200 and occupies 7,152,455 bytes. Rebuilding
it from the two tables took 138 ms in one warm run. The combined private inventory has
106,494 observations, 216,206 links and 73,271,259 bytes. Earlier answers remain available
at the same prefix digest.

- The live watch saved 355 provisional snapshots starting at line 5,294. Offline replay
  matched every snapshot. From a saved log the first count took 19 ms including contract
  initialization. The first resolved duplicate pair arrived at line 177, 28 ms into replay.
  Feeding one event and updating directions took 43 µs median, 91 µs p95 over 9,500 rows.
  The final incremental counts matched cold and verified calculations. The watch uses reported
  choices and never substitutes for verifying the message files.
- Loading the private ledger into the release lineage index and asking the first plan took
  471 ms. One batch of shortest paths from the jury assignment to all 10,480 calls took
  11.1 ms after loading. Three simultaneous pitch edits reached 63 calculations and 51 stops,
  including 33 jury calls. Holding the reached calculations left none of those calls reachable.
  The batch for all 51 stops took 76 µs median and 98 µs p95 over 100 queries.
- The study used `ae62ed4a1083`. All pinned live sources match that revision except
  `desk.py`, captured at `8a2386e31911` before the offline verifier added explicit
  dependencies for combined choice and reason fields. The older table retains its original
  projections. Use its `review` field when editing a combined handoff. The [guide](../../loops/pelican-swarm-benchmark/jury.md)
  describes the private replay. Completion pin
  `403dbbb0b266b549cec7a2d6b43b7ce159495620d15dd92944d349d4340f7b27` binds the parent.
  The combined ledger pin is `e2eddaa1295720541e8d8b2c8f77c0075343602c29c0ba05426670a0abccd947`.

### Replaying three settings over ten million turns

The [queued rehearsal](../../verification/jobs/2026/12/18/20261218-052836-replay-eight-pelican-ballot-policies-on-ae164b618576.json)
at `b6d89f9d2e95` passed in 502.484 seconds with a 24 GiB job limit and
11,329,650,688 bytes peak. Its 10,000 simulated agents made 1,024 rounds with
1,200,063 adoptions and 319,753 missing replies. It made zero model calls.
The incremental adoption query matched an independent full pass over a new ledger
with the same digest. The two extreme ballots matched full recounts. All eight
settings matched separate full recounts on four smaller histories.

The 4,389,297,130-byte inventory had a first inspectable round at 190 ms. Capture took
235.52 seconds, p95 update 54.91 ms per 10,000-row round, compact replay construction
18.69 seconds and cold verification 211.93 seconds. The portable 119,393-byte report is
a direct copy of the passed job output, compressed here for independent use. It has
the same SHA-256 after decompression as the runner receipt. The runner reported
the pass before collector admission. The ballot viewer at `98bd6b5e616c` and the
jury viewer both ran in Chromium, including case links, draft export and a wrong-pin
warning for the jury, and all eight settings on all twelve spreads for the ballot.

Requiring a supplied peer draft alone changed eight spread winners. Moving the window
alone changed four. Raising the support threshold alone changed six. Applying all three
changed seven, leaving 391,235 votes from the final 2,560,000 attempts. The smaller
report suffices for those questions because it retains group counts and first occurrences.
A different cutoff requires the larger history. The simulation supplies no verdict on
the live edits or how human readers would react.

## Did the reason change the decision?

**Start with [pitches 515 and 662](../../loops/pelican-swarm-benchmark/roundtable.md).**
Both writers said EDIT in all four replies. On 515 both blind readers said the specific change
survived with the reason and disappeared with an empty field. On 662 both readers saw the reverse.
On 662 both readers also saw the change on the identical-input repeat. Removing
the reason cannot be singled out as the cause. The two authors, peer suggestions and spreads differ. No single label explains either case.

The new [roundtable](../../loops/pelican-swarm-benchmark/roundtable.py) used 1,000 live seats under
one 64 GiB limit. It held the input shape fixed, crossed author and reader models on every spread,
and added a fresh repeat of each control. The endpoint was a recommendation and a challenge,
with no change to the book, publication rules or dispatch. The earlier production below supplied
the question. All 950 pitches and their reviews were fresh.

### Open the comparison without an account

From the checkout root with Python 3.11+, run

```sh
umask 077
loop=loops/pelican-swarm-benchmark
study=$loop/roundtable-study
out=$(mktemp -d "$HOME/pelican-review.XXXXXXXX")
digest=ad54ac33a39a9b33ff00f489e7174ebed23b05ecb492a4123a2e1119dacd8f3f
python3 "$loop/scorecard.py" "$study/scores.csv" --pin "$digest" \
  --history "$out/history.jsonl" --browse "$out/desk.html"
echo "$out/desk.html"
```

Open the printed file and enter `pitch-515` under **Find in list**. Select **Blind assessment**.
Check the real reason against the empty field, switch to **Fresh repeat**, then try `pitch-662`.
To see independent readers disagree, open `pitch-508`. Click **Ask about this case** to share
a filter and a citation. This scorecard withholds the private writing. It reproduces the
calculations, including gaps, from recorded categories. It cannot verify the wording or scores
against the private originals.

### The decision

Keep reasons selectable. Show the repeat beside any comparison and make the criteria explicit.
The matched data support trying real reasons first when the objective is preserving a suggestion.
The case for making that the default remains open. A proposal can merit rejection.
Never silently replace removed context with padding. The supposedly neutral field produced
the largest shift in this trial.

Each row compares the same 950 pitches with the real reason. A blind yes means that a supervisor
judged the specific requested change, including its conditions, to have survived. A missing score
on either side makes that pair unresolved. The three rows share their real-reason replies.

| Other handoff | Label changed | Shared wording changed | Both yes | Both no | Only real yes | Only other yes | Unresolved blind |
|---|---:|---:|---:|---:|---:|---:|---:|
| Same request again | 95 | 138 | 564 | 71 | 87 | 90 | 138 |
| Same-length placeholder | 209 | 210 | 460 | 82 | 199 | 77 | 132 |
| Empty reason | 141 | 175 | 508 | 74 | 138 | 89 | 141 |

Two real-reason labels were unclear, leaving 948 usable pairs per label comparison. All 950
wording pairs were measurable. Wording tests presence of a new three-word sequence from the edit.
All 950 repeats had identical prepared bytes and different full reply bytes. In 36 repeats the
masked pitch text was identical. No change in visible inputs is needed to get a different answer.
Provider-side prompts, cache effects, prior training and sampling were outside the observation boundary.

**An independent challenge.** Before seeing the scores another agent proposed counting each
direction separately and checking whether identical masked texts drew opposite marks.
Restricting to resolved pairs, the real reason beat the empty field by 49 decisions.
Across all pitches the real arm had 690 yes and 89 uncertain, the empty arm 644 yes and 69 uncertain.
Assign every uncertain score against the real arm and the net becomes −23. Assign them all in its
favor and it becomes +135. These are logical bounds. They provide no sampling confidence level.
Against the placeholder the range was +52 to +195. The placeholder repeats fixed text and dots to
match UTF-8 length before JSON escaping. Token counts and the cues it gives remain uncontrolled.

Of the 227 blind changes between real and empty, **149 kept the same author label**. The converse
occurred in 43 pitches where the label changed but the blind decision stayed the same.
The first readers saw four masked rewrites together in shuffled order, plus their own earlier notes.
For 123 within-pitch pairs with identical masked texts, 96 scored yes twice, 25 no twice and two
were both uncertain. Each supervisor's first mixed or uncertain score triggered a second assessment
with the same order and no notes. Of 160 positions, the two readers agreed on 117, disagreed on
nine across seven pitches and left 34 unresolved. This selection cannot estimate general reliability.

Next, draw cases independently of scores, including unanimous cases. Give fresh readers one rewrite
at a time, repeat some identical texts and ask separately about the proposed action and its conditions.
A single recommendation about creative quality or child preference would need different evidence.

### Replay the disagreement

Use the same shell after the scorecard command. The reviewer returns bind their own answers,
field citations and paths. The drafts let a third investigator change the search.

```sh
reader=engine/python/itl_inference.py
head=cf6748ea9b14af7bf6a897b57f443a1abf3bdecd18ace1ed1a6db5c7fc1f07ab
first=$(python3 "$reader" "$out/history.jsonl" --pin "$head" --review "$study/author.json" "$out/first.json")
second=$(python3 "$reader" "$out/history.jsonl" --pin "$head" --review "$study/peer.json" "$out/second.json")
python3 "$reader" "$out/history.jsonl" --pin "$head" --discuss "$out/first.json" "$first" \
  "$out/second.json" "$second" > "$out/discussion.json"
```

The [author-label review](../../loops/pelican-swarm-benchmark/roundtable-study/author.json)
returns `b7db1b5f43ea841060518140992d56647f37cd39ab3472a73ed31dbfad540a98`.
The [blind review](../../loops/pelican-swarm-benchmark/roundtable-study/peer.json)
returns `5aecceea394e72bef8d3dbbd1e9b4bf722207f720f086c426c2878c9d659d84d`.
Its [initial questions](../../loops/pelican-swarm-benchmark/roundtable-study/before-scores.md)
preceded receipt of the scores. Each review compares 950 pairs, excluding 1,900 observations from
the other settings. Both measures were settled for 808 pitches. Among those, both measures changed on 78 pitches
and both stayed the same on 538. The other 192 pitches explain the 384 observation IDs in
`query_change.changed`. A further 284 IDs belong to pairs with at least one unsettled measurement.

**Transfer to Java.** The same independent reader challenged the earlier Commons Pool selection
using [a different query](../../loops/pelican-swarm-benchmark/roundtable-study/pool-draft.json).
Searching for `reached=false` adds diagnostic 26, a previously missed allowed outcome B.
Four missed occurrences collapse to two terminal outcomes. Only the second primary refuted the parent.
An inspection UI could group by outcome and let reviewers expand the separate paths, leaving the
authority to publish a verdict with the registered search. Test that proposal on two equal outcomes
with different eligibility before making it a default.

```sh
pool=loops/discovery
source=40f2d4e91671ea75d2de63310ea5de847eaed25cbc6842af964a7e4a40cc6e3e
peer=$(python3 "$reader" "$pool/pool.jsonl" --pin "$source" --review "$study/pool-draft.json" "$out/pool.json")
python3 "$reader" "$pool/pool.jsonl" --pin "$source" --discuss "$pool/proposal.json" \
  3f71760b8eacde0e249a615d3aca17d7c813f31e2363f74c304576cc5ad2eb13 "$out/pool.json" "$peer" > "$out/pool-diff.json"
```

### What ran and what was checked

The [protocol](../../loops/pelican-swarm-benchmark/roundtable.md) used the original practice kit,
bicycle start 3 without additional research, seed 71431, low effort, 64 concurrent calls at peak,
a 7,414-call cap and a 2,400-second deadline. Requested seats were one each of Astra and Fable,
four each of Sol and Sonnet, twenty each of Terra and Hydrogen, 475 Haiku and 475 Luna.
Each worker pitched once, reviewed another pitch and answered four times. Across 12 spreads there
were 242 Haiku author and Haiku reviewer pairs, 242 Luna and Luna, and 233 in each cross-model direction.
Supervisors each completed 25 or 26 turns, carrying prior calibration notes explicitly through the
23 or 24 first readings. All 40 desks requested a second reader and produced a memo, followed by
eight department proposals, an executive recommendation and an executive challenge.
These were logical sessions with fresh CLI processes.

- **6,741 attempts, 6,740 usable replies, 26,647 ordered links.** One invalid supervisor response
  was retained. Its retry carried a formatting instruction without the failed text. Parsing a usable
  reply checks its shape. Labels or judgments can still be unresolved.
- The first return arrived 3.16 seconds after the first launch. The whole run took 1,008.97 seconds.
  The outer scope had 68,719,476,736 bytes effective memory, no swap and ten CPUs of quota.
  The highest cgroup peak observed was 4,913,119,232 bytes. Summed process RSS peaked at
  10,584,031,232 bytes and can count shared pages repeatedly. The launching terminal ended before
  the scope. The same driver continued and wrote the final lock. No second production was started.
- 2,855 attempts reported the requested model among returned model names and a price, totaling
  USD 2.03374454 on that subset. The remaining 3,886 prices and returned model identities are unknown.
  The eight model counts describe requests. Usage counters have client-specific semantics.
- The private table directory contained 30,491,621 bytes of files. The 43,243-row inventory used
  28,311,055 bytes. The 58,197-byte CSV yielded a separate 4,750-row inventory of 2,101,989 bytes.
  The latter retains all pitches and settings. Omissions include response text, earlier notes, prices,
  individual timing, prompt hashes and source files.
- Offline reconstruction and verification took 1.50 seconds before exporting. Withholding the prepared
  input for worker 003's real response stopped verification. Restoring access reproduced the history,
  scorecard and private page byte for byte. The nine comparisons agreed on both inventories.
  Chromium checked all three metrics, the filters, a second reading, pin rejection, the narrow view
  and a downloaded draft. The CLI verified that draft independently from each page.
- Replaying the observation rows in order, a running real versus repeat comparison of blind scores
  took 9.8 μs median and 23.6 μs p95 per summary after each of 3,800 readings. This excludes append
  time. The full comparison from a loaded ledger took 21.4 ms. Its canonical answer matched the
  incremental one. Earlier checks compared 48 partial inventories with the original reader.
- Loading the native topology, planning three edits and explaining one reached response took 167 ms.
  For 950 triples of successive pitch choices, wrapping at the last, plan plus one explanation took
  146 μs median and 178 μs p95 including Python IPC. This measures short paths ending at external
  decisions. The requests did not create replacement model outputs.

With the authorized private directory as `ROOT`, this command checks the independent lock, rebuilds
the large inventory and exposes a first stop. Use the optimized executable on PATH or pass `--binary`.

```sh
python3 "$loop/desk.py" "$ROOT/table" \
  --pin 578a6162a7c04ba55192db94fb0e0cfe4db0af03437d8af108504502b5c799bf \
  --history "$out/private.jsonl" --browse "$out/private.html" --scores "$out/checked.csv"
cmp "$study/scores.csv" "$out/checked.csv"
python3 "$reader" "$out/private.jsonl" --pin aa028cb33c3555df9ca3cb92dd8277eb5955dc78bd363f0d2cbb73dfa37de1b8 \
  --edit field/worker-067-pitch-66-1/choice field/worker-797-pitch-796-1/choice field/worker-674-pitch-673-1/choice \
  --explain call/worker-674-response-673-absent-1
```

The path starts with the third edit, passes through the checked JSON at byte 1,874 of that prompt
and stops at the external client attempt. It makes no claim about which idea influenced the author.


### Revisions and regression evidence

The native and Python discussion support is at `3a24c1713298b3e1f974974a81e2746769d51acc`.
Its clean rerun passed 675 tests across 37 targets (`80e6a0dc755243ebbc1ec005b3bf0dfe`)
after the template changed during an earlier run. The roundtable and incremental reader are at
`3f69935e3d8166a9a7468afaf9500fb38cdd8a32`. The four driver source hashes matched the private contract.
The broader test selection found a stale checkout-local bridge after the change to the core.
Rebuilding it with `cargo build --locked --offline --release --manifest-path engine/Cargo.toml -p itl-bridge -j 1`
restored the reader. The clean rerun passed 653 selected tests (`5ecde3f6e1a940da87db3211ba69b62c`).
All 77 loop tests passed separately. Cost lint passed. The optimized CLI distributed an identical reader.
The full default suite, full loop build and new formal proofs were outside this experiment.
No proof awaits a retry.

## Earlier live production and response trials

One 64 GiB scope covered a mixed 1,000-seat Pelican production.
The book and two later editorial branches can be followed from a decision to the fields prepared for
each client. A matched trial repeated the response to 24 pitches under eight conditions. A separate
[Java investigation](../../loops/java-formal-verification/pool-trial.md) exposes what a fresh reviewer
actually asked to see. None of these experiments changed factory dispatch, proof qualification or publication.

The original scale measurement below used four simulated histories with independent 16 GiB limits.
Its 2,048,000 turns remain a test of search and replay capacity. All live counts below are separate.
Keeping the book private lets the owner inspect the actual wording. A reader without those files can
replay the public Pool trial and the [portable investigation](../../loops/discovery/README.md).

### Should a handoff include the reason?

**Keep it selectable.** The author received the original pitch and either the peer's recommendation
or a choice-and-reason object. We randomized this within each author model. With a reason, authors
said EDIT less often but repeated a new phrase more often. A search limited to declared adoption
would miss 36 KEEP responses that used such a phrase. Conversely 196 EDIT responses had no match.

| Handoff | Authors | KEEP | EDIT | OTHER | Unclear | Shared wording | Unknown wording |
|---|---:|---:|---:|---:|---:|---:|---:|
| Recommendation | 476 | 85 | 379 | 12 | 0 | 280 | 3 |
| With reason | 474 | 104 | 364 | 5 | 1 | 312 | 2 |

The [wording check](../../loops/pelican-swarm-benchmark/workshop.py) looks for a three-word sequence
in the recommendation and response absent from the original pitch. It strips the response label, folds
case and ignores punctuation. Five pitches had no eligible sequence. A match can reflect common language
or copying. An author can also adopt the idea while paraphrasing every word.

A second agent received the private metadata inventory, question and public reader. Its stricter
selection required three distinct qualifying phrases. It found 397 matches and 553 exclusions,
including 19 KEEP answers among the matches. Its assessment verified against the original inventory.
The reviewer also found that **every author and peer used the same requested model**.
The roster alternates models and the twelve-spread rotation preserves parity. Haiku owns odd spreads
and Luna even ones. The stricter count rose from 103/238 to 151/237 on Haiku and from 70/235 to 73/235
on Luna among eligible responses. No comparison here can separate a model difference from a spread effect.
The presence of a reason also changes the representation from a string to an object.

A plausible competing decision would include reasons to preserve more of the proposed wording.
Before making that the default, cross both author and reviewer models within spread, hold the object
format constant and compare a real reason, a length-matched neutral field and an absent reason.
Blind a reader to the arm when checking whether the original meaning and qualifications survived.

### What changed for the same pitch?

The [response trial](../../loops/pelican-swarm-benchmark/README.md#revisit-an-authors-decision)
took the first six first-attempt successes by response ID in each author model and original arm.
Each received all eight combinations of three inputs in a shuffled order. Each trial reused the
assignment, author task, pitch and peer recommendation. The original answer was withheld.
One prepared input per case matched the old prompt byte for byte. Its **fresh** answer supplied the control.
The 192 new calls took 94.65 s from first start to last return.

| One field varied, other two fixed | Changed label | Changed wording indicator | Unresolved wording |
|---|---:|---:|---:|
| Reviewer's reason | 13/96 | 29/92 | 4 |
| Rejected alternative | 11/96 | 27/92 | 4 |
| Original research extract | 14/96 | 27/92 | 4 |
| Same prompt again, compared with history | 0/24 | 4/23 | 1 |

The rows count comparisons. Each pitch participates in four pairs per field. The same 24 pitches recur
across rows. The controls show why a different reply on the day cannot by itself establish the effect
of a changed input. Missing provider-side context, cache state, order and sampling remain open.
Only this response was generated anew. The original selection, later authors and book remain frozen.

### Where did a question take the worker?

All forty production chairs ended their reviews without asking a follow-up. We preserved that result.
[Two serial reviews](../../loops/pelican-swarm-benchmark/README.md#follow-a-reader-through-the-book)
then followed twelve of the same workers, six per model, through all twelve spreads. Each subsequent
spread included their decisions so far and the preceding seat's previous decision. Each CLI invocation
started fresh. These are logical sessions with visible memory.

| Branch | Calls | Per seat | Draft requests | Other proposal requests | Follow-up decisions | Seconds |
|---|---:|---:|---:|---:|---:|---:|
| Optional lookup | 144 | 12 | 0 | 0 | 0 | 115.96 |
| Directed lookup | 266 | 20–24 | 111 | 11 | 122 | 188.79 |

The first branch returned 107 KEEP and 37 EDIT decisions. Directing the readers to choose a source
still produced **22** first replies without a recognized request. Twelve said KEEP, one said EDIT
and nine lacked a recognized prefix. The adapter supplied no extra record on those paths.
The draft path returned 86 KEEP and 25 EDIT decisions. The proposal path returned six KEEP and five EDIT.
All eleven proposal requests came from Luna. The two branches have 78 matching and 57 different
KEEP/EDIT labels at matched seat and spread, plus nine unclear. They differ in opening peer, direction
and evolving histories. In the first branch the opening peer could also appear among the first optional
proposals. Nobody requested them. The directed branch uses a distinct opener.
Neither comparison measures a child's preference, book quality or the usual behavior of other models.

### Measured production and checks

The [live workshop](../../loops/pelican-swarm-benchmark/README.md#run-the-live-workshop) used start 2,
seed 2263170913874045, low effort, the pinned bicycle kit and a 4,100-call cap. It ran under one
systemd scope with an effective memory maximum of 68,719,476,736 bytes, zero swap and ten CPUs of quota.
Peak cgroup charge observed was **4.31 GiB**. The separate half-second process-tree sampler found
8.69 GiB of summed RSS, which can count shared pages repeatedly. There was no attempt to fill memory.
Three phases of 950 worker calls, forty chairs, eight complete books and the two executive calls
produced 2,900 distinct reply digests in 493.60 s, 48 calls at peak, zero retries. The first return
arrived 3.78 s after the recorded start. There were 3,850 ordered contribution links.

| Requested model | Seats | Production calls |
|---|---:|---:|
| Astra / Fable | 1 / 1 | 1 / 1 |
| Sol / Sonnet | 4 / 4 | 4 / 4 |
| Terra / Hydrogen | 20 / 20 | 20 / 20 |
| Haiku / Luna | 475 / 475 | 1,425 / 1,425 |

The clients were Codex 0.179.0, Claude Code 2.1.348 and agy 1.6.0. Claude returned a matching model
identifier on all 1,430 of its production calls. The other clients did not report an identifier here.
With both later branches and the response trial, Pelican used 3,502 invocations. Prices covered 1,727 calls
and summed to $1.58653787. The total cost is unknown. The Java trial added 24 calls separately.

The locked production occupied 15,067,118 bytes including 3,335,350 bytes of events. The [reader](../../loops/pelican-swarm-benchmark/press_history.py)
checked field projections against the private input and reply files, reconstructed ordering, assignment,
selection and final submission in 0.48 s. Wording checks added 0.10 s. The resulting 15,447 observations
occupy 8,697,230 bytes. These checks end at the client. They cannot establish delivery or influence.
The separate cover replay verified all 13 screens and the alternate PDF matched a cold redraw exactly.
The executive's selection number controlled routing. Only the draft and the selector's reason
appeared in the revision handoff.

On the optimized local CLI, loading this ledger's topology and asking the first three-pitch question
took 54 ms. The next 950 requests changed three consecutive pitch calls in observation order, wrapping
at 950, with the same running native child. Median time was 69 μs, p95 90 μs including Python IPC.
Every plan reached nine field projections, six prompts and three wording checks, and stopped at six
external decisions. The three checks also require the actual replies before they can be recalculated.
Holding the three projected pitch choices fixed in the last plan cut those six routes. No model ran
during that measurement.

### Recheck the evidence

The production sources match `1ceaa7e4859ea1d5151e4c65c1e3cdf536fc0f84`. The CLI used for that run
was the earlier optimized binary pinned in the contract. The live trial, handoff checks, matched reader
and serial verifier are at `f755fc7ac22fce42f237d88cccbb5b015316c53c`. The optional branch ran before
the verifier and directed mode were appended to its driver. The initial driver hash was
`d81e7b1722880b100f106345ca573ff2d755e557d5097525b53d946cc6f2aca9`.
Both branches rechecked against the final verifier. The interactive matrix is at
`cb96b163d91ecd4826516adf7ba3aceb086e5499`. The browser restores a question from an inventory-bound
fragment. Keep the review and all raw files private.

Use the original authorized production folder as `WORK` and fresh output paths for the following checks.
Only the [Pool receipts](../../loops/java-formal-verification/pool-trial.md) and earlier portable
exercise can be reproduced from the checkout alone. A new live production will get new pins.

```sh
loop=loops/pelican-swarm-benchmark
python3 "$loop/replay.py" --itl engine/target/release/itl "$WORK/press"
python3 "$loop/workshop.py" "$WORK/press" --history "$WORK/rechecked.jsonl" --browse "$WORK/rechecked.html"
python3 "$loop/serial_review.py" verify "$WORK/press" "$WORK/serial" \
  --pin 141d1051f608706b649bf32931072183877a3298d6095fa33b44a1cbb27fc3da
python3 "$loop/serial_review.py" verify "$WORK/press" "$WORK/lookups" \
  --pin 085090678f51df2e88a855f0b98881aa8d577fe20a1f7289bd3e0f9657187bde
python3 "$loop/revisit.py" check "$WORK/press" --trial "$WORK/variants" \
  --manifest 1024593fe8a74af6eacd7ca0b728bdda145993eed69fec2a6a8faa933e531b01 \
  --pin d7c9690112d4f301f15287d0058af54337ec40f54ac40154f5519a6cdb0b0723 --browse "$WORK/rechecked-trial.html"
python3 engine/python/itl_inference.py "$WORK/rechecked.jsonl" \
  --pin d38b8576b8cda1db4df49a205856f4b2540ed5038baa2f0846062eeea27528c7 \
  --verify "$WORK/peer-review.json" d214f2acae84dc91087aba2978e6c78b092e607717a63902f445b8577da37fa5 \
  | jq '.answer | {matches:(.matches|length),excluded:(.excluded|length),unknown:(.unknown|length)}'
```

The first targeted run passed every test but the tree changed during the run. The clean combined
rerun from `74a24a91` passed all 535 checks without skips (`d27e3ddd551348359e8557a61da4bc79`).
The matrix then passed the seven selected checks (`d69c5ac93d4f4719a3d3f152572b61c4`).
All 73 loop Python tests passed separately. Cost lint and the portable rebuild passed.
The optimized binary distributed the same Python reader byte for byte. Chromium exercised both
measurements for each of the eight settings and followed the link back to the original comparison.
The seven-file private ZIP was checked against the generated pages and two PDFs. No full default run,
full loop build or new formal proof was attempted. No outstanding proof needs a retry from these trials.

## Open the earlier portable investigation

From the root with Python 3.11+ and a new output filename, run

```sh
python3 loops/discovery/review.py --rebuild --browse "$HOME/decisions.html"
```

Open the printed file. Choose a reviewer, inspect the exclusions, open a citation and follow its earlier
and later links. The page contains selected public evidence and simulated records. A text filter narrows
the current group. A new Python query can replace the selection. The standalone distribution needs
only the [example folder](../../loops/discovery/) and `itl python --inference .` to verify the packets.
Omit `--rebuild` there. The extra step in a checkout checks source files, simulation and collector digests.

For your own work, wrap two commands with [`itl run`](../../engine/cli/README.md#why-did-todays-run-differ),
then type `itl inference`. A wrapper can know selected file hashes, versions and exit status while the
provider request remains unknown. The ledger distinguishes a prepared input, a captured item, an opaque
reference and upstream material. A return pins a reviewed inventory, question, selection, cited paths,
explanation and challenge. Recording that advice as input to a later attempt is a separate operation.
A request item can be recorded without any evidence of influence.

As a wrapper control, two foreground runs of the ten-seat rehearsal used identical code, 24 rounds and
different seeds (17 and 29). The offline snapshot showed unchanged instruction bytes and exit status,
different output hashes and no model or direct request evidence. The seed is in the studio ledger.
The wrapper alone could not identify it.

## Commons Pool #452 · what changed the decision?

[Extraction](../../loops/java-formal-verification/pool_discovery.py) checks the T1.12 parent side.
Its two primary searches each stopped at 450 runs with further work outstanding. Both jobs returned the
same caller observation bytes and ran the same scenario. Both job statuses were passed.

| Evidence | First assessment | Later assessment |
|---|---|---|
| Job | [8 December](../../verification/results/2026/12/08/20261208-180758-pr-commons-pool-452-review-2d727fd8/result.json) | [15 December](../../verification/results/2026/12/15/20261215-045612-14b-transfer-10-sche-t1-commons-pool-1d4dd80f/result.json) |
| Parent search | Open. Only A appeared. | Refuted. The forbidden two-idle result appeared twice, first at run 7, which the explorer repeated. |
| Separate diagnostic | Positions 54, 339 and 516 produced the forbidden observation outside the primary search. | No corresponding diagnostic in this inventory. |
| Paired review field | Open | Open |
| Elapsed job seconds | 2,230 | 1,116 |

A search for outside observations found four records. The [independent return](../../loops/discovery/pool-return.json)
instead found one registered refutation, one different answer and sixteen diagnostics without a registered verdict.
The first selection missed position 26, an **allowed** B result absent from the earlier search and present in the later one.
This matters when deciding whether to prioritize finding schedules or explaining eligibility.
The explorer and controller both changed. Neither the counts nor the timings isolate a cause.

The earlier report's digest was in a prepared view. That [handoff](rounds/14-transfer-10-round-3-handoff/1/members/t1-commons-pool--schedule-cover-2.json)
was [abandoned](queue-journal/2026-12-15/20261215T044217.743304Z-5fb2e283590c.json).
Its case label survived in the later job. A join on the label alone would misattribute the work.
The [replacement start](queue-journal/2026-12-15/20261215T044425.113902Z-7288fb69f768.json) records a single parent,
126,959 prior context tokens and no compaction at handover. A later assessment cites the earlier review.
The exact model inputs, use of a particular tool, and any mistake by the reviewer remain unobserved.

**Proposed boundary.** Give reviewers a discovery report with original links beside the qualified result.
Keep the qualification checker and dispatch authority unchanged. An alternative is to prioritize the registered
explorer and keep the current presentation. To distinguish them, vary the presentation and search policy
independently. Freeze scenario, limits, tasks and the qualification rule. Check actual request delivery.
Measure witness discovery separately from blinded decisions about the parent and the pair.
Include the case where a diagnostic only saw an allowed outcome. Do not teach the intended answer.
Neither proposal has been adopted.

```sh
python3 loops/java-formal-verification/pool_discovery.py --binary itl --out "$HOME/pool-comparison"
```

Withholding the first registration made only the first review incomplete in the declared graph.
Restoring it recovered the original inventory. A later observation added the registered match without
altering the earlier three. Cold and incremental answers agreed. Six controlled contexts varied shared
material, a fresh start, a short memory, linked originals, domain vocabulary and opaque compaction.
Holding the short summary fixed cut that path. Refresh stopped at the two authored summaries and
the shared request. These are observations of supplied information and replay limits. A model's next move
was left unknown. No new proof was attempted. The earlier bounded search stopped because another order
remained after the 450-run allowance. The changed explorer had already supplied a later, independent receipt.

## Pelican · repeat a choice over long sessions

[Four collected jobs](../../verification/batches/pelican-dialogue-64.json) ran
[the studio simulation](../../loops/pelican-swarm-benchmark/dialogue.py) at
`3d16bab7e4e4f11a178884c471fc8a6cdfc7dc45`. All four passed with network isolation and zero provider
calls. Each seed had 1,000 seats, 512 turns per seat and 512,000 attempts. A draw governs partner selection,
message opening, adoption, revision and missing responses. An unresolved question or timeout can repeat.
The rehearsal uses the production roster and artwork vocabulary. It creates no new picture book.
The [private adapter](../../loops/pelican-swarm-benchmark/press_history.py) can read metadata from an existing
production without opening prompts and answers. No private book or provider transcript entered this packet.

| Seed and ballots | First result ms | Update p95 ms | Capture s | Two rules s | Full check s | Step s | Peak MiB | Bytes | Changed pages |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [17](../../verification/experiments/pelican-dialogue-64/17/results.json) | 9.66 | 3.53 | 7.57 | 1.35 | 8.65 | 19.95 | 982.90 | 216,070,651 | 10 |
| [29](../../verification/experiments/pelican-dialogue-64/29/results.json) | 8.83 | 3.63 | 7.70 | 1.38 | 8.92 | 20.36 | 984.70 | 215,999,351 | 9 |
| [41](../../verification/experiments/pelican-dialogue-64/41/results.json) | 9.89 | 3.51 | 7.68 | 1.32 | 8.86 | 20.16 | 984.39 | 216,041,277 | 10 |
| [53](../../verification/experiments/pelican-dialogue-64/53/results.json) | 8.65 | 3.34 | 7.27 | 1.17 | 8.13 | 18.84 | 983.14 | 216,046,691 | 8 |

First result includes producing and selecting one round. Update covers evaluating the new round only.
Capture includes incremental search. The full check regenerates all draws, handoffs, actions and replies,
compares the inventory digest and complete selection with an independent cold pass, then checks both ballots.
Step time includes reporting and excludes checkout preparation. Peak is the runner's cgroup measurement for
one step. The first three jobs ran from 04:03:42 to 04:04:26 UTC including preparation. The last ran from
04:07:03 to 04:07:39. The sum of per-job peaks would not measure simultaneous use.

The 2,048,000 attempts include 239,873 adoptions and 64,294 missing replies. The canonical inventories
would occupy 864,157,970 bytes. The portable review retains a 240-attempt example, measured totals,
every page tally, the first occurrence order for ties, and a winning example per ballot.
The full turn lists can be regenerated from pinned code and seeds. To inspect any one, use a new private output path.

```sh
python3 loops/pelican-swarm-benchmark/dialogue.py --size 1000 --rounds 512 --seed 29 --history "$HOME/seed29.jsonl"
python3 engine/python/itl_inference.py "$HOME/seed29.jsonl" \
  --pin 4942074352ba0ab9dfcdfac4275d88deba8eb00529ded570c0788265629d1a90 --show 384/121
```

The original ballot considered the last 256 rounds. The alternate used the last 128, required a supplied
peer draft and at least one agreeing input. Selected votes went from 721,361 to 77,769. Winners differed
on 37 of 48 pages. Seed 29 had three tied ballots. Its page two changed from kite to hat with ties on
both sides. An alphabetical tie break would give the wrong answer. The [second reader](../../loops/discovery/sample-return.json)
also found a hat sent to two recipients in the small sample. One adopted it, the other revised to fish.
Only 30 of 62 supplied drafts led to a recorded adoption. A handoff count alone hides the distinction.

## Can we isolate the three edits?

A separate local control at the same source used seed 17, 1,000 seats and 128 rounds.
It read back the saved 53,532,386 bytes at SHA-256
`8fa290bb2d346e5f7d92723d63d9187f619786c7def45b92d7718b3159bb04c0`.
Changing three penultimate attempts together stopped at four external decisions, seats 0, 1, 2 and 6
on turn 127. With a local debug binary, loading the native index and answering the first edit took 654 ms.
The next 1,000 triples of consecutive seats wrapping at 1,000 took 70 ms total, including Python IPC.
These sparse one-turn changes measure a different operation from a cold simulation.

Holding the replies fixed, requiring a peer alone changed eight winners. Changing all three settings also
changed eight, but the peer-only edit changed page three while the combined edit changed page four instead.
Reproduce the eight-way comparison from the repository root.

```sh
PYTHONPATH=loops/pelican-swarm-benchmark python3 - <<'PY'
from itertools import product
from dialogue import Ledger, Policy, editorial, season, production
h = Ledger()
for _ in season(h, production.roster("mixed", "swarm", 1000), 128, 17):
    pass
control = editorial(h, Policy(64, 0, False), 128)
for settings in product([64, 96], [0, 1], [False, True]):
    comparison = editorial(h, Policy(*settings), 128)
    print(settings, [a["page"] for a,b in zip(control["spreads"], comparison["spreads"])
                     if a["prop"] != b["prop"]])
PY
```

## Put the four histories in one native index

A local measurement on the optimized CLI at `f810074bdc0c` streamed all four seeds into the same
[append-only index](../../engine/src/inference.rs). The projection retained direct inclusions alone.
Its 2,048,004 observations include the four assignments. There were 4,523,090 edges. Generating the
routes, sending them over pipes and loading the graph took **4.64 s** including one check per seed.
The native child peaked at **48,812 KiB RSS**, excluding the Python generator. This measures topology
and refresh boundaries. It omits the payloads, query materialization and independent history checks
included in the monitored jobs.

After loading the last seed, the client revisited all four original cuts 250 times. Each request
changed the first three seats on turn 510. The first stops agreed with the observed direct links
on turn 511 (4, 3, 3 and 3 reached seats). These 1,000 calls took 38.2 ms including IPC.
The operation is sparse and the four inputs repeat. This timing cannot estimate a broad early edit
or the time needed to collect a fresh model response.

The roundtable revision repeated this measurement and additionally saved one candidate edge per
turn for a targeted path check. Generating and loading the four simulations took 5.31 seconds.
The native child peaked at 46,304 KiB RSS. The repeated 1,000 plans took 43.2 ms, and 2,000
explanations at the original observation cuts took 82.2 ms. Each checked path was a direct edge
to an external attempt. The code below includes this later check.

<details>
<summary>Reproduce the measurement on Linux with the optimized CLI</summary>

This is a compact benchmark of the native wire interface. Use the [Python client](../../engine/python/inference.md)
for general investigations. Run the following in Bash at the root.

```sh
cargo build --offline --locked --manifest-path engine/Cargo.toml -p itl --release -j 1
PYTHONPATH=loops/pelican-swarm-benchmark python3 - engine/target/release/itl <<'PYTHON'
"""Exercise the compact, streaming native index over all four rehearsal graphs at once."""
import json
import resource
import subprocess
import sys
import time
from dialogue import production, season

class Routes:
    def __init__(self, worker):
        self.worker = worker
        self.head = self.edges = 0
    def send(self, packet):
        self.worker.stdin.write(json.dumps(packet).encode() + b'\n')
        self.worker.stdin.flush()
        return json.loads(self.worker.stdout.readline())
    def add(self, key, kind, source, *, facts, links=(), **unused):
        parents = [self.prior[x] for rel,x,_ in links if rel == "included"]
        self.edges += len(parents)
        self.next[key] = self.head + len(self.rows)
        self.rows.append(["external",parents])
        if key == "studio":
            self.prior[key] = self.next[key]
        if self.rows and key != "studio":
            self.samples.append((self.next[key],parents[0] if len(parents)==1 else parents[-1]))
        if facts.get("turn")==511:
            if set(parents) & self.edits:
                self.expected.add(self.next[key])
    def plan(self, head, edits):
        r = self.send({"plan":{"head":head,"edits":sorted(edits),"hold":[]}})
        assert r["refresh"] == [] and r["held"] == []
        assert all(reason=="external" for _,reason in r["stops"])
        return {x for x,_ in r["stops"]}
    def collect(self, seed):
        self.prior, self.next, self.rows, self.samples = {},{},[],[]
        self.edits = {self.head + 1 + 510*1000 + i for i in range(3)}
        self.expected = set()
        for turn in season(self,production.roster("mixed","swarm",1000),512,seed):
            if self.samples:
                child, parent = self.samples[(self.head//1000*97)%len(self.samples)]
                if parent != self.next.get("studio", self.prior.get("studio")):
                    examples.append((self.head+len(self.rows), child, parent))
                self.samples = []
            self.head += len(self.rows)
            assert self.send({"append":self.rows}) == {"head": self.head}
            self.next["studio"] = self.prior["studio"]
            self.prior, self.next, self.rows = self.next, {}, []
        assert self.plan(self.head, self.edits) == self.expected
        return self.head, self.edits, self.expected

examples = []
start = time.perf_counter()
with subprocess.Popen([sys.argv[1],"inference","--stdio"],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as w:
    h=Routes(w)
    cases=[h.collect(seed) for seed in [17,29,41,53]]
    loaded = time.perf_counter()
    for _ in range(250):
        for cut,edits,expected in cases:
            assert h.plan(cut, edits) == expected
    elapsed = time.perf_counter()
    for head, target, parent in examples:
        assert h.send({"explain":{"head":head,"edits":[parent,parent+1,parent+2],"hold":[],"target":target}})["path"] == [parent,target]
    explain = time.perf_counter()
    print("checked paths",len(examples), "seconds",explain-elapsed)
    w.stdin.close()
    assert w.wait()==0
print(h.head,h.edges,[len(x[2]) for x in cases],loaded-start,elapsed-loaded,resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
PYTHON
```

</details>

## Earlier offline verification record

The native journal and lineage commit was `6380a3b83609`. The Python distribution was
`1d81c83c0c44`. The first independent review and adapter were verified at `6c21296e2767`.
The four collector receipts are at `26cf6d5be83921a0c16f0d821a52d4a47466a0b0`.
The [mapping](../../verification/experiments/pelican-dialogue-64/README.md) preserves their original output identities.

The combined reader, receipts and tie checks were verified at `f810074bdc0c`.
`python3 lib/tools/test_costs.py run --changed` passed all 43 selected groups, 1,104 tests,
with no skips (`819afd8e6d1a487eb76999dc4baa5787`). All 57 Python tests under `loops/` passed separately.
The cost inventory lint passed. The full default and proof tiers and the full `loops/check.sh` build
were not run. An isolated directory with the distributed reader and portable example verified all four
assessments and emitted a byte-identical page. Chromium exercised the reviewer switch, exclusions,
missing results, a peer handoff and the tied ballot, with a separate narrow-screen check.
The offline export's SHA-256 was `2cca60db02200fab748e84e50b4a9a6cc49f5fe85bbb46890fa67241f314ce87`.
