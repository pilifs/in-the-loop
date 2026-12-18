# Can all four reports be right and the handoff still go wrong?

**I would ask peers for the ballot numbers behind a claim before
showing them the computed total.** Give both of them the order and
the eight choices with their reasons. Then show the checked count,
its sources and any differences from their answers. Test this against
showing the names and total beside the memo immediately.

[0530](recount.csv) is why. Brief won ballots 1, 2, 4, 5 and 6.
Seven ballots picked the first position. All four mediator reports
got five. The crew received the first named report. Both peers opened
the original votes. One reported five and the other seven. The mediator
recounted **seven** from the exchange. The wrong total happens to
match the number of first positions. The codes cannot tell us how
any worker calculated it.

The same sequence of access decisions led elsewhere on **0528**.
Both named reports gave six, both peers reported six and the mediator
kept six. On **0431**, both named reports correctly gave two. Peers
reported six and two. The mediator recounted six. A correction there
would change which book appeared to have won. All three crews voted
to start from Brief. On 0431 one worker dissented.

In each case the mediator who wrote the shared report got the list
of manuscript names. The peers who opened the votes got the original
positions and order guide. The recount used the exchange. A verified
total beside a memo would be a new intervention. We have yet to test
whether readers would check the sources or simply repeat it.

## What the forecast got right

[Count the first positions](forecast.md), then count the actual Brief
votes from [Duet](../duet-study/duet.csv). The two numbers differ on
39 stories. I predicted more crews would get both totals right with
the names attached. Here one success means both scheduled copies for
a display gave the exact number of Brief votes.

| Opening panels | Crews | Raw only | Named only | Both displays | Neither |
|---|---:|---:|---:|---:|---:|
| Different totals | 39 | 2 | 12 | 3 | 22 |
| Same total, different ballots | 15 | 0 | 5 | 1 | 9 |

The prediction held, **15 versus 5** on the 39. Both raw reports
matched the wrong position total on eight of those stories. Both
named reports did so on one. In a further split of the 39, six of
the ten net gains came from the 13 ties. Among 26 stories with a
winner, six succeeded with names and two without. Neither display
gave two exact reports on any of the five unanimous panels.

**0256 and 0562** were the two unanimous panels in my forecast.
Brief got zero and eight votes respectively. Both recounts said
four. Both crews switched from the earlier choice to the reader's
winner by unanimous vote. The question of what they would have done
after an accurate recount stays open.

The other 15 cases deserve separate review. On **0049** the first
named report gave the right total of two. Ballots 3 and 7 chose
position one. Ballots 4 and 8 chose Brief. The report's number alone
cannot distinguish those sets. The named repeat gave four.

## A check in Java

In [Commons Pool diagnostic 26](../../java-formal-verification/pool-status.md),
one of eight usable lookups chose C. One asked for coverage.
`2-2-ask` chose C and got the plan. `3-2-ask` chose B and got coverage.
The menu order was replay, coverage, plan for both. Four other lookups
were missing. A reviewer who checked the total alone could point to
an entirely different request.

```sh
python3 loops/pelican-swarm-benchmark/recount-study/challenge.py --all
```

## What would change my recommendation?

Randomize when peers see the checked total. Give both groups the
same per-ballot names and links and require both to identify the
ballots counted for Brief. Hold the memo and the underlying readings
fixed within each comparison. Include cases where a position error
leaves the total unchanged. Let peers say there is a tie. The current
request asks peers to consider starting from a draft even if it lost. This also applies to
ties. Check the cited sets, later corrections, time and the draft
chosen separately. If immediate totals preserve accurate citations
and save work, I would show them up front.
