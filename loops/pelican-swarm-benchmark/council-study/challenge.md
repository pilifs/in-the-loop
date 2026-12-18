# Should a lost word reopen the debate?

**I would offer the earlier exchange as an alternate edit and test a fresh
repeat at the same cost in turns.** A check on the previous draft makes a
weak trigger. The author requested a debate before receiving this edition’s
rule. Missing the old word and needing help with the next word can be
different problems.

Run `python3 loops/pelican-swarm-benchmark/council-study/challenge.py` from the
repository root. The [script](challenge.py) uses the checked histories, without
reading the writing. Read 110 as passes for Bare and Copy and a miss for
Recall. The selection here is exploratory. Groups overlap.

## What does “lost” mean?

Take the 970 LOGIC or RHYTHM requests. Set aside 22 explicit skips and eight
unclear replies. On 481 requests the required word stayed the same. Of those,
99 selected drafts had twelve spreads and lacked the word at one or both
ends. Bare passed on 24, Copy on 21 and Recall on nine. Only six had actually
lost an end since a twelve-spread first edit that had the word at both ends.
Two of those six passed on every edit, two on none, and two only on Bare
and Copy. Using Recall on those six and Bare elsewhere would give 820 passes
over the full 1,000, against 822 for Bare alone, holding each reply fixed.

* On **0175**, the first edit had both ends. The worker chose Short, which
  lost the ending. Bare and Copy restored it. Recall still lacked it.
* On **0503**, the previous winner already passed. Both short edits lost the
  ending. Recall preserved it. A rule triggered only by prior loss misses this
  case. Both stories had a request for rhythm and an unchanged word.

For the 489 requests with a replacement word, the previous check describes the
old word. Its counts cannot tell us whether the new one was already present.
Across all 1,000, seven Recall outputs used a forbidden word. All seven had
it in the base manuscript already. All seven also lacked the new word at the
opening. Dropping the prohibition from the check alone rescues **zero**.
On **0097** the author even chose SKIP. The old word has another route into
the conversation. Its appearance tells us little about which route mattered.

## What if the author gets one extra try?

Among 171 requested stories on which Bare missed, Copy passed on 33 and
Recall on 36. Eighteen passed on both. For the 90 of these stories with
unchanged wording requirements, each passed on six, with just two in common.
The small difference in totals hides different opportunities for repair.

This recount selects cases after seeing Bare. The three edits were interleaved.
No editor in this comparison received the failed check. Test a real follow-up
on fresh misses. Randomly offer the requested debate or repeat the same prompt
within each author model and edition. Check word placement separately from
blind judgments of the story. Record the extra input bytes. I would favor
retrieval if readers consistently prefer those repairs without losing compliance.

## Does the same comparison work elsewhere?

On the [Commons Pool history](../../java-formal-verification/pool-status.md),
change the measure from the observed violation to the recommendation for the
parent. At `1-3-ask` the added status corrected the first answer, yet all three
recommendations stayed open. At `0-1-ask` all three reported a violation,
yet only status left the recommendation open. At `2-4-ask` an unchanged
repeat also changed the recommendation. Fourteen of 36 planned comparisons
remain unresolved. This is an offline reading of that partial record.
