# What can a zero-hit search rule out?

[Try the two decisions](../../.itl/examples/search-coverage/README.md) before
reading the answers. All observations, times and judgments are invented.
The numbers illustrate how overlapping inventories affect coverage. They
say nothing about an actual finding.

## 1. Read the denominator before the headline

**Neither desk can rule out red everywhere.** Only the packs can rule it
out on specific runs. The [independent register](../../.itl/examples/search-coverage/register.json)
gives 6,582 eligible runs and 41 eligible comparisons after excluding
calibration V6583 and its comparison P42.

| Before opening the control | Summaries | Packs |
| --- | ---: | ---: |
| Reported red hits | 0 | 0 |
| Eligible runs with a colour | 0 | 6,581 |
| Present but missing the colour | 109 | 0 |
| Absent eligible runs | 6,473 | 1 |
| Runs on which red is ruled out | 0 | 6,581 |
| Comparisons with two usable outcomes | 0 | 40 |
| Comparisons still unknown | 41 | 1 |

All 109 summary IDs also occur in the packs. V1 through V218 each appear
twice in the packs. The 6,799 references therefore give 6,581 distinct
readings, including 6,541 green and 40 amber. Pooling the desks adds no
further readings. Without the register we could describe these records
but could neither count the missing runs nor claim complete coverage.

**Narrow conclusion.** The recorded colours rule out red on V1 through
V6581 for their scheduled inputs. Both sides agree on P1 through P40,
with 20 green pairs and 20 amber pairs. V6582 is absent. That leaves P41
open even though V6581 has a known colour.

Two separate changes to the original inventory test those conclusions.

| Control | Red readings | Different colours |
| --- | --- | --- |
| Change V2 to amber in every copy | Still zero | P1 changes. P2 through P40 still agree. P41 remains open. |
| Open the sealed reading for V6582 | V6582 is red | P41 changes from green to red. P1 through P40 still agree. |

A completion-only summary of V6582 still produces zero red hits. The colour
makes the difference. A copy claiming red for V1 would contradict its green reading.
Set V1 and P1 aside until the disagreement is resolved.

## 2. Keep the observation and revisit the prediction

The registered total is **3 + 4 = 7**. This calculation is independent of
the display. Both [judgments](../../.itl/examples/search-coverage/judgments.json)
refer to the same [09:00 reading](../../.itl/examples/search-coverage/reading.json),
the same input and the same exact checker. At 09:10 the forecast counted
only one tray. At 09:20 the corrected forecast counted both.

| ID | Decision | Reason |
| --- | --- | --- |
| A | Keep | Counter A displayed 7 on the registered trays. |
| B | Keep the historical judgment | The 09:10 forecast was 3 and the checker correctly recorded a mismatch. |
| C | Revise the current claim | With the corrected forecast of 7, the saved reading matches exactly. |
| D | Withdraw the diagnosis | The mismatch alone could not establish a miscount. The corrected forecast explains it. |
| E | Rescore, then reject the proposed forecast | 8 gives a mismatch. The tray counts independently rule out 8. |
| F | Treat as a separate question | A tolerance of 4 accepts the old forecast of 3. It changes the checker and leaves the forecast wrong. |
| G | Observe again | A different input or counter needs its own reading. |
| H | Refuse this copy | Recover the complete, correctly pinned bytes or obtain another observation. |

C and F both give a match by changing **different inputs**. C changes
only the predicted value. F changes the acceptance rule. A checker that
needs an unrecorded field cannot reuse this reading. Neither change rewrites
the original observation or erases the first decision.

The [offline check](../../.itl/tests/verify_search_coverage.py) follows the
[saved-observation pattern](../../examples/tools/targets/observer_rescore.py)
on a fixed deterministic example. It checks the original result before
applying alternatives. The reading pin hashes the file bytes. Input,
prediction, checker and previous-judgment digests use sorted compact JSON.
These pins detect changes relative to this exercise. They do not establish
who made a record.

```sh
python3 -I -S -B .itl/tests/verify_search_coverage.py
```

## Did the table suffice?

One reviewer agent recorded both decisions before opening the key. The
eligible sets, exclusions, overlaps, missing cases, V2 alternative and all
eight counter decisions agreed with the key. No decision errors surfaced.
The reviewer could identify the gap before learning the hidden colour.

The tables suffice here for deciding what to reopen. The small check
recounts the overlaps and verifies the digests. This was an agent review.
Readership and comprehension by people remain untested.
