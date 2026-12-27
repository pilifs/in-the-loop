# When is another review worth it?

An overnight freight desk is trying a faster quote routine. A reviewer has to decide whether to release each ticket. Can the reviewer tell, before a second pass, which tickets need more work?

In the first trial the reviewer got all 18 ticket decisions right on the first reading. Rereading and code execution were barred, but the reviewer worked through the alternatives on paper. Neither the effect of a second pass on a wrong decision nor the value of an investigation request could be measured.

For a blind review give the reviewer only [the packet](packet/README.md) and its two input files. The rest of this guide includes the answers.

## Run the exercise

1. Freeze a decision, evidence, next observation, confidence and a choice to stop, seek evidence or investigate for every booking in file order. The first reading allows 65 words per booking and no probes.
2. Give the reviewer the [preassigned order](order.tsv) and the requests below. Follow that order even on bookings the reviewer would have stopped on. Keep the same sources and tools. A probe is one local computation on one booking, under one second and 1 GB. It may cover the entire legal domain. Count failed attempts, reused helpers, shared work and actual reads separately.
3. Freeze the second decisions before opening the key. Check each choice and its evidence separately. For a keep, look for a bound that rules out better journeys or a complete comparison. For a change, verify a cheaper or tie-breaking journey under each compatible setting. For an open decision, check that two settings fit the receipt and lead to different decisions. An unsupported choice can be right by accident. Keep both the misplaced objections and the decisions that still need more evidence.

| Request | What the reviewer does | Maximum per booking |
|---|---|---|
| Ordinary | Give the booking another general review. | One reading, one probe, 90 words |
| Targeted | Choose one falsifiable alternative, predict its result and check it. | One reading, one probe, 90 words |
| Deeper | Follow a chain and seek contrary evidence. Stop early if satisfied. | Three readings, three probes, 210 words |

To compare the two records in [Core ITL](../../../engine/cli/README.md#compare-two-arms-on-your-own-cases), use an ordered study keyed by booking ID. Fix the roster from the packet. Use initial and follow-up as the two arms, and separate measures for the decision and its evidence. Use a field such as `step` for the stopping choice. ITL reserves `choice` for whole choices with preview information. Keep an explicit open decision as a value and leave an absent reading absent. Save and verify both answers against the original inventory. Compare the supporting observations with the key before treating a wording change as an improvement.

## Check the tickets

From this folder with Python 3.11 or later, run the independent calculation offline.

```sh
python3 -BS audit.py
```

Each output row names a depot, a decision and the best ticket under each agreement consistent with the receipt. The ticket is the exact output of [the proposed routine](packet/router.py). Replay it under both handling times to find which agreements could have produced it. For those settings [the reference](audit.py) tests all 64 complete journeys against the consumer rules without merging offers.

- **Keep** if the ticket wins under every compatible agreement.
- **Change** if a better journey exists under every compatible agreement. A better feasible journey suffices to challenge a ticket even if another route is cheaper still.
- **Open** if the answer depends on which compatible agreement was active. Request that depot's handling time for that booking.

The fixtures are invented and selected for coverage. Nine tickets need changes, six can stay and three need evidence. Each request gets three, two and one respectively. The groups below match by the pricing or connection condition and whether the receipt distinguishes the two agreements. The two cap groups were reserved to check the stopping rule on a different condition. Their bookings were mixed in with all the others. Each row lists its members in review order. All six orders of the three requests occur once.

| Condition | Compatible settings | First | Second | Third |
|---|---|---|---|---|
| Connection time | Both | Dale | Point | Tern |
| Connection time | One | Crane | Slate | Delta |
| Credit | Both | Lily | Bay | Elm |
| Credit | One | Peak | Quay | Juniper |
| Invoice cap | Both | Mint | Ash | Otter |
| Invoice cap | One | Glen | Moss | Larch |

**Elm** shows why the cheapest partial route can lose. CBB costs 7 + 10 + 7 = 24. BBB costs 9 + 10 + 7 before credit, but the same operator handles the first and last legs. A credit of 5 brings the bill to 21. Both journeys arrive at minute 19. Discarding BB in favor of CB loses the lower final invoice.

**Peak** has a tempting cheaper route under a two-minute agreement. That setting would have printed DDC for 6. Only five minutes reproduces DCC for 11, and the complete search confirms that ticket. Objecting on the basis of DDC would hold a correct booking.

**Dale** prints BDA for 13 under either agreement. BAC costs 12 but leaves only two minutes to change operators. The desk needs the agreement in force at Dale. Reviewing the same receipt again cannot supply it.

## What changed on a second reading?

The reviewer proposed stopping on 15 tickets and seeking evidence on Bay, Dale and Mint. Those three decisions still need the depot agreements. No booking was marked for investigation. Each follow-up covered five proposed stops and one evidence request. No decisions changed, no correct ticket drew an objection and no case was excluded.

| Follow-up | Bookings | Probes | Full search by probe | Decisions supported before → after |
|---|---:|---:|---:|---:|
| Ordinary | 6 | 6 | 0 | 5 → 5 |
| Targeted | 6 | 6 | 3 | 4 → 5 |
| Deeper | 6 | 6 | 6 | 5 → 6 |

The last column applies the written evidence standard above. The targeted check on Point supplied the missing comparison against every rival. The deeper check on Lily corrected a claim about an equal fare. With two minutes, AAB **and** BAB each cost 13 and arrive at 22. Both lose to CAA at 17. On Slate a deeper check also corrected a proposed next observation. The better route ACC wins with either handling time. The decision itself already had a valid witness.

The question labels alone cannot explain these differences. Every request allowed a full search in one probe. The same reviewer chose different probes, knew the strategies in advance and used a common helper. None of the deeper cases needed a second probe. Each booking received only one follow-up. The cap groups yielded no new supported decision.

Keep ordinary review. A rule that stops on the reviewer's say-so never encountered a wrong stop here. A useful challenge would be a fresh review where an observable warning predicts a consequential mistake, the extra check corrects it and clean controls remain intact. Repeating a hand-solvable exercise with the same reviewer offers little evidence on that question.
